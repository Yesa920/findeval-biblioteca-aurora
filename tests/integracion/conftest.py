import os
import pathlib
import sys

import pytest

RAIZ = pathlib.Path(__file__).resolve().parents[2]
TABLAS = ["prestamos", "socios", "tokens_reset", "usuarios"]


def sentencias(sql):
    limpio = "\n".join(l for l in sql.splitlines() if not l.strip().startswith("--"))
    return [s.strip() for s in limpio.split(";") if s.strip()]


@pytest.fixture(scope="session")
def app_real():
    clave = os.environ.get("AURORA_TEST_DB_PASSWORD")
    if not clave:
        pytest.skip("Define AURORA_TEST_DB_PASSWORD para ejecutar la integración")
    import config
    config.DB.update(
        host=os.environ.get("AURORA_TEST_DB_HOST", "192.168.62.10"),
        user=os.environ.get("AURORA_TEST_DB_USER", "aurora_test"),
        password=clave,
        database="biblioteca_test",
    )
    sys.modules.pop("app", None)
    import app as modulo
    modulo.app.config["TESTING"] = True
    return modulo


@pytest.fixture()
def bd_limpia(app_real):
    for tabla in TABLAS:
        app_real.consulta(f"DROP TABLE IF EXISTS {tabla}")
    sql = (RAIZ / "setup.sql").read_text(encoding="utf-8")
    for s in sentencias(sql):
        if s.upper().startswith(("CREATE DATABASE", "USE ")):
            continue
        app_real.consulta(s)
    return app_real


@pytest.fixture()
def client_real(bd_limpia):
    return bd_limpia.app.test_client()