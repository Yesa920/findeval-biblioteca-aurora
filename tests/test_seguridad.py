import pytest


@pytest.mark.xfail(strict=True,
                   reason="Pendiente: X-Nombre-Fichero permite salir de la carpeta de portadas")
def test_portada_no_escapa_de_su_carpeta(client, app_module, tmp_path, monkeypatch):
    carpeta = tmp_path / "portadas"
    monkeypatch.setattr(app_module, "PORTADAS", str(carpeta))
    client.post("/api/portada/1", data=b"x", headers={"X-Nombre-Fichero": "../fuera.txt"})
    assert not (tmp_path / "fuera.txt").exists()