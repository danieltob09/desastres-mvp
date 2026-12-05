import secrets
import jwt

from decimal import Decimal
from datetime import datetime, timedelta, timezone

from scripts.test_concurrencia_asignaciones import (
    conectar,
    preparar,
    limpiar,
    LAB_DATABASE,
)

from scripts.test_http_estados import (
    comprobar_laboratorio_vacio,
)

from scripts.test_http_humanitaria import solicitar

from backend.auth.security import (
    hash_password,
    get_jwt_secret,
    JWT_ALGORITHM,
    JWT_ISSUER,
    JWT_AUDIENCE,
)

from backend.humanitaria.service import listar_asignaciones


RUTA = "/admin/asignaciones"


def main():

    codigo, health = solicitar("GET", "/health")

    assert codigo == 200
    assert health["base_datos"] == LAB_DATABASE

    codigo, api = solicitar("GET", "/openapi.json")

    assert codigo == 200
    assert {"get", "post"}.issubset(
        api["paths"][RUTA]
    )

    comprobar_laboratorio_vacio()

    assert listar_asignaciones() == []

    correo = (
        f"lab-asignaciones-{secrets.token_hex(8)}"
        "@example.invalid"
    )

    password = secrets.token_urlsafe(24)

    ids = None
    aprobadas = 0

    def consultar():

        with conectar() as conn:

            return conn.execute("""
                SELECT *
                FROM public.ayudas_necesidades
                ORDER BY id_ayuda_necesidad
            """).fetchall()

    try:

        with conectar() as conn:

            roles = {
                fila["nombre"]: fila["id_rol"]
                for fila in conn.execute("""
                    SELECT id_rol, nombre
                    FROM public.roles
                    WHERE estado = TRUE
                """).fetchall()
            }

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
                    %s, 'Prueba', 'HTTP-ASIGNACIONES',
                    %s, %s, TRUE
                )
                RETURNING id_usuario
            """, (
                roles["administrador"],
                correo,
                hash_password(password),
            )).fetchone()["id_usuario"]

        codigo, auth = solicitar(
            "POST",
            "/auth/login",
            {
                "correo": correo,
                "contrasena": password,
            },
        )

        assert codigo == 200

        token = auth["access_token"]

        del password
        del auth

        print("LOGIN ADMINISTRATIVO: PASS")

        def probar(
            nombre,
            esperado,
            datos=None,
            credencial=token,
            metodo="POST",
            mensaje=None,
        ):

            nonlocal aprobadas

            antes = consultar()

            codigo, respuesta = solicitar(
                metodo,
                RUTA,
                datos,
                credencial,
            )

            assert codigo == esperado, (
                nombre, codigo, esperado, respuesta
            )

            despues = consultar()

            if esperado == 201:

                assert len(despues) == len(antes) + 1

                nuevas = [
                    fila for fila in despues
                    if fila not in antes
                ]

                assert len(nuevas) == 1

                fila = nuevas[0]

                assert all(
                    anterior in despues
                    for anterior in antes
                )

                assert fila["id_ayuda"] == datos["id_ayuda"]

                assert (
                    fila["id_necesidad"]
                    == datos["id_necesidad"]
                )

                assert fila["cantidad_asignada"] == Decimal(
                    str(datos["cantidad_asignada"])
                )

                for campo in (
                    "id_ayuda_necesidad",
                    "id_ayuda",
                    "id_necesidad",
                ):
                    assert respuesta[campo] == fila[campo]

                assert Decimal(
                    str(respuesta["cantidad_asignada"])
                ) == fila["cantidad_asignada"]

            else:

                assert despues == antes

            if esperado == 200:

                assert isinstance(respuesta, list)
                assert len(respuesta) == len(despues)

                por_id = {
                    fila["id_ayuda_necesidad"]: fila
                    for fila in despues
                }

                assert {
                    fila["id_ayuda_necesidad"]
                    for fila in respuesta
                } == set(por_id)

                for fila in respuesta:

                    persistida = por_id[
                        fila["id_ayuda_necesidad"]
                    ]

                    assert fila["id_ayuda"] == persistida["id_ayuda"]

                    assert (
                        fila["id_necesidad"]
                        == persistida["id_necesidad"]
                    )

                    assert Decimal(
                        str(fila["cantidad_asignada"])
                    ) == persistida["cantidad_asignada"]

                    assert fila["unidad_medida"] == "litros"
                    assert fila["estado_ayuda"] == "registrada"

            if mensaje is not None:

                assert respuesta["detail"] == mensaje

            aprobadas += 1

            print(
                f"{nombre} | HTTP {codigo} "
                "| Persistencia: PASS"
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

        print("\n=== CONSULTA VACIA ===")

        probar("CON-001", 200, metodo="GET")

        ids = preparar()

        ayuda = ids["ayuda"]
        inicial, necesidad_a, necesidad_b = ids["necesidades"]

        datos = {
            "id_ayuda": ayuda,
            "id_necesidad": necesidad_a,
            "cantidad_asignada": "40.00",
        }

        print("\n=== SEGURIDAD ===")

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

        def probar_acceso(nombre, esperado, credencial):

            probar(
                nombre + "-GET",
                esperado,
                credencial=credencial,
                metodo="GET",
            )

            probar(
                nombre + "-POST",
                esperado,
                datos,
                credencial,
            )

        probar_acceso("SEG-001", 401, None)
        probar_acceso("SEG-002", 401, "token-invalido")
        probar_acceso("SEG-003", 401, expirado)

        cambiar_usuario("investigador")
        probar_acceso("SEG-004", 403, token)

        cambiar_usuario("usuario")
        probar_acceso("SEG-005", 403, token)

        cambiar_usuario("administrador", False)
        probar_acceso("SEG-006", 401, token)

        cambiar_usuario("administrador")

        print("\n=== REFERENCIAS Y COMPATIBILIDAD ===")

        with conectar() as conn:

            inexistentes = {}

            for tabla, campo in (
                ("ayudas", "id_ayuda"),
                ("necesidades", "id_necesidad"),
            ):

                inexistentes[campo] = conn.execute(f"""
                    SELECT candidato AS id
                    FROM generate_series(1, 10000)
                        AS candidato
                    WHERE NOT EXISTS (
                        SELECT 1
                        FROM public.{tabla}
                        WHERE {campo} = candidato
                    )
                    LIMIT 1
                """).fetchone()["id"]

        probar(
            "REF-001", 422,
            {
                **datos,
                "id_ayuda": inexistentes["id_ayuda"],
            },
            mensaje="La ayuda indicada no existe.",
        )

        probar(
            "REF-002", 422,
            {
                **datos,
                "id_necesidad": inexistentes["id_necesidad"],
            },
            mensaje="La necesidad indicada no existe.",
        )

        def modificar_necesidad(campo, valor):

            assert campo in (
                "unidad_medida",
                "id_categoria",
                "cantidad_requerida",
            )

            with conectar() as conn:

                conn.execute(f"""
                    UPDATE public.necesidades
                    SET {campo} = %s
                    WHERE id_necesidad = %s
                """, (valor, necesidad_a))

        modificar_necesidad("unidad_medida", "kilogramos")

        probar(
            "CMP-001", 409, datos,
            mensaje="Las unidades de medida no son compatibles.",
        )

        modificar_necesidad("unidad_medida", "litros")

        with conectar() as conn:

            otra_categoria = conn.execute("""
                SELECT id_categoria
                FROM public.categorias_necesidad
                WHERE id_categoria <> 2
                  AND estado = TRUE
                ORDER BY id_categoria
                LIMIT 1
            """).fetchone()

        assert otra_categoria is not None

        modificar_necesidad(
            "id_categoria",
            otra_categoria["id_categoria"],
        )

        probar(
            "CMP-002", 409, datos,
            mensaje=(
                "La categoria del recurso no "
                "coincide con la necesidad."
            ),
        )

        modificar_necesidad("id_categoria", 2)

        print("\n=== INTEGRIDAD ===")

        probar(
            "INT-001", 409,
            {
                **datos,
                "id_necesidad": inicial,
                "cantidad_asignada": "1.00",
            },
            mensaje="La asignacion ya existe.",
        )

        probar(
            "INT-002", 409,
            {
                **datos,
                "cantidad_asignada": "50.01",
            },
            mensaje=(
                "Cantidad asignada supera la "
                "disponibilidad de la ayuda."
            ),
        )

        modificar_necesidad(
            "cantidad_requerida", Decimal("30.00")
        )

        probar(
            "INT-003", 409, datos,
            mensaje=(
                "Cantidad asignada supera "
                "la necesidad requerida."
            ),
        )

        modificar_necesidad(
            "cantidad_requerida", Decimal("500.00")
        )

        print("\n=== VALIDACION PYDANTIC ===")

        invalidos = (
            {"id_ayuda": 0},
            {"id_necesidad": -1},
            {"id_ayuda": 2147483648},
            {"id_necesidad": "abc"},
            {"cantidad_asignada": "0"},
            {"cantidad_asignada": "-1"},
            {"cantidad_asignada": "1.001"},
            {"cantidad_asignada": "NaN"},
            {"cantidad_asignada": "Infinity"},
            {"cantidad_asignada": "10000000000.00"},
            {"cantidad_asignada": None},
            {"estado": "entregada"},
        )

        for numero, cambio in enumerate(invalidos, 1):

            probar(
                f"VAL-{numero:03}",
                422,
                {**datos, **cambio},
            )

        probar("VAL-013", 422, {})

        print("\n=== REGISTRO Y CONSULTA ===")

        probar("CON-002", 200, metodo="GET")

        modificar_necesidad("unidad_medida", " LITROS ")

        probar("REG-001", 201, datos)

        probar(
            "REG-002", 201,
            {
                **datos,
                "id_necesidad": necesidad_b,
                "cantidad_asignada": "10.00",
            },
        )

        probar("CON-003", 200, metodo="GET")

        filas = consultar()

        total = sum(
            fila["cantidad_asignada"]
            for fila in filas
        )

        assert total == Decimal("200.00")
        assert len(filas) == 3

        print("\n=== SALDO FINAL ===")
        print("Total ayuda: 200.00")
        print("Asignado:", total)
        print("Disponible: 0.00")
        print("Asignaciones:", len(filas))
        print("INTEGRIDAD FINAL: PASS")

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

    assert aprobadas == 37, aprobadas

    print(f"\nRESULTADO HTTP: {aprobadas}/37 PASS")


if __name__ == "__main__":
    main()
