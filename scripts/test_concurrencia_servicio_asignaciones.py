import time

from decimal import Decimal
from threading import Event
from concurrent.futures import ThreadPoolExecutor
from unittest.mock import patch

from scripts.test_concurrencia_asignaciones import (
    conectar,
    preparar,
    limpiar,
)

from scripts.test_http_estados import (
    comprobar_laboratorio_vacio,
)

from scripts.test_servicio_estados import (
    conexion_servicio,
)

from backend.humanitaria import service

from backend.humanitaria.schemas import AsignacionCreate


def datos(ayuda, necesidad, cantidad="40.00"):

    return AsignacionCreate(
        id_ayuda=ayuda,
        id_necesidad=necesidad,
        cantidad_asignada=cantidad,
    )


def consultar():

    with conectar() as conn:

        return conn.execute("""
            SELECT *
            FROM public.ayudas_necesidades
            ORDER BY id_ayuda_necesidad
        """).fetchall()


def probar_afectaciones(ids):

    otros = preparar()

    try:

        antes = consultar()

        with patch.object(
            service,
            "get_connection",
            conexion_servicio,
        ):

            try:

                service.crear_asignacion(
                    datos(
                        ids["ayuda"],
                        otros["necesidades"][1],
                    )
                )

            except service.ConflictoHumanitario as exc:

                assert str(exc) == (
                    "La ayuda y la necesidad pertenecen "
                    "a afectaciones diferentes."
                )

            else:

                raise AssertionError(
                    "Asignacion incompatible aceptada"
                )

        assert consultar() == antes

        print("CMP-003 | Afectaciones diferentes: PASS")

    finally:

        limpiar(otros)


def probar_concurrencia(ids):

    lista_a = Event()
    lista_b = Event()
    liberar_a = Event()

    pids = {}

    ayuda = ids["ayuda"]
    inicial, necesidad_a, necesidad_b = ids["necesidades"]

    originales = consultar()

    assert len(originales) == 1

    def abrir_servicio():

        conn = conexion_servicio()

        try:

            conn.execute("SET lock_timeout = '10s'")
            conn.execute("SET statement_timeout = '15s'")
            conn.commit()

            pids["B"] = conn.info.backend_pid

            lista_b.set()

            return conn

        except Exception:

            conn.close()
            raise

    def transaccion_a():

        with conectar() as conn:

            pids["A"] = conn.info.backend_pid

            conn.execute("""
                INSERT INTO public.ayudas_necesidades (
                    id_ayuda,
                    id_necesidad,
                    cantidad_asignada
                )
                VALUES (%s, %s, 40)
            """, (ayuda, necesidad_a))

            print("A: 40 litros sin confirmar")

            lista_a.set()

            if not liberar_a.wait(timeout=8):
                raise RuntimeError("Tiempo agotado en A")

        return "COMMIT"

    def transaccion_b():

        if not lista_a.wait(timeout=5):
            raise RuntimeError("A no esta preparada")

        try:

            with patch.object(
                service,
                "get_connection",
                abrir_servicio,
            ):

                service.crear_asignacion(
                    datos(ayuda, necesidad_b)
                )

        except service.ConflictoHumanitario as exc:

            return ("ROLLBACK", str(exc))

        return ("COMMIT", None)

    bloqueo = False

    with ThreadPoolExecutor(max_workers=2) as executor:

        futuro_a = executor.submit(transaccion_a)
        futuro_b = executor.submit(transaccion_b)

        try:

            if not lista_b.wait(timeout=6):
                raise RuntimeError("B no esta preparada")

            with conectar() as observador:

                limite = time.monotonic() + 3

                while time.monotonic() < limite:

                    bloqueadores = observador.execute("""
                        SELECT pg_blocking_pids(%s)
                            AS bloqueadores
                    """, (
                        pids["B"],
                    )).fetchone()["bloqueadores"]

                    if pids["A"] in bloqueadores:

                        bloqueo = True
                        break

                    time.sleep(0.1)

        finally:

            liberar_a.set()

        resultado_a = futuro_a.result(timeout=20)
        resultado_b = futuro_b.result(timeout=20)

    filas = consultar()

    with conectar() as conn:

        saldo = conn.execute("""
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
                ON an.id_ayuda = a.id_ayuda
            WHERE a.id_ayuda = %s
            GROUP BY a.id_ayuda, a.cantidad
        """, (ayuda,)).fetchone()

    controles = {
        "Bloqueo real confirmado": bloqueo,
        "A confirmada": resultado_a == "COMMIT",
        "B rechazada": resultado_b[0] == "ROLLBACK",
        "Conflicto controlado": resultado_b[1] == (
            "Cantidad asignada supera la "
            "disponibilidad de la ayuda."
        ),
        "Total conservado": saldo["total"] == 200,
        "Asignado correcto": saldo["asignado"] == 190,
        "Disponible correcto": saldo["disponible"] == 10,
        "Numero de asignaciones": saldo["asignaciones"] == 2,
        "Asignacion original intacta": originales[0] in filas,
        "Sin registro rechazado": not any(
            fila["id_necesidad"] == necesidad_b
            for fila in filas
        ),
    }

    print("Resultado A:", resultado_a)
    print("Resultado B:", resultado_b)
    print("Saldo final:", saldo)

    for nombre, correcto in controles.items():

        print("PASS" if correcto else "FAIL", nombre)

    assert all(controles.values())

    print("CONCURRENCIA SERVICIO: 10/10 PASS")

    with patch.object(
        service,
        "get_connection",
        conexion_servicio,
    ):

        resultado = service.crear_asignacion(
            datos(ayuda, necesidad_b, "10.00")
        )

    assert resultado["cantidad_asignada"] == Decimal("10.00")

    finales = consultar()

    assert len(finales) == 3

    assert sum(
        fila["cantidad_asignada"]
        for fila in finales
    ) == Decimal("200.00")

    print("RECUPERACION TRAS CONFLICTO: PASS")


def main():

    comprobar_laboratorio_vacio()

    ids = preparar()

    try:

        probar_afectaciones(ids)

        probar_concurrencia(ids)

    finally:

        limpiar(ids)

        comprobar_laboratorio_vacio()

    print("BATERIA SERVICIO ASIGNACIONES: PASS")


if __name__ == "__main__":
    main()
