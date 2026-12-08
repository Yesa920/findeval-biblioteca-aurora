import datetime
import uuid

CORREO = "bibliotecaria@aurora.madrid"


def test_login_con_usuario_de_la_semilla(client_real):
    r = client_real.post("/api/login", json={"email": CORREO, "password": "Biblio2025!"})
    assert r.status_code == 200
    assert r.get_json()["usuario"] == "Carmen Ruiz"


def test_login_password_incorrecta(client_real):
    r = client_real.post("/api/login", json={"email": CORREO, "password": "mala"})
    assert r.status_code == 401


def test_socios_de_la_semilla(client_real, auth_real):
    r = client_real.get("/api/socios", headers=auth_real)
    emails = {s["email"] for s in r.get_json()}
    assert emails == {"elena@demo.es", "marc@demo.es", "iris@demo.es"}

def test_vencidos_solo_devuelve_los_caducados(bd_limpia, client_real, auth_real):
    hoy = datetime.date.today()
    consulta = bd_limpia.consulta
    consulta("INSERT INTO prestamos (titulo, socio_id, vence) VALUES (%s, 1, %s)",
             ("Vencido de prueba", (hoy - datetime.timedelta(days=1)).isoformat()))
    consulta("INSERT INTO prestamos (titulo, socio_id, vence) VALUES (%s, 1, %s)",
             ("Vigente de prueba", (hoy + datetime.timedelta(days=1)).isoformat()))
    r = client_real.get("/api/vencidos", headers=auth_real)
    titulos = {p["titulo"] for p in r.get_json()}
    assert "Vencido de prueba" in titulos
    assert "Vigente de prueba" not in titulos

def test_prestamo_devuelve_el_email_del_socio(bd_limpia, client_real, auth_real):
    fila = bd_limpia.consulta("SELECT id FROM prestamos WHERE titulo = %s", ("Don Quijote I",))[0]
    r = client_real.get(f"/api/prestamo/{fila['id']}", headers=auth_real)
    assert r.status_code == 200
    assert r.get_json()["email"] == "marc@demo.es"


def test_flujo_completo_de_reset(bd_limpia, client_real):
    assert client_real.post("/api/reset", json={"email": CORREO}).status_code == 200
    token = bd_limpia.consulta("SELECT token FROM tokens_reset WHERE email = %s", (CORREO,))[0]["token"]
    r = client_real.post("/api/reset/confirmar",
                         json={"email": CORREO, "token": token, "nueva": "NuevaClave#1"})
    assert r.status_code == 200
    ok = client_real.post("/api/login", json={"email": CORREO, "password": "NuevaClave#1"})
    viejo = client_real.post("/api/login", json={"email": CORREO, "password": "Biblio2025!"})
    assert ok.status_code == 200
    assert viejo.status_code == 401


def test_preferencias_ida_y_vuelta_en_redis(bd_limpia, client_real):
    correo = f"test-{uuid.uuid4().hex[:8]}@aurora.test"
    try:
        r = client_real.post("/api/preferencias", json={"email": correo, "tema": "oscuro"})
        assert r.status_code == 200
        leido = client_real.get(f"/api/preferencias/{correo}")
        assert leido.get_json()["tema"] == "oscuro"
    finally:
        bd_limpia.cache.delete("prefs:" + correo)