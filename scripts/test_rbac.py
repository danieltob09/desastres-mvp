import os
import json
import secrets
from urllib.request import Request, urlopen
from urllib.error import HTTPError

LAB = "desastres_seguridad_test_20261123203623"
BASE = "http://127.0.0.1:8000"

os.environ["DB_NAME"] = LAB

from backend.database import get_connection
from backend.auth.security import hash_password

def request(method, path, body=None, token=None):
    headers = {"Content-Type": "application/json"}

    if token:
        headers["Authorization"] = f"Bearer {token}"

    data = json.dumps(body).encode() if body is not None else None

    req = Request(
        BASE + path,
        data=data,
        headers=headers,
        method=method,
    )

    try:
        with urlopen(req, timeout=15) as response:
            return response.status, json.loads(response.read())
    except HTTPError as exc:
        return exc.code, json.loads(exc.read())

def check(name, status, expected):
    ok = status == expected
    print(name, "PASS" if ok else "FAIL",
          f"HTTP {status} | Esperado: {expected}")

    if not ok:
        raise RuntimeError(f"Prueba fallida: {name}")

status, health = request("GET", "/health")

if status != 200 or health.get("base_datos") != LAB:
    raise RuntimeError("API conectada a base incorrecta")

with get_connection() as conn:
    db = conn.execute(
        "SELECT current_database() AS db"
    ).fetchone()["db"]

    if db != LAB:
        raise RuntimeError("Base de datos incorrecta")

print("Laboratorio validado")

correo = f"rbac-{secrets.token_hex(8)}@example.invalid"
password = secrets.token_urlsafe(24)
user_id = None

try:
    with get_connection() as conn:
        row = conn.execute("""
            INSERT INTO public.usuarios (
                id_rol, nombres, apellidos,
                correo, contrasena_hash, estado
            )
            VALUES (1, 'Prueba', 'RBAC', %s, %s, TRUE)
            RETURNING id_usuario
        """, (correo, hash_password(password))).fetchone()

    user_id = row["id_usuario"]
    print("Usuario temporal creado:", user_id)

    status, _ = request("POST", "/auth/login", {
        "correo": f"{secrets.token_hex(16)}@example.invalid",
        "contrasena": password,
    })

    check("AUTH-003", status, 401)

    status, auth = request("POST", "/auth/login", {
        "correo": correo,
        "contrasena": password,
    })

    check("LOGIN-TEMP", status, 200)

    token = auth["access_token"]

    status, _ = request("GET", "/admin/desastres", token=token)
    check("ADMIN-ACTIVO", status, 200)

    parts = token.split(".")
    signature = parts[2]
    parts[2] = ("A" if signature[0] != "A" else "B") + signature[1:]
    tampered = ".".join(parts)

    status, _ = request("GET", "/auth/me", token=tampered)
    check("AUTH-006", status, 401)

    with get_connection() as conn:
        conn.execute("""
            UPDATE public.usuarios
            SET id_rol = 2
            WHERE id_usuario = %s AND correo = %s
        """, (user_id, correo))

    print("Rol cambiado a investigador")

    status, _ = request("GET", "/admin/desastres", token=token)
    check("AUTH-008-GET", status, 403)

    status, _ = request(
        "PATCH",
        "/admin/desastres/999999/revision",
        {"estado_verificacion": "verificado"},
        token,
    )

    check("AUTH-008-PATCH", status, 403)

    status, _ = request("POST", "/desastres", {
        "id_tipo_desastre": 1,
        "id_municipio": 1,
        "nombre": "PRUEBA RBAC",
        "fecha_inicio": "2026-12-01",
        "estado": "registrado",
    }, token)

    check("AUTH-008-POST", status, 403)

    status, _ = request("POST", "/auth/login", {
        "correo": correo,
        "contrasena": password,
    })

    check("LOGIN-INVESTIGADOR", status, 403)

    with get_connection() as conn:
        conn.execute("""
            UPDATE public.usuarios
            SET estado = FALSE
            WHERE id_usuario = %s AND correo = %s
        """, (user_id, correo))

    print("Usuario temporal desactivado")

    status, _ = request("GET", "/auth/me", token=token)
    check("AUTH-007-TOKEN", status, 401)

    status, _ = request("POST", "/auth/login", {
        "correo": correo,
        "contrasena": password,
    })

    check("AUTH-007-LOGIN", status, 401)

    print("\nTodas las pruebas aprobadas: 10/10")

finally:
    if user_id is not None:
        with get_connection() as conn:
            result = conn.execute("""
                DELETE FROM public.usuarios
                WHERE id_usuario = %s AND correo = %s
            """, (user_id, correo))

            print("Usuarios temporales eliminados:", result.rowcount)
