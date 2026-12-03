from threading import Barrier
from concurrent.futures import ThreadPoolExecutor

import psycopg

from scripts.test_concurrencia_asignaciones import (
    conectar,
    preparar,
    limpiar,
)


def probar():
    print("\nCON-012: deteccion de interbloqueo")

    ids = preparar()
    barrera = Barrier(2)

    necesidad_a = ids["necesidades"][1]
    necesidad_b = ids["necesidades"][2]

    def transaccion(nombre, primera, segunda):
        try:
            with conectar() as conn:
                resultado = conn.execute(
                    """
                    UPDATE public.necesidades
                    SET cantidad_requerida =
                        cantidad_requerida + 10
                    WHERE id_necesidad = %s
                    """,
                    (primera,)
                )

                if resultado.rowcount != 1:
                    raise RuntimeError("Necesidad no encontrada")

                print(f"{nombre}: primer bloqueo adquirido")

                barrera.wait(timeout=5)

                resultado = conn.execute(
                    """
                    UPDATE public.necesidades
                    SET cantidad_requerida =
                        cantidad_requerida + 10
                    WHERE id_necesidad = %s
                    """,
                    (segunda,)
                )

                if resultado.rowcount != 1:
                    raise RuntimeError("Necesidad no encontrada")

            return ("COMMIT", None, None)

        except psycopg.Error as exc:
            return (
                "ROLLBACK",
                exc.sqlstate,
                exc.diag.message_primary
            )

    try:
        with ThreadPoolExecutor(max_workers=2) as executor:
            futuro_a = executor.submit(
                transaccion,
                "A",
                necesidad_a,
                necesidad_b
            )

            futuro_b = executor.submit(
                transaccion,
                "B",
                necesidad_b,
                necesidad_a
            )

            resultado_a = futuro_a.result(timeout=20)
            resultado_b = futuro_b.result(timeout=20)

        print("Resultado A:", resultado_a)
        print("Resultado B:", resultado_b)

        resultados = [resultado_a, resultado_b]

        confirmadas = [
            r for r in resultados
            if r[0] == "COMMIT"
        ]

        rechazadas = [
            r for r in resultados
            if r[0] == "ROLLBACK"
        ]

        with conectar() as conn:
            necesidades = conn.execute(
                """
                SELECT
                    id_necesidad,
                    cantidad_requerida
                FROM public.necesidades
                WHERE id_necesidad = ANY(%s)
                ORDER BY id_necesidad
                """,
                ([necesidad_a, necesidad_b],)
            ).fetchall()

        print("Estado final:", necesidades)

        comprobaciones = {
            "Una transaccion confirmada":
                len(confirmadas) == 1,
            "Una transaccion rechazada":
                len(rechazadas) == 1,
            "Deadlock detectado":
                len(rechazadas) == 1
                and rechazadas[0][1] == "40P01",
            "Ambas necesidades conservadas":
                len(necesidades) == 2,
            "Atomicidad conservada":
                len(necesidades) == 2
                and all(
                    n["cantidad_requerida"] == 510
                    for n in necesidades
                )
        }

        for nombre, correcto in comprobaciones.items():
            print("PASS" if correcto else "FAIL", nombre)

        return all(comprobaciones.values())

    finally:
        limpiar(ids)


if __name__ == "__main__":
    if not probar():
        raise SystemExit("CON-012 FAIL")

    print("CON-012 PASS")
