import os
import time
from uuid import uuid4
from threading import Event
from concurrent.futures import ThreadPoolExecutor

import psycopg

LAB_DATABASE = "desastres_seguridad_test_20261123203623"
os.environ["DB_NAME"] = LAB_DATABASE

from backend.database import get_connection


def conectar():
    conn = get_connection()

    try:
        conn.execute(
            "SET TRANSACTION ISOLATION LEVEL READ COMMITTED"
        )

        db = conn.execute(
            "SELECT current_database() AS db"
        ).fetchone()["db"]

        if db != LAB_DATABASE:
            raise RuntimeError("Base de datos incorrecta")

        conn.execute("SET LOCAL lock_timeout = '10s'")
        conn.execute("SET LOCAL statement_timeout = '15s'")

        return conn

    except Exception:
        conn.close()
        raise


def preparar():
    marca = f"LAB-ASG010-{uuid4().hex[:12]}"
    ids = {}

    with conectar() as conn:
        ids["comunidad"] = conn.execute(
            """
            INSERT INTO public.comunidades
                (id_municipio, nombre, poblacion_estimada)
            VALUES (149, %s, 250)
            RETURNING id_comunidad
            """,
            (marca,)
        ).fetchone()["id_comunidad"]

        ids["afectacion"] = conn.execute(
            """
            INSERT INTO public.afectaciones
                (id_desastre, id_comunidad,
                 personas_afectadas, familias_afectadas,
                 fecha_reporte)
            VALUES (3, %s, 100, 25, CURRENT_DATE)
            RETURNING id_afectacion
            """,
            (ids["comunidad"],)
        ).fetchone()["id_afectacion"]

        ids["organizacion"] = conn.execute(
            """
            INSERT INTO public.organizaciones (nombre, tipo)
            VALUES (%s, 'humanitaria')
            RETURNING id_organizacion
            """,
            (marca,)
        ).fetchone()["id_organizacion"]

        ids["recurso"] = conn.execute(
            """
            INSERT INTO public.recursos
                (id_categoria, nombre, unidad_medida)
            VALUES (2, %s, 'litros')
            RETURNING id_recurso
            """,
            (marca,)
        ).fetchone()["id_recurso"]

        ids["necesidades"] = []

        for nombre in ("Inicial", "A", "B"):
            necesidad = conn.execute(
                """
                INSERT INTO public.necesidades
                    (id_afectacion, id_categoria,
                     descripcion, cantidad_requerida,
                     unidad_medida, prioridad)
                VALUES (%s, 2, %s, 500, 'litros', 'alta')
                RETURNING id_necesidad
                """,
                (ids["afectacion"], f"{marca}-{nombre}")
            ).fetchone()["id_necesidad"]

            ids["necesidades"].append(necesidad)

        ids["ayuda"] = conn.execute(
            """
            INSERT INTO public.ayudas
                (id_afectacion, id_organizacion,
                 id_recurso, cantidad,
                 fecha_entrega_prevista, estado)
            VALUES (%s, %s, %s, 200,
                    CURRENT_DATE, 'registrada')
            RETURNING id_ayuda
            """,
            (
                ids["afectacion"],
                ids["organizacion"],
                ids["recurso"]
            )
        ).fetchone()["id_ayuda"]

        conn.execute(
            """
            INSERT INTO public.ayudas_necesidades
                (id_ayuda, id_necesidad, cantidad_asignada)
            VALUES (%s, %s, 150)
            """,
            (ids["ayuda"], ids["necesidades"][0])
        )

    print("Escenario confirmado:", marca)
    print("Identificadores:", ids)
    return ids


def asignar(conn, ayuda, necesidad):
    conn.execute(
        """
        INSERT INTO public.ayudas_necesidades
            (id_ayuda, id_necesidad, cantidad_asignada)
        VALUES (%s, %s, 40)
        """,
        (ayuda, necesidad)
    )


def limpiar(ids):
    with conectar() as conn:
        operaciones = [
            (
                "DELETE FROM public.ayudas_necesidades "
                "WHERE id_ayuda = %s",
                ids["ayuda"]
            ),
            (
                "DELETE FROM public.ayudas WHERE id_ayuda = %s",
                ids["ayuda"]
            ),
            (
                "DELETE FROM public.necesidades "
                "WHERE id_necesidad = ANY(%s)",
                ids["necesidades"]
            ),
            (
                "DELETE FROM public.afectaciones "
                "WHERE id_afectacion = %s",
                ids["afectacion"]
            ),
            (
                "DELETE FROM public.recursos WHERE id_recurso = %s",
                ids["recurso"]
            ),
            (
                "DELETE FROM public.organizaciones "
                "WHERE id_organizacion = %s",
                ids["organizacion"]
            ),
            (
                "DELETE FROM public.comunidades "
                "WHERE id_comunidad = %s",
                ids["comunidad"]
            )
        ]

        for sql, valor in operaciones:
            conn.execute(sql, (valor,))

    print("Limpieza de registros temporales completada")


def probar(ids):
    lista_a = Event()
    lista_b = Event()
    liberar_a = Event()
    pids = {}

    def transaccion_a():
        with conectar() as conn:
            pids["A"] = conn.info.backend_pid

            asignar(
                conn,
                ids["ayuda"],
                ids["necesidades"][1]
            )

            print("A: asignacion de 40 litros sin confirmar")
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

                asignar(
                    conn,
                    ids["ayuda"],
                    ids["necesidades"][2]
                )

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

    with conectar() as conn:
        saldo = conn.execute(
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
            (ids["ayuda"],)
        ).fetchone()

    print("Saldo final:", saldo)

    comprobaciones = {
        "Bloqueo confirmado": bloqueo_confirmado,
        "A confirmada": resultado_a[0] == "COMMIT",
        "B rechazada": resultado_b[0] == "ROLLBACK",
        "SQLSTATE correcto": resultado_b[1] == "P0001",
        "Motivo correcto": resultado_b[2] ==
            "Cantidad asignada supera la disponibilidad de la ayuda",
        "Total conservado": saldo["total"] == 200,
        "Asignado correcto": saldo["asignado"] == 190,
        "Disponible correcto": saldo["disponible"] == 10,
        "Numero de asignaciones": saldo["asignaciones"] == 2
    }

    for nombre, correcto in comprobaciones.items():
        print("PASS" if correcto else "FAIL", nombre)

    return all(comprobaciones.values())


def main():
    ids = preparar()

    try:
        correcto = probar(ids)
    finally:
        limpiar(ids)

    if not correcto:
        raise SystemExit("ASG-010 FAIL")

    print("ASG-010 PASS")


if __name__ == "__main__":
    main()
