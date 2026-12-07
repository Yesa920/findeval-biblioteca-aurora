"""Configuración de Biblioteca Aurora (valores sensibles por variables de entorno)."""
import os


def _obligatoria(nombre):
    valor = os.environ.get(nombre)
    if not valor:
        raise RuntimeError(f"Falta la variable de entorno {nombre}")
    return valor


SECRETS = {
    "SECRET_KEY": _obligatoria("AURORA_SECRET_KEY"),
    "SMTP": {
        "host": os.environ.get("AURORA_SMTP_HOST", "smtp.aurora.madrid"),
        "user": os.environ.get("AURORA_SMTP_USER", "avisos@aurora.madrid"),
        "password": _obligatoria("AURORA_SMTP_PASSWORD"),
    },
}
DB = {
    "host": _obligatoria("AURORA_DB_HOST"),
    "user": _obligatoria("AURORA_DB_USER"),
    "password": _obligatoria("AURORA_DB_PASSWORD"),
    "database": os.environ.get("AURORA_DB_NAME", "biblioteca"),
}
REDIS_URL = os.environ.get("AURORA_REDIS_URL", "redis://127.0.0.1:6379/0")
TMP_PORTADAS = os.environ.get("AURORA_TMP_PORTADAS", "/var/lib/aurora/tmp")
