import secrets

from scripts.test_concurrencia_asignaciones import conectar
from scripts.test_http_humanitaria import solicitar
from backend.auth.security import hash_password

LAB = "desastres_seguridad_test_20261123203623"


def comprobar(nombre, codigo, esperado):

    print(f"{nombre}: HTTP {codigo} | Esperado: {esperado}")

    if codigo != esperado:
        raise RuntimeError(f"FAIL: {nombre}")

    print("PASS")


def main():

    codigo, health = solicitar("GET", "/health")

    if codigo != 200 or health.get("base_datos") != LAB:
        raise RuntimeError("Laboratorio incorrecto")

    print("LABORATORIO VALIDADO: PASS")

    marca = secrets.token_hex(8)
    correo = f"hum-rbac-{marca}@example.invalid"
    password = secrets.token_urlsafe(24)

    user_id = None
    aprobadas = 0

    try:

        with conectar() as conn:

            roles = conn.execute("""
                SELECT id_rol, nombre
                FROM public.roles
                WHERE estado = TRUE
            """).fetchall()

            mapa = {
                rol["nombre"]: rol["id_rol"]
                for rol in roles
            }

            for nombre in (
                "administrador",
                "investigador",
                "usuario"
            ):
                if nombre not in mapa:
                    raise RuntimeError("Rol no disponible")

            registro = conn.execute("""
                INSERT INTO public.usuarios (
                    id_rol,
                    nombres,
                    apellidos,
                    correo,
                    contrasena_hash,
                    estado
                )
                VALUES (
                    %s, 'Prueba', 'HUM-RBAC',
                    %s, %s, TRUE
                )
                RETURNING id_usuario
            """, (
                mapa["administrador"],
                correo,
                hash_password(password)
            )).fetchone()

            user_id = registro["id_usuario"]

        print("USUARIO TEMPORAL:", user_id)

        codigo, auth = solicitar(
            "POST",
            "/auth/login",
            {
                "correo": correo,
                "contrasena": password
            }
        )

        del password

        comprobar("LOGIN TEMPORAL", codigo, 200)

        token = auth["access_token"]

        del auth

        for ruta in (
            "/admin/comunidades",
            "/admin/afectaciones"
        ):

            codigo, _ = solicitar(
                "GET", ruta, token=token
            )

            comprobar(
                f"ADMIN GET {ruta}",
                codigo,
                200
            )

            aprobadas += 1

        for rol in ("investigador", "usuario"):

            with conectar() as conn:

                resultado = conn.execute("""
                    UPDATE public.usuarios
                    SET id_rol = %s
                    WHERE id_usuario = %s
                      AND correo = %s
                """, (
                    mapa[rol],
                    user_id,
                    correo
                ))

                if resultado.rowcount != 1:
                    raise RuntimeError(
                        "Cambio de rol fallido"
                    )

            print(f"\nROL ACTUAL: {rol}")

            casos = [
                (
                    "GET",
                    "/admin/comunidades",
                    None
                ),
                (
                    "GET",
                    "/admin/afectaciones",
                    None
                ),
                (
                    "POST",
                    "/admin/comunidades",
                    {
                        "id_municipio": 149,
                        "nombre": f"LAB-RBAC-{marca}-{rol}"
                    }
                ),
                (
                    "POST",
                    "/admin/afectaciones",
                    {
                        "id_desastre": 3,
                        "id_comunidad": 89,
                        "fecha_reporte": "2026-12-03",
                        "descripcion": f"LAB-RBAC-{marca}-{rol}"
                    }
                )
            ]

            for metodo, ruta, datos in casos:

                codigo, respuesta = solicitar(
                    metodo,
                    ruta,
                    datos,
                    token
                )

                comprobar(
                    f"{rol} {metodo} {ruta}",
                    codigo,
                    403
                )

                aprobadas += 1

        print(f"\nRESULTADO RBAC: {aprobadas}/10 PASS")

    finally:

        if user_id is not None:

            with conectar() as conn:

                resultado = conn.execute("""
                    DELETE FROM public.usuarios
                    WHERE id_usuario = %s
                      AND correo = %s
                """, (user_id, correo))

                if resultado.rowcount != 1:
                    raise RuntimeError(
                        "Limpieza de usuario fallida"
                    )

            print("LIMPIEZA USUARIO TEMPORAL: PASS")


if __name__ == "__main__":
    main()
