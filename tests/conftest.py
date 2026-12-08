import os
import sys
from unittest.mock import MagicMock

import pytest

os.environ.setdefault("AURORA_SECRET_KEY", "clave-de-test")
os.environ.setdefault("AURORA_SMTP_PASSWORD", "x")
os.environ.setdefault("AURORA_DB_HOST", "127.0.0.1")
os.environ.setdefault("AURORA_DB_USER", "test")
os.environ.setdefault("AURORA_DB_PASSWORD", "test")

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))


@pytest.fixture()
def app_module(monkeypatch):
    import pymysql
    import redis

    cursor = MagicMock()
    conn = MagicMock()
    conn.cursor.return_value.__enter__.return_value = cursor
    fake_redis = MagicMock()
    fake_redis.get.return_value = None   # sin intentos de reset previos

    monkeypatch.setattr(pymysql, "connect", lambda *a, **k: conn)
    monkeypatch.setattr(redis.Redis, "from_url", lambda *a, **k: fake_redis)

    sys.modules.pop("app", None)
    sys.modules.pop("config", None)
    import app as modulo
    modulo.app.config["TESTING"] = True
    modulo._cursor = cursor
    modulo._redis = fake_redis
    return modulo


@pytest.fixture()
def client(app_module):
    return app_module.app.test_client()


@pytest.fixture()
def auth(app_module):
    """Cabecera con un token válido, firmado con el mismo serializador de la app."""
    token = app_module.serializador.dumps({"id": 1, "email": "bibliotecaria@aurora.madrid"})
    return {"Authorization": f"Bearer {token}"}