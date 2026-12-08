import pytest


@pytest.mark.parametrize("ruta", ["/api/socios", "/api/prestamo/1", "/api/vencidos"])
def test_h2_rutas_de_personal_exigen_token(client, ruta):
    assert client.get(ruta).status_code == 401


def test_h2_token_falso_rechazado(client):
    r = client.get("/api/socios", headers={"Authorization": "Bearer inventado"})
    assert r.status_code == 401


def test_h2_token_valido_acepta(client, app_module, auth):
    app_module._cursor.fetchall.return_value = []
    assert client.get("/api/socios", headers=auth).status_code == 200


def test_h1_portada_no_escapa_de_su_carpeta(client, app_module, tmp_path, monkeypatch):
    carpeta = tmp_path / "portadas"
    monkeypatch.setattr(app_module, "PORTADAS", str(carpeta))
    client.post("/api/portada/1", data=b"x", headers={"X-Nombre-Fichero": "../fuera.txt"})
    assert not (tmp_path / "fuera.txt").exists()
    assert (carpeta / "fuera.txt").exists()      # saneado: se queda dentro


@pytest.mark.parametrize("url", ["http://127.0.0.1:6379/", "http://0177.0.0.1:6379/",
                                 "http://169.254.169.254/", "file:///etc/passwd"])
def test_h4_ssrf_bloqueado(client, auth, url):
    r = client.post("/api/importar-catalogo", json={"url": url}, headers=auth)
    assert r.status_code == 400


def test_h5_reset_limita_intentos(client, app_module):
    app_module._redis.get.return_value = b"5"
    r = client.post("/api/reset/confirmar",
                    json={"email": "a@b.es", "token": "00000000", "nueva": "x"})
    assert r.status_code == 429