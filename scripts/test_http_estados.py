import secrets
import jwt

from datetime import date, datetime, timedelta, timezone

from scripts.test_concurrencia_asignaciones import (
    conectar,
    preparar,
    limpiar,
    LAB_DATABASE,
)

from scripts.test_http_humanitaria import solicitar

from backend.auth.security import (
    hash_password,
    get_jwt_secret,
    JWT_ALGORITHM,
    JWT_ISSUER,
    JWT_AUDIENCE,
)


TABLAS = (
    "comunidades",
    "afectaciones",
    "organizaciones",
    "recursos",
    "necesidades",
    "ayudas",
    "ayudas_necesidades",
)


def comprobar_laboratorio_vacio():

    with conectar() as conn:

        for tabla in TABLAS:

            total = conn.execute(
                f"SELECT COUNT(*) AS total FROM public.{tabla}"
            ).fetchone()["total"]

            if total != 0:
                raise RuntimeError(
                    f"Laboratorio no vacio: {tabla}: {total}"
                )

    print("LABORATORIO VACIO: 7/7 PASS")


def main():

    codigo, health = solicitar("GET", "/health")

    if (
        codigo != 200
        or health.get("base_datos") != LAB_DATABASE
    ):
        raise RuntimeError("Laboratorio incorrecto")

    codigo, api = solicitar("GET", "/openapi.json")

    if (
        codigo != 200
        or "patch" not in api.get("paths", {}).get(
            "/admin/ayudas/{id_ayuda}/estado", {}
        )
    ):
        raise RuntimeError("Endpoint PATCH no disponible")

    comprobar_laboratorio_vacio()

    correo = (
        f"lab-estados-{secrets.token_hex(8)}"
        "@example.invalid"
    )

    password = secrets.token_urlsafe(24)

    ids = None
    user_id = None
    aprobadas = 0

    def leer_ayuda():

        with conectar() as conn:

            ayuda = conn.execute("""
                SELECT *
                FROM public.ayudas
                WHERE id_ayuda = %s
            """, (ids["ayuda"],)).fetchone()

            asignaciones = conn.execute("""
                SELECT *
                FROM public.ayudas_necesidades
                WHERE id_ayuda = %s
                ORDER BY id_ayuda_necesidad
            """, (ids["ayuda"],)).fetchall()

        return ayuda, asignaciones

    try:

        ids = preparar()

        with conectar() as conn:

            roles = {
                fila["nombre"]: fila["id_rol"]
                for fila in conn.execute("""
                    SELECT id_rol, nombre
                    FROM public.roles
                    WHERE estado = TRUE
                """).fetchall()
            }

            for rol in (
                "administrador",
                "investigador",
                "usuario",
            ):
                if rol not in roles:
                    raise RuntimeError(
                        f"Rol no disponible: {rol}"
                    )

            user_id = conn.execute("""
                INSERT INTO public.usuarios (
                    id_rol,
                    nombres,
                    apellidos,
                    correo,
                    contrasena_hash,
                    estado
                )
                VALUES (
                    %s, 'Prueba', 'HTTP-ESTADOS',
                    %s, %s, TRUE
                )
                RETURNING id_usuario
            """, (
                roles["administrador"],
                correo,
                hash_password(password),
            )).fetchone()["id_usuario"]

            hoy = conn.execute("""
                SELECT CURRENT_DATE AS hoy
            """).fetchone()["hoy"]

            inexistente = conn.execute("""
                SELECT candidato AS id
                FROM generate_series(1, 10000)
                    AS candidato
                WHERE NOT EXISTS (
                    SELECT 1
                    FROM public.ayudas
                    WHERE id_ayuda = candidato
                )
                LIMIT 1
            """).fetchone()["id"]

        codigo, auth = solicitar(
            "POST",
            "/auth/login",
            {
                "correo": correo,
                "contrasena": password,
            },
        )

        del password

        if codigo != 200:
            raise RuntimeError("Login temporal fallido")

        token = auth["access_token"]

        del auth

        print("LOGIN ADMINISTRATIVO: PASS")

        original, asignaciones_originales = leer_ayuda()

        assert original["estado"] == "registrada"
        assert original["fecha_entrega_efectiva"] is None
        assert asignaciones_originales

        ruta = f"/admin/ayudas/{ids['ayuda']}/estado"

        anterior = hoy - timedelta(days=2)
        futura = hoy + timedelta(days=1)

        entrega = {
            "estado": "entregada",
            "fecha_entrega_efectiva": anterior.isoformat(),
        }

        def probar(
            nombre,
            datos,
            esperado,
            credencial=token,
            destino=None,
            estado=None,
            fecha=None,
        ):

            nonlocal aprobadas

            antes, asignaciones_antes = leer_ayuda()

            codigo, respuesta = solicitar(
                "PATCH",
                destino if destino is not None else ruta,
                datos,
                credencial,
            )

            if codigo != esperado:
                raise AssertionError(
                    f"{nombre}: HTTP {codigo}, "
                    f"esperado {esperado}: {respuesta}"
                )

            despues, asignaciones = leer_ayuda()

            assert asignaciones == asignaciones_antes
            assert asignaciones == asignaciones_originales

            if esperado == 200:

                assert respuesta["id_ayuda"] == ids["ayuda"]
                assert respuesta["estado"] == estado

                fecha_json = (
                    fecha.isoformat()
                    if fecha is not None
                    else None
                )

                assert (
                    respuesta["fecha_entrega_efectiva"]
                    == fecha_json
                )

                assert despues["estado"] == estado
                assert despues["fecha_entrega_efectiva"] == fecha

                for campo, valor in original.items():

                    if campo not in (
                        "estado",
                        "fecha_entrega_efectiva",
                    ):
                        assert despues[campo] == valor

            else:

                assert despues == antes

            aprobadas += 1

            print(
                f"{nombre} | HTTP {codigo} "
                "| Persistencia e integridad: PASS"
            )

        def cambiar_usuario(rol, activo=True):

            with conectar() as conn:

                resultado = conn.execute("""
                    UPDATE public.usuarios
                    SET id_rol = %s, estado = %s
                    WHERE id_usuario = %s
                      AND correo = %s
                """, (
                    roles[rol],
                    activo,
                    user_id,
                    correo,
                ))

                assert resultado.rowcount == 1

        print("\n=== SEGURIDAD ===")

        probar("SEG-001", entrega, 401, None)

        probar("SEG-002", entrega, 401, "token-invalido")

        ahora = datetime.now(timezone.utc)

        expirado = jwt.encode(
            {
                "sub": str(user_id),
                "iat": ahora - timedelta(hours=1),
                "exp": ahora - timedelta(minutes=1),
                "iss": JWT_ISSUER,
                "aud": JWT_AUDIENCE,
            },
            get_jwt_secret(),
            algorithm=JWT_ALGORITHM,
        )

        probar("SEG-003", entrega, 401, expirado)

        cambiar_usuario("investigador")

        probar("SEG-004", entrega, 403)

        cambiar_usuario("usuario")

        probar("SEG-005", entrega, 403)

        cambiar_usuario("administrador", False)

        probar("SEG-006", entrega, 401)

        cambiar_usuario("administrador")

        print("\n=== TRANSICIONES ===")

        probar(
            "EST-001", entrega, 404,
            destino=f"/admin/ayudas/{inexistente}/estado",
        )

        probar(
            "EST-002",
            {"estado": "verificada"},
            409,
        )

        probar(
            "EST-003",
            {"estado": "entregada"},
            409,
        )

        probar(
            "EST-004",
            {
                "estado": "entregada",
                "fecha_entrega_efectiva": futura.isoformat(),
            },
            409,
        )

        probar(
            "EST-005", entrega, 200,
            estado="entregada", fecha=anterior,
        )

        probar(
            "EST-006",
            {"estado": "entregada"},
            200,
            estado="entregada", fecha=anterior,
        )

        probar(
            "EST-007",
            {
                "estado": "entregada",
                "fecha_entrega_efectiva": hoy.isoformat(),
            },
            409,
        )

        probar(
            "EST-008",
            {"estado": "verificada"},
            200,
            estado="verificada", fecha=anterior,
        )

        probar(
            "EST-009",
            {"estado": "registrada"},
            409,
        )

        probar(
            "EST-010",
            {"estado": "entregada"},
            200,
            estado="entregada", fecha=anterior,
        )

        probar(
            "EST-011",
            {"estado": "registrada"},
            200,
            estado="registrada", fecha=None,
        )

        probar(
            "EST-012",
            {
                "estado": "entregada",
                "fecha_entrega_efectiva": hoy.isoformat(),
            },
            200,
            estado="entregada", fecha=hoy,
        )

        print("\n=== VALIDACION HTTP ===")

        for nombre, identificador in (
            ("VAL-001", "0"),
            ("VAL-002", "-1"),
            ("VAL-003", "2147483648"),
            ("VAL-004", "abc"),
        ):

            probar(
                nombre, entrega, 422,
                destino=(
                    f"/admin/ayudas/{identificador}/estado"
                ),
            )

        probar(
            "VAL-005",
            {"estado": "cancelada"},
            422,
        )

        probar(
            "VAL-006",
            {"estado": "entregada", "cantidad": 999},
            422,
        )

        probar(
            "VAL-007",
            {
                "estado": "entregada",
                "fecha_entrega_efectiva": "fecha-invalida",
            },
            422,
        )

        probar("VAL-008", {}, 422)

    finally:

        print("\n=== LIMPIEZA ===")

        try:

            if ids is not None:
                limpiar(ids)

        finally:

            with conectar() as conn:

                conn.execute("""
                    DELETE FROM public.usuarios
                    WHERE correo = %s
                """, (correo,))

            with conectar() as conn:

                residual = conn.execute("""
                    SELECT COUNT(*) AS total
                    FROM public.usuarios
                    WHERE correo = %s
                """, (correo,)).fetchone()["total"]

                assert residual == 0

            print("LIMPIEZA USUARIO TEMPORAL: PASS")

        comprobar_laboratorio_vacio()

    assert aprobadas == 26

    print(f"\nRESULTADO HTTP: {aprobadas}/26 PASS")


if __name__ == "__main__":
    main()
