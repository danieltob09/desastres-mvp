from decimal import Decimal

from psycopg import sql

from scripts.test_concurrencia_asignaciones import (
    conectar,
    preparar,
    limpiar,
)

from scripts.test_concurrencia_integridad import (
    ejecutar_concurrencia,
)


SQL_ENTREGAR = """
    UPDATE public.ayudas
    SET estado = 'entregada',
        fecha_entrega_efectiva = %s
    WHERE id_ayuda = %s
"""

SQL_ESTADO = """
    UPDATE public.ayudas
    SET estado = %s
    WHERE id_ayuda = %s
"""

SQL_FECHA = """
    UPDATE public.ayudas
    SET fecha_entrega_efectiva = %s
    WHERE id_ayuda = %s
"""


def ejecutar(conn, consulta, parametros):

    resultado = conn.execute(
        consulta,
        parametros
    )

    if resultado.rowcount != 1:
        raise RuntimeError("Ayuda no encontrada")


def consultar_asignaciones(conn, ayuda):

    return conn.execute(
        """
        SELECT
            id_ayuda_necesidad,
            id_necesidad,
            cantidad_asignada
        FROM public.ayudas_necesidades
        WHERE id_ayuda = %s
        ORDER BY id_ayuda_necesidad
        """,
        (ayuda,)
    ).fetchall()


def probar(codigo):

    print(f"\n=== {codigo} ===")

    ids = preparar()

    try:

        ayuda = ids["ayuda"]

        with conectar() as conn:

            fechas = conn.execute(
                """
                SELECT
                    CURRENT_DATE AS hoy,
                    CURRENT_DATE - 2 AS anterior
                """
            ).fetchone()

            originales = consultar_asignaciones(
                conn,
                ayuda
            )

            if (
                len(originales) != 1
                or originales[0]["cantidad_asignada"]
                    != Decimal("150")
            ):
                raise RuntimeError(
                    "Asignacion inicial incorrecta"
                )

            if codigo == "CON-EST-003":

                ejecutar(
                    conn,
                    SQL_ENTREGAR,
                    (fechas["anterior"], ayuda)
                )

        hoy = fechas["hoy"]
        anterior = fechas["anterior"]

        if codigo == "CON-EST-001":

            def operacion_a(conn):
                ejecutar(
                    conn,
                    SQL_ENTREGAR,
                    (anterior, ayuda)
                )

            def operacion_b(conn):
                ejecutar(
                    conn,
                    SQL_ESTADO,
                    ("verificada", ayuda)
                )

            esperado_b = (
                "COMMIT", None, None
            )

            estado_final = "verificada"
            fecha_final = anterior

        elif codigo == "CON-EST-002":

            def operacion_a(conn):
                ejecutar(
                    conn,
                    SQL_ENTREGAR,
                    (anterior, ayuda)
                )

            def operacion_b(conn):
                ejecutar(
                    conn,
                    SQL_FECHA,
                    (hoy, ayuda)
                )

            esperado_b = (
                "ROLLBACK",
                "ZH002",
                "La fecha efectiva requiere una transicion de estado"
            )

            estado_final = "entregada"
            fecha_final = anterior

        elif codigo == "CON-EST-003":

            def operacion_a(conn):
                ejecutar(
                    conn,
                    SQL_ESTADO,
                    ("registrada", ayuda)
                )

            def operacion_b(conn):
                ejecutar(
                    conn,
                    SQL_ESTADO,
                    ("verificada", ayuda)
                )

            esperado_b = (
                "ROLLBACK",
                "ZH001",
                "Transicion de ayuda no permitida: registrada -> verificada"
            )

            estado_final = "registrada"
            fecha_final = None

        else:

            raise ValueError(
                f"Escenario desconocido: {codigo}"
            )

        bloqueo, resultado_a, resultado_b = (
            ejecutar_concurrencia(
                operacion_a,
                operacion_b
            )
        )

        with conectar() as conn:

            final = conn.execute(
                """
                SELECT
                    estado,
                    fecha_entrega_efectiva,
                    cantidad
                FROM public.ayudas
                WHERE id_ayuda = %s
                """,
                (ayuda,)
            ).fetchone()

            asignaciones = consultar_asignaciones(
                conn,
                ayuda
            )

        print("Estado final:", final)
        print("Asignaciones:", asignaciones)

        comprobaciones = {
            "Bloqueo real confirmado":
                bloqueo,

            "Transaccion A confirmada":
                resultado_a == ("COMMIT", None, None),

            "Resultado B correcto":
                resultado_b == esperado_b,

            "Estado final correcto":
                final["estado"] == estado_final,

            "Fecha efectiva correcta":
                final["fecha_entrega_efectiva"]
                    == fecha_final,

            "Cantidad total conservada":
                final["cantidad"] == Decimal("200"),

            "Asignaciones conservadas":
                asignaciones == originales
        }

        for nombre, correcto in comprobaciones.items():

            print(
                "PASS" if correcto else "FAIL",
                nombre
            )

        return all(comprobaciones.values())

    finally:

        limpiar(ids)


def main():

    escenarios = (
        "CON-EST-001",
        "CON-EST-002",
        "CON-EST-003"
    )

    aprobadas = 0

    for codigo in escenarios:

        correcto = probar(codigo)

        aprobadas += int(correcto)

        print(
            f"{codigo}: "
            f"{'PASS' if correcto else 'FAIL'}"
        )

    with conectar() as conn:

        tablas = (
            "comunidades",
            "afectaciones",
            "organizaciones",
            "recursos",
            "necesidades",
            "ayudas",
            "ayudas_necesidades"
        )

        for tabla in tablas:

            consulta = sql.SQL(
                "SELECT COUNT(*) AS total FROM public.{}"
            ).format(sql.Identifier(tabla))

            total = conn.execute(
                consulta
            ).fetchone()["total"]

            if total != 0:
                raise AssertionError(
                    f"Registros residuales en {tabla}: {total}"
                )

        print("\nLIMPIEZA GLOBAL: 7/7 PASS")

    print(
        f"\nRESULTADO: "
        f"{aprobadas}/{len(escenarios)} PASS"
    )

    if aprobadas != len(escenarios):
        raise SystemExit(1)


if __name__ == "__main__":
    main()
