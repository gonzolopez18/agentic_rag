"""Hashing de contraseñas con `bcrypt` directamente (sin passlib: la
detección de versión de passlib está rota contra bcrypt>=4.1, que es lo que
instala pip hoy — ver https://github.com/pyca/bcrypt/issues/684)."""
from __future__ import annotations

import bcrypt


def hash_password(password: str) -> str:
    hashed = bcrypt.hashpw(password.encode("utf-8"), bcrypt.gensalt())
    return hashed.decode("utf-8")


def verify_password(password: str, password_hash: str) -> bool:
    try:
        return bcrypt.checkpw(password.encode("utf-8"), password_hash.encode("utf-8"))
    except ValueError:
        # bcrypt rechaza contraseñas de más de 72 bytes con ValueError; un
        # intento de login con un password así de largo es simplemente inválido.
        return False
