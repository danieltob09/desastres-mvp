import time
from threading import Event
from concurrent.futures import ThreadPoolExecutor

import psycopg

from scripts.test_concurrencia_asignaciones import (
    conectar,
    preparar,
    asignar,
    limpiar,
)


def ejecutar_concurrencia(operacion_a, operacion_b):
    lista_a = Event()
    lista_b = Event()
    liberar_a = Event()
    pids = {}

    def transaccion_a():
        with conectar() as conn:
            pids["A"] = conn.info.backend_pid

            operacion_a(conn)

            print("A: operacion ejecutada sin confirmar")
            lista_a.set()

            if not liberar_a.wait(timeout=8):
                raise RuntimeError("Tiempo de espera agotado")

        return ("COMMIT", None, None)

    def transaccion_b():
        if not lista_a.wait(timeout=5):
            raise RuntimeError("A no esta preparada")

        try:
            with conectar() as conn:
                pids["B"] = conn.info.backend_pid
                lista_b.set()

                operacion_b(conn)

            return ("COMMIT", None, None)

        except psycopg.Error as exc:
            return (
                "ROLLBACK",
                exc.sqlstate,
                exc.diag.message_primary
            )

    bloqueo_confirmado = False

    with ThreadPoolExecutor(max_workers=2) as executor:
        futuro_a = executor.submit(transaccion_a)
        futuro_b = executor.submit(transaccion_b)

        try:
            if not lista_b.wait(timeout=6):
                raise RuntimeError("B no esta preparada")

            with conectar() as observador:
                limite = time.monotonic() + 3

                while time.monotonic() < limite:
                    bloqueadores = observador.execute(
                        """
                        SELECT pg_blocking_pids(%s)
                            AS bloqueadores
                        """,
                        (pids["B"],)
                    ).fetchone()["bloqueadores"]

                    if pids["A"] in bloqueadores:
                        bloqueo_confirmado = True
                        print("PASS: bloqueo real confirmado")
                        break

                    time.sleep(0.1)

        finally:
            liberar_a.set()

        resultado_a = futuro_a.result(timeout=20)
        resultado_b = futuro_b.result(timeout=20)

    print("Resultado A:", resultado_a)
    print("Resultado B:", resultado_b)

    return bloqueo_confirmado, resultado_a, resultado_b


def consultar_saldo(id_ayuda):
    with conectar() as conn:
        return conn.execute(
            """
            SELECT
                a.cantidad AS total,
                COALESCE(SUM(an.cantidad_asignada), 0)
                    AS asignado,
                a.cantidad -
                    COALESCE(SUM(an.cantidad_asignada), 0)
                    AS disponible,
                COUNT(an.id_ayuda_necesidad)
                    AS asignaciones
            FROM public.ayudas AS a
            LEFT JOIN public.ayudas_necesidades AS an
                ON a.id_ayuda = an.id_ayuda
            WHERE a.id_ayuda = %s
            GROUP BY a.id_ayuda, a.cantidad
            """,
            (id_ayuda,)
        ).fetchone()


def probar_con_001():
    print("\nCON-001: INSERT contra reduccion de ayuda")

    ids = preparar()

    try:
        def operacion_a(conn):
            asignar(
                conn,
                ids["ayuda"],
                ids["necesidades"][1]
            )

        def operacion_b(conn):
            conn.execute(
                """
                UPDATE public.ayudas
                SET cantidad = 160
                WHERE id_ayuda = %s
                """,
                (ids["ayuda"],)
            )

        bloqueo, resultado_a, resultado_b = (
            ejecutar_concurrencia(
                operacion_a,
                operacion_b
            )
        )

        saldo = consultar_saldo(ids["ayuda"])

        print("Saldo final:", saldo)

        comprobaciones = {
            "Bloqueo confirmado": bloqueo,
            "A confirmada": resultado_a[0] == "COMMIT",
            "B rechazada": resultado_b[0] == "ROLLBACK",
            "SQLSTATE correcto": resultado_b[1] == "P0001",
            "Motivo correcto": resultado_b[2] ==
                "La cantidad de la ayuda es inferior a lo asignado",
            "Total conservado": saldo["total"] == 200,
            "Asignado correcto": saldo["asignado"] == 190,
            "Disponible correcto": saldo["disponible"] == 10,
            "Numero de asignaciones": saldo["asignaciones"] == 2
        }

        for nombre, correcto in comprobaciones.items():
            print("PASS" if correcto else "FAIL", nombre)

        return all(comprobaciones.values())

    finally:
        limpiar(ids)



