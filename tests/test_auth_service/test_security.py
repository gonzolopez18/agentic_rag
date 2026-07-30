from __future__ import annotations

from auth_app.security import hash_password, verify_password


def test_hash_password_roundtrip():
    hashed = hash_password("mi-contraseña-segura")
    assert hashed != "mi-contraseña-segura"
    assert verify_password("mi-contraseña-segura", hashed)


def test_verify_password_rejects_wrong_password():
    hashed = hash_password("correcta")
    assert not verify_password("incorrecta", hashed)
