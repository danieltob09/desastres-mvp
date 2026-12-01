from fastapi import APIRouter, Depends, HTTPException, status

from backend.database import get_connection
from backend.auth.schemas import (
    LoginRequest,
    TokenResponse,
    AuthenticatedUser,
)
from backend.auth.security import (
    hash_password,
    verify_password,
    create_access_token,
    ACCESS_TOKEN_EXPIRE_MINUTES,
)
from backend.auth.dependencies import (
    get_current_user,
    unauthorized,
)


router = APIRouter(
    prefix="/auth",
    tags=["Autenticacion"],
)

DUMMY_HASH = hash_password("dummy-password-not-used-for-login")


@router.post("/login", response_model=TokenResponse)
def login(datos: LoginRequest):

    correo = datos.correo.strip().lower()
    password = datos.contrasena.get_secret_value()

    with get_connection() as conn:
        with conn.cursor() as cur:
            cur.execute("""
                SELECT
                    u.id_usuario,
                    u.contrasena_hash,
                    u.estado AS usuario_activo,
                    r.nombre AS rol,
                    r.estado AS rol_activo
                FROM public.usuarios AS u
                INNER JOIN public.roles AS r
                    ON u.id_rol = r.id_rol
                WHERE u.correo = %s
            """, (correo,))

            user = cur.fetchone()

    stored_hash = (
        user["contrasena_hash"]
        if user is not None
        else DUMMY_HASH
    )

    password_valid = verify_password(password, stored_hash)

    if (
        user is None
        or not password_valid
        or not user["usuario_activo"]
        or not user["rol_activo"]
    ):
        raise unauthorized()

    if user["rol"] != "administrador":
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Permisos administrativos requeridos",
        )

    token = create_access_token(user["id_usuario"])

    return TokenResponse(
        access_token=token,
        expires_in=ACCESS_TOKEN_EXPIRE_MINUTES * 60,
    )


@router.get("/me", response_model=AuthenticatedUser)
def me(
    user: AuthenticatedUser = Depends(get_current_user),
):
    return user
