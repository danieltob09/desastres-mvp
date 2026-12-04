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

    marca = f"LAB-HUM-006-{secrets.token_hex(8)}"
    correo = f"{marca.lower()}@example.invalid"
    password = secrets.token_urlsafe(24)

    ids = {}
    creadas = []
    aprobadas = 0

    def validar(nombre, condicion):

        nonlocal aprobadas

        if not condicion:
            raise RuntimeError(f"{nombre}: FAIL")

        aprobadas += 1
        print(f"{nombre}: PASS")

    def probar(nombre, metodo, esperado,
               datos=None, token=None, detalle=None):

        codigo, respuesta = solicitar(
            metodo,
            "/admin/ayudas",
            datos,
            token
        )

        condicion = codigo == esperado

        if detalle is not None:
            condicion = (
                condicion
                and isinstance(respuesta, dict)
                and respuesta.get("detail") == detalle
            )

        if not condicion:
            print("RESPUESTA:", respuesta)

        validar(
            f"{nombre} | HTTP {codigo}",
            condicion
        )

        return respuesta

    try:

        print("\n=== PREPARACION ===")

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
                    "No existe desastre verificado"
                )

            ids["comunidad"] = conn.execute("""
                INSERT INTO public.comunidades (
                    id_municipio, nombre,
                    poblacion_estimada
                )
                VALUES (%s, %s, 250)
                RETURNING id_comunidad
            """, (
                desastre["id_municipio"], marca
            )).fetchone()["id_comunidad"]

            ids["afectacion"] = conn.execute("""
                INSERT INTO public.afectaciones (
                    id_desastre, id_comunidad,
                    personas_afectadas,
                    familias_afectadas,
                    descripcion, fecha_reporte
                )
                VALUES (%s, %s, 100, 25, %s, %s)
                RETURNING id_afectacion
            """, (
                desastre["id_desastre"],
                ids["comunidad"],
                marca,
                date.today()
            )).fetchone()["id_afectacion"]

            for estado in (True, False):

                sufijo = "activa" if estado else "inactiva"

                ids[f"categoria_{sufijo}"] = conn.execute("""
                    INSERT INTO public.categorias_necesidad (
                        nombre, estado
                    )
                    VALUES (%s, %s)
                    RETURNING id_categoria
                """, (
                    f"{marca}-{sufijo}", estado
                )).fetchone()["id_categoria"]

                ids[f"organizacion_{sufijo}"] = conn.execute("""
                    INSERT INTO public.organizaciones (
                        nombre, tipo, estado
                    )
                    VALUES (%s, 'humanitaria', %s)
                    RETURNING id_organizacion
                """, (
                    f"{marca}-{sufijo}", estado
                )).fetchone()["id_organizacion"]

            recursos = (
                (
                    "recurso_activo",
                    ids["categoria_activa"],
                    True
                ),
                (
                    "recurso_inactivo",
                    ids["categoria_activa"],
                    False
                ),
                (
                    "recurso_categoria_inactiva",
                    ids["categoria_inactiva"],
                    True
                )
            )

            for clave, categoria, estado in recursos:

                ids[clave] = conn.execute("""
                    INSERT INTO public.recursos (
                        id_categoria, nombre,
                        unidad_medida, estado
                    )
                    VALUES (%s, %s, 'litros', %s)
                    RETURNING id_recurso
                """, (
                    categoria,
                    f"{marca}-{clave}",
                    estado
                )).fetchone()["id_recurso"]

            ids["usuario"] = conn.execute("""
                INSERT INTO public.usuarios (
                    id_rol, nombres, apellidos,
                    correo, contrasena_hash, estado
                )
                VALUES (
                    %s, 'Prueba', 'HUM-006',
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
                ("organizaciones", "id_organizacion"),
                ("recursos", "id_recurso")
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

        datos = {
            "id_afectacion": ids["afectacion"],
            "id_organizacion": ids["organizacion_activa"],
            "id_recurso": ids["recurso_activo"],
            "id_categoria_esperada": ids["categoria_activa"],
            "unidad_medida_esperada": "litros",
            "cantidad": "500.00",
            "fecha_entrega_prevista": date.today().isoformat(),
            "descripcion": marca
        }

        print("\n=== PRUEBAS FUNCIONALES ===")

        probar("AYU-001", "GET", 200, token=token)

        print("\n=== CONTRATO DE FECHAS ===")

        payload_sin_fecha = {
            **datos,
            "descripcion": f"{marca}-FEC-001"
        }

        payload_sin_fecha.pop("fecha_entrega_prevista")

        probar(
            "FEC-001", "POST", 422,
            datos=payload_sin_fecha,
            token=token
        )

        payload_anterior = {
            **datos,
            "fecha_entrega": datos["fecha_entrega_prevista"],
            "descripcion": f"{marca}-FEC-002"
        }

        probar(
            "FEC-002", "POST", 422,
            datos=payload_anterior,
            token=token
        )

        payload_efectiva = {
            **datos,
            "fecha_entrega_efectiva": date.today().isoformat(),
            "descripcion": f"{marca}-FEC-003"
        }

        probar(
            "FEC-003", "POST", 422,
            datos=payload_efectiva,
            token=token
        )

        casos = [
            ("AYU-002", {}, 201, None),

            ("AYU-003", {
                "id_afectacion": inexistentes["afectaciones"]
            }, 422, "La afectacion indicada no existe."),

            ("AYU-004", {
                "id_organizacion": inexistentes["organizaciones"]
            }, 422, "La organizacion indicada no existe."),

            ("AYU-005", {
                "id_recurso": inexistentes["recursos"]
            }, 422, "El recurso indicado no existe."),

            ("AYU-006", {
                "id_recurso": ids["recurso_inactivo"]
            }, 409, "El recurso se encuentra inactivo."),

            ("AYU-007", {
                "id_organizacion": ids["organizacion_inactiva"]
            }, 201, None),

            ("AYU-008", {
                "id_recurso": ids["recurso_categoria_inactiva"],
                "id_categoria_esperada": ids["categoria_inactiva"]
            }, 201, None),

            ("AYU-009", {
                "id_categoria_esperada": ids["categoria_inactiva"]
            }, 409,
                "La categoria del recurso no coincide "
                "con la categoria esperada."),

            ("AYU-010", {
                "unidad_medida_esperada": "kilogramos"
            }, 409,
                "La unidad de medida del recurso no "
                "coincide con la unidad esperada."),

            ("AYU-011", {
                "unidad_medida_esperada": "  LITROS  "
            }, 201, None),

            ("AYU-012", {
                "cantidad": "-10"
            }, 422, None),

            ("AYU-013", {
                "cantidad": "0"
            }, 422, None),

            ("AYU-014", {
                "cantidad": "10.123"
            }, 422, None),

            ("AYU-015", {
                "estado": "verificada"
            }, 422, None),

            ("AYU-016", {
                "fecha_entrega_prevista": "fecha-invalida"
            }, 422, None),

            ("AYU-017", {
                "id_organizacion": ids["organizacion_inactiva"],
                "id_recurso": ids["recurso_categoria_inactiva"],
                "id_categoria_esperada": ids["categoria_inactiva"]
            }, 201, None)
        ]

        for nombre, cambios, esperado, detalle in casos:

            payload = {
                **datos,
                **cambios,
                "descripcion": f"{marca}-{nombre}"
            }

            respuesta = probar(
                nombre, "POST", esperado,
                payload, token, detalle
            )

            if esperado == 201:

                creadas.append({
                    "id_ayuda": respuesta["id_ayuda"],
                    "estado": respuesta["estado"],
                    "respuesta_post": respuesta,
                    "datos": payload
                })

        print("\n=== INTEGRIDAD ===")

        validar(
            "INT-001 | Cinco ayudas creadas",
            len(creadas) == 5
        )

        validar(
            "INT-002 | Estados iniciales",
            all(
                ayuda["estado"] == "registrada"
                for ayuda in creadas
            )
        )

        with conectar() as conn:

            filas = conn.execute("""
                SELECT *
                FROM public.ayudas
                WHERE id_afectacion = %s
            """, (ids["afectacion"],)).fetchall()

        por_id = {
            fila["id_ayuda"]: fila
            for fila in filas
        }

        validar(
            "FEC-004 | Fecha efectiva NULL en PostgreSQL",
            len(filas) == 5
            and all(
                fila["fecha_entrega_efectiva"] is None
                for fila in filas
            )
        )

        validar(
            "FEC-005 | Fecha efectiva NULL en POST",
            len(creadas) == 5
            and all(
                "fecha_entrega_efectiva" in a["respuesta_post"]
                and a["respuesta_post"]["fecha_entrega_efectiva"] is None
                for a in creadas
            )
        )

        validar(
            "INT-003 | Persistencia exacta",
            len(filas) == 5
            and set(por_id) == {
                ayuda["id_ayuda"]
                for ayuda in creadas
            }
            and all(
                por_id[a["id_ayuda"]]["cantidad"]
                    == Decimal("500.00")
                and por_id[a["id_ayuda"]]["estado"]
                    == "registrada"
                and por_id[a["id_ayuda"]]["id_organizacion"]
                    == a["datos"]["id_organizacion"]
                and por_id[a["id_ayuda"]]["id_recurso"]
                    == a["datos"]["id_recurso"]
                and por_id[a["id_ayuda"]]["descripcion"]
                    == a["datos"]["descripcion"]
                and por_id[a["id_ayuda"]]["fecha_entrega_prevista"]
                    == date.fromisoformat(
                        a["datos"]["fecha_entrega_prevista"]
                    )
                for a in creadas
            )
        )

        codigo, listado = solicitar(
            "GET", "/admin/ayudas", token=token
        )

        propias = {
            fila["id_ayuda"]: fila
            for fila in listado
            if fila["id_afectacion"] == ids["afectacion"]
        } if codigo == 200 else {}

        validar(
            "INT-004 | Consulta administrativa",
            set(propias) == set(por_id)
        )

        validar(
            "FEC-006 | Fecha efectiva NULL en GET",
            codigo == 200
            and len(propias) == 5
            and all(
                "fecha_entrega_efectiva" in fila
                and fila["fecha_entrega_efectiva"] is None
                for fila in propias.values()
            )
        )

        validar(
            "FEC-007 | Fecha prevista consistente",
            len(creadas) == 5
            and all(
                a["id_ayuda"] in propias
                and a["id_ayuda"] in por_id
                and a["respuesta_post"]["fecha_entrega_prevista"]
                    == a["datos"]["fecha_entrega_prevista"]
                and propias[a["id_ayuda"]]["fecha_entrega_prevista"]
                    == a["datos"]["fecha_entrega_prevista"]
                and por_id[a["id_ayuda"]]["fecha_entrega_prevista"]
                    == date.fromisoformat(
                        a["datos"]["fecha_entrega_prevista"]
                    )
                for a in creadas
            )
        )

        validar(
            "INT-005 | Organizaciones inactivas visibles",
            sum(
                fila["organizacion_activa"] is False
                for fila in propias.values()
            ) == 2
        )

        validar(
            "INT-006 | Categorias inactivas visibles",
            sum(
                fila["categoria_activa"] is False
                for fila in propias.values()
            ) == 2
        )

        print("\n=== HISTORIAL ===")

        with conectar() as conn:

            conn.execute("""
                UPDATE public.recursos
                SET estado = FALSE
                WHERE id_recurso = %s
            """, (ids["recurso_activo"],))

        codigo, listado = solicitar(
            "GET", "/admin/ayudas", token=token
        )

        historicas = [
            fila for fila in listado
            if fila["id_afectacion"] == ids["afectacion"]
            and fila["id_recurso"] == ids["recurso_activo"]
        ] if codigo == 200 else []

        validar(
            "HIST-001 | Recurso desactivado conserva historial",
            len(historicas) == 3
            and all(
                fila["recurso_activo"] is False
                for fila in historicas
            )
        )

        probar(
            "HIST-002 | Bloquear nuevas ayudas",
            "POST", 409, datos, token,
            "El recurso se encuentra inactivo."
        )

        with conectar() as conn:

            conn.execute("""
                UPDATE public.recursos
                SET estado = TRUE
                WHERE id_recurso = %s
            """, (ids["recurso_activo"],))

        print("\n=== SEGURIDAD ===")

        probar("SEG-001A", "GET", 401)
        probar("SEG-001B", "POST", 401, datos)

        for rol in ("investigador", "usuario"):

            with conectar() as conn:

                resultado = conn.execute("""
                    UPDATE public.usuarios
                    SET id_rol = %s
                    WHERE id_usuario = %s
                      AND correo = %s
                """, (
                    roles[rol],
                    ids["usuario"],
                    correo
                ))

                if resultado.rowcount != 1:
                    raise RuntimeError("Cambio de rol fallido")

            probar(
                f"SEG-{rol.upper()}-GET",
                "GET", 403, token=token
            )

            probar(
                f"SEG-{rol.upper()}-POST",
                "POST", 403, datos, token
            )

        with conectar() as conn:

            total = conn.execute("""
                SELECT COUNT(*) AS total
                FROM public.ayudas
                WHERE id_afectacion = %s
            """, (ids["afectacion"],)).fetchone()["total"]

        validar(
            "INT-007 | Sin escrituras indebidas",
            total == 5
        )

    finally:

        print("\n=== LIMPIEZA ===")

        with conectar() as conn:

            if "afectacion" in ids:

                resultado = conn.execute("""
                    DELETE FROM public.ayudas
                    WHERE id_afectacion = %s
                """, (ids["afectacion"],))

                print("Ayudas:", resultado.rowcount)

                conn.execute("""
                    DELETE FROM public.afectaciones
                    WHERE id_afectacion = %s
                      AND descripcion = %s
                """, (ids["afectacion"], marca))

            for clave, identificador in ids.items():

                if clave.startswith("recurso_"):

                    conn.execute("""
                        DELETE FROM public.recursos
                        WHERE id_recurso = %s
                          AND nombre LIKE %s
                    """, (identificador, marca + "-%"))

                elif clave.startswith("organizacion_"):

                    conn.execute("""
                        DELETE FROM public.organizaciones
                        WHERE id_organizacion = %s
                          AND nombre LIKE %s
                    """, (identificador, marca + "-%"))

            for clave, identificador in ids.items():

                if clave.startswith("categoria_"):

                    conn.execute("""
                        DELETE FROM public.categorias_necesidad
                        WHERE id_categoria = %s
                          AND nombre LIKE %s
                    """, (identificador, marca + "-%"))

            if "comunidad" in ids:

                conn.execute("""
                    DELETE FROM public.comunidades
                    WHERE id_comunidad = %s
                      AND nombre = %s
                """, (ids["comunidad"], marca))

            conn.execute("""
                DELETE FROM public.usuarios
                WHERE correo = %s
            """, (correo,))

        with conectar() as conn:

            residual = 0

            for tabla, columna in (
                ("comunidades", "nombre"),
                ("afectaciones", "descripcion"),
                ("organizaciones", "nombre"),
                ("recursos", "nombre"),
                ("categorias_necesidad", "nombre"),
                ("ayudas", "descripcion")
            ):

                residual += conn.execute(f"""
                    SELECT COUNT(*) AS total
                    FROM public.{tabla}
                    WHERE {columna} LIKE %s
                """, (marca + "%",)).fetchone()["total"]

            residual += conn.execute("""
                SELECT COUNT(*) AS total
                FROM public.ayudas
                WHERE id_afectacion = %s
            """, (
                ids.get("afectacion"),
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

    total_esperado = 40

    if aprobadas != total_esperado:
        raise RuntimeError("Cantidad de pruebas inesperada")

    print(f"\nRESULTADO: {aprobadas}/{total_esperado} PASS")


if __name__ == "__main__":
    main()
