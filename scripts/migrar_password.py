import sys
sys.path.insert(0, "/opt/aurora")
from werkzeug.security import generate_password_hash
from ..app import consulta

filas = consulta("SELECT id, password FROM usuarios")
for f in filas:
    if not f["password"].startswith(("pbkdf2:", "scrypt:")):
        nuevo = generate_password_hash(f["password"])
        consulta("UPDATE usuarios SET password=%s WHERE id=%s", (nuevo, f["id"]))
print("Migración completa")