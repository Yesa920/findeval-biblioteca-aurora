import json

from werkzeug.security import generate_password_hash

HASH = generate_password_hash("Biblio2025!")
USUARIO = {"id": 1, "nombre": "Carmen Ruiz",
           "email": "bibliotecaria@aurora.madrid", "password": HASH}


def test_salud(client):
    r = client.get("/api/salud")
    assert r.status_code == 200
    assert r.get_json()["ok"] is True


def test_login_correcto_devuelve_token(client, app_module):
    app_module._cursor.fetchall.return_value = [USUARIO]
    r = client.post("/api/login", json={"email": USUARIO["email"], "password": "Biblio2025!"})
    assert r.status_code == 200
    assert r.get_json()["usuario"] == "Carmen Ruiz"
    assert "token" in r.get_json()


def test_login_password_incorrecta(client, app_module):
    app_module._cursor.fetchall.return_value = [USUARIO]
    r = client.post("/api/login", json={"email": USUARIO["email"], "password": "mala"})
    assert r.status_code == 401


def test_login_usuario_inexistente(client, app_module):
    app_module._cursor.fetchall.return_value = []
    r = client.post("/api/login", json={"email": "nadie@x.es", "password": "x"})
    assert r.status_code == 401


def test_prestamo_inexistente(client, app_module, auth):
    app_module._cursor.fetchall.return_value = []
    assert client.get("/api/prestamo/999", headers=auth).status_code == 404


def test_vencidos_devuelve_lista(client, app_module, auth):
    app_module._cursor.fetchall.return_value = [
        {"id": 1, "socio_id": 1, "titulo": "Ficciones", "vence": "2026-09-15"}]
    r = client.get("/api/vencidos", headers=auth)
    assert r.status_code == 200
    assert len(r.get_json()) == 1


def test_preferencias_se_guardan_en_redis_como_json(client, app_module):
    r = client.post("/api/preferencias", json={"email": "a@b.es", "tema": "oscuro"})
    assert r.status_code == 200
    clave, valor = app_module._redis.set.call_args[0][:2]
    assert clave == "prefs:a@b.es"
    assert json.loads(valor)["tema"] == "oscuro"


def test_preferencias_inexistentes(client, app_module):
    app_module._redis.get.return_value = None
    assert client.get("/api/preferencias/a@b.es").status_code == 404


def test_preferencias_se_leen(client, app_module):
    app_module._redis.get.return_value = json.dumps({"tema": "oscuro"}).encode()
    r = client.get("/api/preferencias/a@b.es")
    assert r.status_code == 200
    assert r.get_json() == {"tema": "oscuro"}


def test_reset_codigo_incorrecto(client, app_module):
    app_module._cursor.fetchall.return_value = []
    r = client.post("/api/reset/confirmar",
                    json={"email": "a@b.es", "token": "00000000", "nueva": "x"})
    assert r.status_code == 400


def test_portada_se_guarda(client, app_module, tmp_path, monkeypatch):
    monkeypatch.setattr(app_module, "PORTADAS", str(tmp_path))
    r = client.post("/api/portada/1", data=b"fotodemo",
                    headers={"X-Nombre-Fichero": "foto.jpg"})
    assert r.status_code == 200
    assert (tmp_path / "foto.jpg").read_bytes() == b"fotodemo"