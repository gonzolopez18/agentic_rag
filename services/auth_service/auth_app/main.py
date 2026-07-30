"""Auth Service — login, alta de usuarios admin/crew y emisión de JWT.

Al arrancar por primera vez (tabla `users` vacía) crea un admin de arranque
a partir de `BOOTSTRAP_ADMIN_USER`/`BOOTSTRAP_ADMIN_PASSWORD` del `.env`, para
poder loguearse y dar de alta al resto de los usuarios desde la UI.

Cualquier visitante que no se loguea nunca llega a este servicio: la UI y el
orquestador simplemente lo tratan como rol `public` sin pedir token.
"""
from __future__ import annotations

from contextlib import asynccontextmanager
from pathlib import Path

import sqlite3

from fastapi import Depends, FastAPI, HTTPException, status

from common.fastapi_auth import get_current_user_dependency, get_role_dependency
from common.jwt_utils import create_access_token
from common.logging_config import configure_logging
from common.schemas import LoginRequest, LoginResponse, Role, UserCreate, UserOut
from common.settings import get_settings

from auth_app.db import UserDB
from auth_app.security import hash_password, verify_password

settings = get_settings()
logger = configure_logging("auth_service", settings.log_level)

require_admin = get_role_dependency(settings, Role.ADMIN)
require_authenticated = get_current_user_dependency(settings)

db: UserDB | None = None


def _row_to_user_out(row: sqlite3.Row) -> UserOut:
    return UserOut(
        id=row["id"],
        username=row["username"],
        display_name=row["display_name"],
        role=Role(row["role"]),
        created_at=row["created_at"],
    )


def _bootstrap_admin() -> None:
    assert db is not None
    if db.count() > 0:
        return
    db.create_user(
        username=settings.bootstrap_admin_user,
        display_name=settings.bootstrap_admin_display_name,
        password_hash=hash_password(settings.bootstrap_admin_password),
        role=Role.ADMIN,
    )
    logger.info("Usuario admin de arranque creado: '%s'", settings.bootstrap_admin_user)


@asynccontextmanager
async def lifespan(app: FastAPI):
    global db
    db = UserDB(Path(settings.auth_db_path))
    _bootstrap_admin()
    yield


app = FastAPI(title="Auth Service", lifespan=lifespan)


@app.get("/health")
def health() -> dict:
    return {"status": "ok"}


@app.post("/login", response_model=LoginResponse)
def login(payload: LoginRequest) -> LoginResponse:
    assert db is not None
    row = db.get_by_username(payload.username)
    if row is None or not verify_password(payload.password, row["password_hash"]):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED, detail="Usuario o contraseña inválidos"
        )
    user = _row_to_user_out(row)
    token = create_access_token(
        username=user.username,
        display_name=user.display_name,
        role=user.role,
        secret=settings.jwt_secret,
        algorithm=settings.jwt_algorithm,
        expire_minutes=settings.jwt_expire_minutes,
    )
    return LoginResponse(access_token=token, user=user)


@app.post("/users", response_model=UserOut, status_code=status.HTTP_201_CREATED)
def create_user(payload: UserCreate, _: Role = Depends(require_admin)) -> UserOut:
    assert db is not None
    if db.get_by_username(payload.username) is not None:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="El usuario ya existe")
    row = db.create_user(
        username=payload.username,
        display_name=payload.display_name,
        password_hash=hash_password(payload.password),
        role=payload.role,
    )
    logger.info("Usuario creado por admin: '%s' (rol=%s)", payload.username, payload.role.value)
    return _row_to_user_out(row)


@app.get("/users", response_model=list[UserOut])
def list_users(_: Role = Depends(require_admin)) -> list[UserOut]:
    assert db is not None
    return [_row_to_user_out(row) for row in db.list_users()]


@app.get("/me", response_model=UserOut)
def me(token=Depends(require_authenticated)) -> UserOut:
    assert db is not None
    row = db.get_by_username(token.sub)
    if row is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Usuario no encontrado")
    return _row_to_user_out(row)
