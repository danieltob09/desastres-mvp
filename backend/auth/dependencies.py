import jwt

from fastapi import Depends, HTTPException, status
from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials

from backend.database import get_connection
from backend.auth.security import decode_access_token
from backend.auth.schemas import AuthenticatedUser


bearer_scheme = HTTPBearer(auto_error=False)


def unauthorized():
    return HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail="Credenciales invalidas o expiradas",
        headers={"WWW-Authenticate": "Bearer"},
    )


def get_current_user(
    credentials: HTTPAuthorizationCredentials | None = Depends(
        bearer_scheme
    ),
) -> AuthenticatedUser:

    if credentials is None:
        raise unauthorized()

    try:
        payload = decode_access_token(credentials.credentials)
        user_id = int(payload["sub"])

        if not 1 <= user_id <= 2147483647:
            raise ValueError("Identificador invalido")

    except (jwt.InvalidTokenError, ValueError, TypeError, KeyError):
        raise unauthorized()

    with get_connection() as conn:
        with conn.cursor() as cur:
            cur.execute("""
                SELECT
                    u.id_usuario,
                    u.nombres,
                    u.apellidos,
                    r.nombre AS rol
                FROM public.usuarios AS u
                INNER JOIN public.roles AS r
                    ON u.id_rol = r.id_rol
                WHERE u.id_usuario = %s
                    AND u.estado = TRUE
                    AND r.estado = TRUE
            """, (user_id,))

            user = cur.fetchone()

    if user is None:
        raise unauthorized()

    return AuthenticatedUser(**user)


def require_admin(
    user: AuthenticatedUser = Depends(get_current_user),
) -> AuthenticatedUser:

    if user.rol != "administrador":
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Permisos administrativos requeridos",
        )

    return user
