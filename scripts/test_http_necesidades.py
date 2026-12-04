import secrets
from datetime import date
from decimal import Decimal

from scripts.test_concurrencia_asignaciones import conectar
from scripts.test_http_humanitaria import solicitar
from backend.auth.security import hash_password

LAB = "desastres_seguridad_test_20261123203623"


def main():

    codigo, health = solicitar("GET", "/health")

    if codigo != 200 or health.get("base_datos") != LAB:
        raise RuntimeError("Laboratorio incorrecto")

    print("LABORATORIO VALIDADO: PASS")

    marca = f"LAB-HUM-005-{secrets.token_hex(8)}"
    correo = f"{marca.lower()}@example.invalid"
    password = secrets.token_urlsafe(24)

    aprobadas = 0
    comunidad_id = None
    afectacion_id = None
    categoria_id = None
    user_id = None

    def validar(nombre, condicion):

        nonlocal aprobadas

        if not condicion:
            raise RuntimeError(f"{nombre}: FAIL")

        aprobadas += 1
        print(f"{nombre}: PASS")

    def probar(nombre, metodo, ruta, esperado,
               datos=None, token=None, detalle=None):

        codigo, respuesta = solicitar(
            metodo, ruta, datos, token
        )

        if codigo != esperado:
            print("RESPUESTA:", respuesta)

        condicion = codigo == esperado

        if detalle is not None:
            condicion = (
                condicion
                and respuesta.get("detail") == detalle
            )

        validar(
            f"{nombre} | HTTP {codigo}",
            condicion
        )

        return respuesta

    try:

        print("\n=== PREPARACION DEL LABORATORIO ===")

        with conectar() as conn:

            roles = {
                fila["nombre"]: fila["id_rol"]
                for fila in conn.execute("""
                    SELECT id_rol, nombre
                    FROM public.roles
                    WHERE estado = TRUE
                """).fetchall()
            }

            desastre = conn.execute("""
                SELECT id_desastre, id_municipio
                FROM public.desastres
                WHERE estado_verificacion = 'verificado'
                ORDER BY id_desastre
                LIMIT 1
            """).fetchone()

            if desastre is None:
                raise RuntimeError(
                    "No existe un desastre verificado"
                )

            categoria = conn.execute("""
                SELECT id_categoria
                FROM public.categorias_necesidad
                WHERE estado = TRUE
                ORDER BY id_categoria
                LIMIT 1
            """).fetchone()

            if categoria is None:
                raise RuntimeError(
                    "No existen categorias activas"
                )

            categoria_activa = categoria["id_categoria"]

            categoria_id = conn.execute("""
                INSERT INTO public.categorias_necesidad (
                    nombre, descripcion, estado
                )
                VALUES (%s, %s, FALSE)
                RETURNING id_categoria
            """, (
                marca,
                "Categoria temporal inactiva"
            )).fetchone()["id_categoria"]

            comunidad_id = conn.execute("""
                INSERT INTO public.comunidades (
                    id_municipio,
                    nombre,
                    poblacion_estimada
                )
                VALUES (%s, %s, 250)
                RETURNING id_comunidad
            """, (
                desastre["id_municipio"],
                marca
            )).fetchone()["id_comunidad"]

            afectacion_id = conn.execute("""
                INSERT INTO public.afectaciones (
                    id_desastre,
                    id_comunidad,
                    personas_afectadas,
                    familias_afectadas,
                    descripcion,
                    fecha_reporte
                )
                VALUES (%s, %s, 100, 25, %s, %s)
                RETURNING id_afectacion
            """, (
                desastre["id_desastre"],
                comunidad_id,
                marca,
                date.today()
            )).fetchone()["id_afectacion"]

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
                    %s, 'Prueba', 'HUM-005',
                    %s, %s, TRUE
                )
                RETURNING id_usuario
            """, (
                roles["administrador"],
                correo,
                hash_password(password)
            )).fetchone()["id_usuario"]

            inexistentes = {}

            for tabla, columna in (
                ("afectaciones", "id_afectacion"),
                ("categorias_necesidad", "id_categoria")
            ):

                fila = conn.execute(f"""
                    SELECT candidato AS id
                    FROM generate_series(1, 10000)
                        AS candidato
                    WHERE NOT EXISTS (
                        SELECT 1
                        FROM public.{tabla}
                        WHERE {columna} = candidato
                    )
                    LIMIT 1
                """).fetchone()

                if fila is None:
                    raise RuntimeError("Sin ID libre")

                inexistentes[tabla] = fila["id"]

        print("DEPENDENCIAS TEMPORALES: PASS")

        codigo, auth = solicitar(
            "POST",
            "/auth/login",
            {
                "correo": correo,
                "contrasena": password
            }
        )

        del password

        if codigo != 200:
            raise RuntimeError("Login fallido")

        token = auth["access_token"]
        del auth

        ruta = "/admin/necesidades"

        datos = {
            "id_afectacion": afectacion_id,
            "id_categoria": categoria_activa,
            "descripcion": marca,
            "cantidad_requerida": "500.00",
            "unidad_medida": "unidades",
            "prioridad": "alta"
        }

        print("\n=== PRUEBAS FUNCIONALES ===")

        probar(
            "NEC-001", "GET", ruta,
            200, token=token
        )

        necesidad = probar(
            "NEC-002", "POST", ruta,
            201, datos, token
        )

        necesidad_id = necesidad["id_necesidad"]

        casos = [
            (
                "NEC-003",
                {
                    "id_afectacion":
                        inexistentes["afectaciones"]
                },
                422,
                "La afectacion indicada no existe."
            ),
            (
                "NEC-004",
                {
                    "id_categoria":
                        inexistentes["categorias_necesidad"]
                },
                422,
                "La categoria indicada no existe."
            ),
            (
                "NEC-005",
                {"id_categoria": categoria_id},
                409,
                "La categoria se encuentra inactiva."
            ),
            (
                "NEC-006",
                {"cantidad_requerida": "-10"},
                422, None
            ),
            (
                "NEC-007",
                {"cantidad_requerida": "0"},
                422, None
            ),
            (
                "NEC-008",
                {"unidad_medida": "   "},
                422, None
            ),
            (
                "NEC-009",
                {"prioridad": "invalida"},
                422, None
            ),
            (
                "NEC-010",
                {"estado": "atendida"},
                422, None
            ),
            (
                "NEC-011",
                {"cantidad_requerida": "10.123"},
                422, None
            ),
            (
                "NEC-012",
                {"descripcion": "   "},
                422, None
            )
        ]

        for nombre, cambios, esperado, detalle in casos:

            payload = {
                **datos,
                "descripcion": marca + "-" + nombre,
                **cambios
            }

            probar(
                nombre, "POST", ruta,
                esperado, payload, token, detalle
            )

        print("\n=== INTEGRIDAD ===")

        validar(
            "INT-001 | Estado inicial",
            necesidad["estado"] == "pendiente"
        )

        with conectar() as conn:

            filas = conn.execute("""
                SELECT *
                FROM public.necesidades
                WHERE id_afectacion = %s
            """, (afectacion_id,)).fetchall()

        validar(
            "INT-002 | Persistencia",
            len(filas) == 1
            and filas[0]["id_necesidad"] == necesidad_id
            and filas[0]["id_categoria"] == categoria_activa
            and filas[0]["cantidad_requerida"]
                == Decimal("500.00")
            and filas[0]["unidad_medida"] == "unidades"
            and filas[0]["prioridad"] == "alta"
            and filas[0]["estado"] == "pendiente"
        )

        codigo, listado = solicitar(
            "GET", ruta, token=token
        )

        validar(
            "INT-003 | Consulta del registro",
            codigo == 200
            and any(
                n["id_necesidad"] == necesidad_id
                and n["comunidad"] == marca
                and n["categoria_activa"] is True
                for n in listado
            )
        )

        print("\n=== SEGURIDAD ===")

        probar(
            "SEG-001A | Anonimo",
            "GET", ruta, 401
        )

        probar(
            "SEG-001B | Anonimo",
            "POST", ruta, 401, datos
        )

        for rol in ("investigador", "usuario"):

            with conectar() as conn:

                resultado = conn.execute("""
                    UPDATE public.usuarios
                    SET id_rol = %s
                    WHERE id_usuario = %s
                      AND correo = %s
                """, (
                    roles[rol],
                    user_id,
                    correo
                ))

                if resultado.rowcount != 1:
                    raise RuntimeError("Cambio de rol fallido")

            probar(
                rol.upper(),
                "GET", ruta, 403,
                token=token
            )

            probar(
                rol.upper(),
                "POST", ruta, 403,
                datos, token
            )

        with conectar() as conn:

            total = conn.execute("""
                SELECT COUNT(*) AS total
                FROM public.necesidades
                WHERE id_afectacion = %s
            """, (afectacion_id,)).fetchone()["total"]

        validar(
            "INT-004 | Sin escrituras no autorizadas",
            total == 1
        )

    finally:

        print("\n=== LIMPIEZA ===")

        with conectar() as conn:

            if afectacion_id is not None:

                resultado = conn.execute("""
                    DELETE FROM public.necesidades
                    WHERE id_afectacion = %s
                """, (afectacion_id,))

                print("Necesidades:", resultado.rowcount)

                conn.execute("""
                    DELETE FROM public.afectaciones
                    WHERE id_afectacion = %s
                      AND descripcion = %s
                """, (afectacion_id, marca))

            if comunidad_id is not None:

                conn.execute("""
                    DELETE FROM public.comunidades
                    WHERE id_comunidad = %s
                      AND nombre = %s
                """, (comunidad_id, marca))

            if categoria_id is not None:

                conn.execute("""
                    DELETE FROM public.categorias_necesidad
                    WHERE id_categoria = %s
                      AND nombre = %s
                """, (categoria_id, marca))

            conn.execute("""
                DELETE FROM public.usuarios
                WHERE correo = %s
            """, (correo,))

        with conectar() as conn:

            residual = 0

            for tabla, columna in (
                ("necesidades", "id_afectacion"),
                ("afectaciones", "id_afectacion"),
                ("comunidades", "id_comunidad"),
                ("categorias_necesidad", "id_categoria")
            ):

                identificadores = {
                    "necesidades": afectacion_id,
                    "afectaciones": afectacion_id,
                    "comunidades": comunidad_id,
                    "categorias_necesidad": categoria_id
                }

                residual += conn.execute(f"""
                    SELECT COUNT(*) AS total
                    FROM public.{tabla}
                    WHERE {columna} = %s
                """, (
                    identificadores[tabla],
                )).fetchone()["total"]

            residual += conn.execute("""
                SELECT COUNT(*) AS total
                FROM public.usuarios
                WHERE correo = %s
            """, (correo,)).fetchone()["total"]

        validar(
            "LIM-001 | Limpieza independiente",
            residual == 0
        )

    print(f"\nRESULTADO: {aprobadas}/23 PASS")


if __name__ == "__main__":
    main()
