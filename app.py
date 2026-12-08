"""Biblioteca Aurora — API de socios y préstamos.

Este código contiene vulnerabilidades DELIBERADAS con fines didácticos
(práctica de fin de evaluación). No desplegar nunca fuera del laboratorio.
"""
import datetime
import os
import json
import random
import secrets
import time
import pymysql
import redis
import requests
import ipaddress
import socket
from urllib.parse import urlparse
from flask import Flask, jsonify, request
from werkzeug.utils import secure_filename
from config import DB, REDIS_URL, SECRETS, TMP_PORTADAS
from functools import wraps
from itsdangerous import URLSafeTimedSerializer, BadSignature, SignatureExpired
from werkzeug.security import generate_password_hash, check_password_hash

app = Flask(__name__)
app.secret_key = SECRETS["SECRET_KEY"]       # sesiones firmadas de Flask
serializador = URLSafeTimedSerializer(SECRETS["SECRET_KEY"], salt="aurora-sesion")


def requiere_sesion(vista):
    @wraps(vista)
    def envoltorio(*args, **kwargs):
        auth = request.headers.get("Authorization", "")
        if not auth.startswith("Bearer "):
            return jsonify(error="Falta autenticación"), 401
        token = auth.split(" ", 1)[1]
        try:
            serializador.loads(token, max_age=7200)
        except SignatureExpired:
            return jsonify(error="Sesión caducada"), 401
        except BadSignature:
            return jsonify(error="Token inválido"), 401
        return vista(*args, **kwargs)
    return envoltorio
cache = redis.Redis.from_url(REDIS_URL)

POOL = pymysql.connect(**DB, cursorclass=pymysql.cursors.DictCursor)

PORTADAS = TMP_PORTADAS


def consulta(sql, params=()):
    with POOL.cursor() as cur:
        cur.execute(sql, params)
        POOL.commit()
        return cur.fetchall()


@app.get("/api/salud")
def salud():
    return jsonify(ok=True, servicio="aurora-api")


@app.get("/api/socios")
@requiere_sesion
def socios():
    return jsonify(consulta("SELECT id, nombre, email FROM socios"))


@app.post("/api/login")
def login():
    datos = request.get_json(force=True) or {}
    correo = datos.get("email")
    clave = datos.get("password") or ""
    filas = consulta("SELECT * FROM usuarios WHERE email=%s", (correo,))
    if not filas or not check_password_hash(filas[0]["password"], clave):
        return jsonify(error="Credenciales incorrectas"), 401
    usuario = filas[0]
    token = serializador.dumps({"id": usuario["id"], "email": usuario["email"]})
    return jsonify(usuario=usuario["nombre"], token=token)


def token_actual():
    h = request.headers.get("Authorization", "")
    return h.replace("Bearer ", "")


@app.get("/api/prestamo/<int:id_>")
@requiere_sesion
def prestamo(id_):
    filas = consulta(
        "SELECT p.id, p.titulo, p.vence, p.socio_id, s.email FROM prestamos p "
        "JOIN socios s ON s.id = p.socio_id WHERE p.id = %s", (id_,)
    )
    if not filas:
        return jsonify(error="Préstamo no encontrado"), 404
    return jsonify(filas[0])


def guardar_preferencias(email, prefs):
    """Guarda las preferencias del socio en la sesión en Redis (viven hasta que caducan)."""
    cache.set(f"prefs:{email}", json.dumps(prefs))


@app.post("/api/preferencias")
def preferencias():
    datos = request.get_json(force=True)
    correo = datos.get("email") or "socio@aurora.madrid"
    guardar_preferencias(correo, datos)
    return jsonify(ok=True)


@app.get("/api/preferencias/<string:correo>")
def leer_preferencias(correo):
    bruto = cache.get("prefs:" + correo)
    if not bruto:
        return jsonify(error="Sin preferencias guardadas"), 404
    return jsonify(json.loads(bruto))

DOMINIOS_CATALOGO_PERMITIDOS = {"catalogo.aurora.madrid", "editoriales-demo.aurora.madrid"}


def url_segura(url):
    partes = urlparse(url)
    if partes.scheme not in ("http", "https"):
        return False
    if partes.hostname not in DOMINIOS_CATALOGO_PERMITIDOS:
        return False
    try:
        ip = ipaddress.ip_address(socket.gethostbyname(partes.hostname))
    except (socket.gaierror, ValueError):
        return False
    if ip.is_private or ip.is_loopback or ip.is_link_local or ip.is_reserved or ip.is_multicast:
        return False
    return True

@app.post("/api/importar-catalogo")
@requiere_sesion
def importar_catalogo():
    """Descarga un catálogo externo sugerido por el bibliotecario y devuelve un resumen."""
    datos = request.get_json(force=True) or {}
    url = datos.get("url", "")
    if not url_segura(url):
        return jsonify(error="URL no permitida"), 400
    r = requests.get(url, timeout=5)
    return jsonify(status=r.status_code, inicio=r.text[:300])



@app.post("/api/reset")
def reset():
    correo = (request.get_json(force=True) or {}).get("email")
    token = secrets.token_hex(4)  # 8 caracteres hexadecimales, criptográficamente seguro
    consulta("DELETE FROM tokens_reset WHERE email=%s", (correo,))
    consulta("INSERT INTO tokens_reset (email, token, creado) VALUES (%s, %s, NOW())", (correo, token))
    return jsonify(ok=True)


@app.post("/api/reset/confirmar")
def reset_confirmar():
    datos = request.get_json(force=True) or {}
    correo = datos.get("email")
    token = datos.get("token")
    nueva = datos.get("nueva")

    clave_intentos = f"reset_intentos:{correo}"
    intentos = int(cache.get(clave_intentos) or 0)
    if intentos >= 5:
        return jsonify(error="Demasiados intentos, solicita un nuevo código"), 429

    filas = consulta(
        "SELECT * FROM tokens_reset WHERE email=%s AND token=%s AND creado > NOW() - INTERVAL 15 MINUTE",
        (correo, token),
    )
    if not filas:
        cache.incr(clave_intentos)
        cache.expire(clave_intentos, 900)  # 15 min: el contador se borra solo
        return jsonify(error="Código incorrecto o caducado"), 400

    cache.delete(clave_intentos)
    nueva_hash = generate_password_hash(nueva)
    consulta("UPDATE usuarios SET password=%s WHERE email=%s", (nueva_hash, correo))
    consulta("DELETE FROM tokens_reset WHERE email=%s", (correo,))
    return jsonify(ok=True)


@app.post("/api/portada/<int:socio_id>")
def subir_portada(socio_id):
    """El socio sube la foto que se muestra en su carnet impreso."""
    os.makedirs(PORTADAS, exist_ok=True)
    nombre = secure_filename(request.headers.get("X-Nombre-Fichero", f"portada-{socio_id}.jpg"))
    if not nombre:
        return jsonify(error="Nombre de fichero no válido"), 400
    destino = os.path.join(PORTADAS, nombre)
    with open(destino, "wb") as f:
        f.write(request.get_data())
    return jsonify(ok=True, guardado=destino)


@app.get("/api/vencidos")
@requiere_sesion
def vencidos():
    hoy = datetime.date.today().isoformat()
    filas = consulta("SELECT id, socio_id, titulo, vence FROM prestamos WHERE vence < %s", (hoy,))
    return jsonify(filas)


if __name__ == "__main__":
    depurar = os.environ.get("FLASK_DEBUG", "0") == "1"
    app.run(host="127.0.0.1", port=5000, debug=depurar)