def probar_con_002():
    print("\nCON-002: UPDATE contra reduccion de necesidad")

    ids = preparar()

    try:
        necesidad = ids["necesidades"][0]

        def operacion_a(conn):
            resultado = conn.execute(
                """
                UPDATE public.ayudas_necesidades
                SET cantidad_asignada = 190
                WHERE id_ayuda = %s
                AND id_necesidad = %s
                """,
                (ids["ayuda"], necesidad)
            )

            if resultado.rowcount != 1:
                raise RuntimeError("Asignacion no encontrada")

        def operacion_b(conn):
            conn.execute(
                """
                UPDATE public.necesidades
                SET cantidad_requerida = 160
                WHERE id_necesidad = %s
                """,
                (necesidad,)
            )

        bloqueo, resultado_a, resultado_b = (
            ejecutar_concurrencia(
                operacion_a,
                operacion_b
            )
        )

        with conectar() as conn:
            saldo = conn.execute(
                """
                SELECT
                    n.cantidad_requerida AS requerido,
                    COALESCE(SUM(an.cantidad_asignada), 0)
                        AS asignado,
                    n.cantidad_requerida -
                        COALESCE(SUM(an.cantidad_asignada), 0)
                        AS pendiente,
                    COUNT(an.id_ayuda_necesidad)
                        AS asignaciones
                FROM public.necesidades AS n
                LEFT JOIN public.ayudas_necesidades AS an
                    ON n.id_necesidad = an.id_necesidad
                WHERE n.id_necesidad = %s
                GROUP BY
                    n.id_necesidad,
                    n.cantidad_requerida
                """,
                (necesidad,)
            ).fetchone()

        print("Saldo final:", saldo)

        comprobaciones = {
            "Bloqueo confirmado": bloqueo,
            "A confirmada": resultado_a[0] == "COMMIT",
            "B rechazada": resultado_b[0] == "ROLLBACK",
            "SQLSTATE correcto": resultado_b[1] == "P0001",
            "Motivo correcto": resultado_b[2] ==
                "La cantidad requerida es inferior a lo asignado",
            "Necesidad conservada": saldo["requerido"] == 500,
            "Asignado correcto": saldo["asignado"] == 190,
            "Pendiente correcto": saldo["pendiente"] == 310,
            "Numero de asignaciones": saldo["asignaciones"] == 1
        }

        for nombre, correcto in comprobaciones.items():
            print("PASS" if correcto else "FAIL", nombre)

        return all(comprobaciones.values())

    finally:
        limpiar(ids)



def probar_con_003():
    print("\nCON-003: dos ayudas, misma necesidad")

    ids = preparar()
    ayuda_b = None

    try:
        necesidad = ids["necesidades"][1]

        with conectar() as conn:
            conn.execute(
                """
                UPDATE public.ayudas
                SET cantidad = 350
                WHERE id_ayuda = %s
                """,
                (ids["ayuda"],)
            )

            conn.execute(
                """
                UPDATE public.necesidades
                SET cantidad_requerida = 60
                WHERE id_necesidad = %s
                """,
                (necesidad,)
            )

            ayuda_b = conn.execute(
                """
                INSERT INTO public.ayudas (
                    id_afectacion,
                    id_organizacion,
                    id_recurso,
                    cantidad,
                    fecha_entrega_prevista,
                    estado
                )
                VALUES (
                    %s, %s, %s, 200,
                    CURRENT_DATE, 'registrada'
                )
                RETURNING id_ayuda
                """,
                (
                    ids["afectacion"],
                    ids["organizacion"],
                    ids["recurso"]
                )
            ).fetchone()["id_ayuda"]

        def operacion_a(conn):
            asignar(
                conn,
                ids["ayuda"],
                necesidad
            )

        def operacion_b(conn):
            asignar(
                conn,
                ayuda_b,
                necesidad
            )

        bloqueo, resultado_a, resultado_b = (
            ejecutar_concurrencia(
                operacion_a,
                operacion_b
            )
        )

        with conectar() as conn:
            saldo = conn.execute(
                """
                SELECT
                    n.cantidad_requerida AS requerido,
                    COALESCE(SUM(an.cantidad_asignada), 0)
                        AS asignado,
                    n.cantidad_requerida -
                        COALESCE(SUM(an.cantidad_asignada), 0)
                        AS pendiente,
                    COUNT(an.id_ayuda_necesidad)
                        AS asignaciones
                FROM public.necesidades AS n
                LEFT JOIN public.ayudas_necesidades AS an
                    ON n.id_necesidad = an.id_necesidad
                WHERE n.id_necesidad = %s
                GROUP BY
                    n.id_necesidad,
                    n.cantidad_requerida
                """,
                (necesidad,)
            ).fetchone()

        saldo_a = consultar_saldo(ids["ayuda"])
        saldo_b = consultar_saldo(ayuda_b)

        print("Saldo necesidad:", saldo)
        print("Saldo ayuda A:", saldo_a)
        print("Saldo ayuda B:", saldo_b)

        comprobaciones = {
            "Ayudas independientes":
                ids["ayuda"] != ayuda_b,
            "Bloqueo confirmado": bloqueo,
            "A confirmada": resultado_a[0] == "COMMIT",
            "B rechazada": resultado_b[0] == "ROLLBACK",
            "SQLSTATE correcto": resultado_b[1] == "P0001",
            "Motivo correcto": resultado_b[2] ==
                "Cantidad asignada supera la necesidad requerida",
            "Necesidad conservada": saldo["requerido"] == 60,
            "Asignado correcto": saldo["asignado"] == 40,
            "Pendiente correcto": saldo["pendiente"] == 20,
            "Numero de asignaciones": saldo["asignaciones"] == 1,
            "Saldo ayuda A": saldo_a["disponible"] == 160,
            "Saldo ayuda B": saldo_b["disponible"] == 200
        }

        for nombre, correcto in comprobaciones.items():
            print("PASS" if correcto else "FAIL", nombre)

        return all(comprobaciones.values())

    finally:
        if ayuda_b is not None:
            with conectar() as conn:
                conn.execute(
                    """
                    DELETE FROM public.ayudas_necesidades
                    WHERE id_ayuda = %s
                    """,
                    (ayuda_b,)
                )

                conn.execute(
                    """
                    DELETE FROM public.ayudas
                    WHERE id_ayuda = %s
                    """,
                    (ayuda_b,)
                )

        limpiar(ids)



def probar_con_004():
    print("\nCON-004: UPDATE contra INSERT")

    ids = preparar()

    try:
        def operacion_a(conn):
            resultado = conn.execute(
                """
                UPDATE public.ayudas_necesidades
                SET cantidad_asignada = 180
                WHERE id_ayuda = %s
                AND id_necesidad = %s
                """,
                (
                    ids["ayuda"],
                    ids["necesidades"][0]
                )
            )

            if resultado.rowcount != 1:
                raise RuntimeError("Asignacion no encontrada")

        def operacion_b(conn):
            asignar(
                conn,
                ids["ayuda"],
                ids["necesidades"][1]
            )

        bloqueo, resultado_a, resultado_b = (
            ejecutar_concurrencia(
                operacion_a,
                operacion_b
            )
        )

        saldo = consultar_saldo(ids["ayuda"])

        with conectar() as conn:
            asignaciones = conn.execute(
                """
                SELECT
                    id_necesidad,
                    cantidad_asignada
                FROM public.ayudas_necesidades
                WHERE id_ayuda = %s
                ORDER BY id_necesidad
                """,
                (ids["ayuda"],)
            ).fetchall()

        print("Saldo final:", saldo)
        print("Asignaciones:", asignaciones)

        comprobaciones = {
            "Bloqueo confirmado": bloqueo,
            "A confirmada": resultado_a[0] == "COMMIT",
            "B rechazada": resultado_b[0] == "ROLLBACK",
            "SQLSTATE correcto": resultado_b[1] == "P0001",
            "Motivo correcto": resultado_b[2] ==
                "Cantidad asignada supera la disponibilidad de la ayuda",
            "Total conservado": saldo["total"] == 200,
            "Asignado correcto": saldo["asignado"] == 180,
            "Disponible correcto": saldo["disponible"] == 20,
            "Numero de asignaciones": saldo["asignaciones"] == 1,
            "Asignacion original conservada":
                len(asignaciones) == 1
                and asignaciones[0]["id_necesidad"] ==
                    ids["necesidades"][0]
                and asignaciones[0]["cantidad_asignada"] == 180
        }

        for nombre, correcto in comprobaciones.items():
            print("PASS" if correcto else "FAIL", nombre)

        return all(comprobaciones.values())

    finally:
        limpiar(ids)



def probar_cambio_recurso(codigo, campo, valor):
    print(f"\n{codigo}: cambio concurrente de {campo}")

    cambios = {
        "id_categoria": """
            UPDATE public.recursos
            SET id_categoria = %s
            WHERE id_recurso = %s
        """,
        "unidad_medida": """
            UPDATE public.recursos
            SET unidad_medida = %s
            WHERE id_recurso = %s
        """
    }

    sentencia = cambios[campo]
    ids = preparar()

    try:
        # Eliminar exclusivamente la asignacion
        # inicial del escenario ficticio.

        with conectar() as conn:
            resultado = conn.execute(
                """
                DELETE FROM public.ayudas_necesidades
                WHERE id_ayuda = %s
                """,
                (ids["ayuda"],)
            )

            if resultado.rowcount != 1:
                raise RuntimeError("Escenario inicial incorrecto")

        inicial = consultar_saldo(ids["ayuda"])

        if inicial["asignaciones"] != 0:
            raise RuntimeError("Existen asignaciones previas")

        print("PASS: recurso sin asignaciones iniciales")

        def operacion_a(conn):
            asignar(
                conn,
                ids["ayuda"],
                ids["necesidades"][0]
            )

        def operacion_b(conn):
            resultado = conn.execute(
                sentencia,
                (valor, ids["recurso"])
            )

            if resultado.rowcount != 1:
                raise RuntimeError("Recurso no encontrado")

        bloqueo, resultado_a, resultado_b = (
            ejecutar_concurrencia(
                operacion_a,
                operacion_b
            )
        )

        with conectar() as conn:
            recurso = conn.execute(
                """
                SELECT id_categoria, unidad_medida
                FROM public.recursos
                WHERE id_recurso = %s
                """,
                (ids["recurso"],)
            ).fetchone()

        saldo = consultar_saldo(ids["ayuda"])

        print("Recurso final:", recurso)
        print("Saldo final:", saldo)

        comprobaciones = {
            "Sin asignaciones iniciales":
                inicial["asignaciones"] == 0,
            "Bloqueo confirmado": bloqueo,
            "A confirmada": resultado_a[0] == "COMMIT",
            "B rechazada": resultado_b[0] == "ROLLBACK",
            "SQLSTATE correcto": resultado_b[1] == "P0001",
            "Motivo correcto": resultado_b[2] ==
                "No se permite cambiar la categoria o unidad de un recurso con ayudas registradas",
            "Categoria conservada":
                recurso["id_categoria"] == 2,
            "Unidad conservada":
                recurso["unidad_medida"] == "litros",
            "Total conservado": saldo["total"] == 200,
            "Asignado correcto": saldo["asignado"] == 40,
            "Disponible correcto": saldo["disponible"] == 160,
            "Numero de asignaciones": saldo["asignaciones"] == 1
        }

        for nombre, correcto in comprobaciones.items():
            print("PASS" if correcto else "FAIL", nombre)

        return all(comprobaciones.values())

    finally:
        limpiar(ids)


def probar_con_005():
    return probar_cambio_recurso(
        "CON-005",
        "id_categoria",
        7
    )


def probar_con_006():
    return probar_cambio_recurso(
        "CON-006",
        "unidad_medida",
        "kg"
    )


def main():
    pruebas = [
        ("CON-001", probar_con_001),
        ("CON-002", probar_con_002),
        ("CON-003", probar_con_003),
        ("CON-004", probar_con_004),
        ("CON-005", probar_con_005),
        ("CON-006", probar_con_006)
    ]

    superadas = 0

    for nombre, prueba in pruebas:
        if not prueba():
            raise SystemExit(f"{nombre} FAIL")

        print(f"{nombre} PASS")
        superadas += 1

    print(f"\nPRUEBAS SUPERADAS: {superadas}/{len(pruebas)}")


if __name__ == "__main__":
    main()
