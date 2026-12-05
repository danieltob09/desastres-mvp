from decimal import Decimal

import psycopg

from scripts.test_concurrencia_asignaciones import (
    conectar,
    preparar,
    limpiar,
)


def main():

    ids = preparar()
    aprobadas = []

    try:

        with conectar() as conn:

            ayuda = ids["ayuda"]

            def comprobar(nombre, condicion):

                if not condicion:
                    raise AssertionError(f"{nombre}: FAIL")

                aprobadas.append(nombre)
                print(f"{nombre}: PASS")

            def consultar():

                return conn.execute(
                    """
                    SELECT estado, fecha_entrega_efectiva
                    FROM public.ayudas
                    WHERE id_ayuda = %s
                    """,
                    (ayuda,)
                ).fetchone()

            def asignaciones():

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

            def rechazar(nombre, consulta, parametros, mensaje, codigo):

                anterior = consultar()
                asignadas = asignaciones()

                try:

                    with conn.transaction():
                        conn.execute(consulta, parametros)

                except psycopg.Error as exc:

                    comprobar(
                        nombre,
                        exc.sqlstate == codigo
                        and mensaje in str(exc)
                        and consultar() == anterior
                        and asignaciones() == asignadas
                    )

                else:

                    raise AssertionError(
                        f"{nombre}: operacion invalida aceptada"
                    )

            def insertar(estado, fecha):

                return conn.execute(
                    """
                    INSERT INTO public.ayudas (
                        id_afectacion,
                        id_organizacion,
                        id_recurso,
                        cantidad,
                        fecha_entrega_prevista,
                        estado,
                        fecha_entrega_efectiva
                    )
                    VALUES (
                        %s, %s, %s, 200,
                        CURRENT_DATE, %s, %s
                    )
                    RETURNING id_ayuda
                    """,
                    (
                        ids["afectacion"],
                        ids["organizacion"],
                        ids["recurso"],
                        estado,
                        fecha
                    )
                ).fetchone()["id_ayuda"]

            def cambiar(estado):

                conn.execute(
                    """
                    UPDATE public.ayudas
                    SET estado = %s
                    WHERE id_ayuda = %s
                    """,
                    (estado, ayuda)
                )

            fechas = conn.execute(
                """
                SELECT
                    CURRENT_DATE AS hoy,
                    CURRENT_DATE - 2 AS anterior,
                    CURRENT_DATE + 1 AS futura
                """
            ).fetchone()

            hoy = fechas["hoy"]
            anterior = fechas["anterior"]
            futura = fechas["futura"]

            originales = asignaciones()

            comprobar(
                "TRA001 - Estado inicial",
                consultar() == {
                    "estado": "registrada",
                    "fecha_entrega_efectiva": None
                }
                and len(originales) == 1
                and originales[0]["cantidad_asignada"]
                    == Decimal("150")
            )

            sql_insert = """
                INSERT INTO public.ayudas (
                    id_afectacion,
                    id_organizacion,
                    id_recurso,
                    cantidad,
                    fecha_entrega_prevista,
                    estado,
                    fecha_entrega_efectiva
                )
                VALUES (
                    %s, %s, %s, 200,
                    CURRENT_DATE, %s, %s
                )
            """

            base = (
                ids["afectacion"],
                ids["organizacion"],
                ids["recurso"]
            )

            rechazar(
                "TRA002 - Insertar entregada",
                sql_insert,
                (*base, "entregada", hoy),
                "Una ayuda debe iniciar en estado registrada",
                "ZH003"
            )

            rechazar(
                "TRA003 - Insertar verificada",
                sql_insert,
                (*base, "verificada", hoy),
                "Una ayuda debe iniciar en estado registrada",
                "ZH003"
            )

            rechazar(
                "TRA004 - Registrada con fecha efectiva",
                sql_insert,
                (*base, "registrada", hoy),
                "Una ayuda registrada no admite fecha efectiva",
                "ZH002"
            )

            sql_estado = """
                UPDATE public.ayudas
                SET estado = %s
                WHERE id_ayuda = %s
            """

            sql_entrega = """
                UPDATE public.ayudas
                SET estado = 'entregada',
                    fecha_entrega_efectiva = %s
                WHERE id_ayuda = %s
            """


            # Probar aislamiento en una conexion independiente.

            from backend.database import get_connection

            with get_connection() as aislada:

                aislada.execute(
                    "SET TRANSACTION ISOLATION LEVEL REPEATABLE READ"
                )

                base_datos = aislada.execute(
                    "SELECT current_database() AS nombre"
                ).fetchone()["nombre"]

                if base_datos != "desastres_seguridad_test_20261123203623":
                    raise RuntimeError("Base de datos no autorizada")

                aislada.execute(
                    "SET LOCAL lock_timeout = '10s'"
                )

                aislada.execute(
                    "SET LOCAL statement_timeout = '15s'"
                )

                try:

                    aislada.execute(
                        sql_estado,
                        ("entregada", ayuda),
                    )

                except psycopg.Error as exc:

                    codigo = exc.sqlstate
                    mensaje = exc.diag.message_primary

                    aislada.rollback()

                    comprobar(
                        "TRA022 - Aislamiento incorrecto",
                        codigo == "ZH004"
                        and mensaje == (
                            "La gestion de estados requiere READ COMMITTED"
                        )
                        and consultar() == {
                            "estado": "registrada",
                            "fecha_entrega_efectiva": None
                        }
                        and asignaciones() == originales
                    )

                else:

                    aislada.rollback()

                    raise AssertionError(
                        "TRA022: aislamiento incorrecto aceptado"
                    )

            rechazar(
                "TRA005 - Salto a verificada",
                sql_estado,
                ("verificada", ayuda),
                "Transicion de ayuda no permitida",
                "ZH001"
            )

            rechazar(
                "TRA006 - Entrega sin fecha",
                sql_estado,
                ("entregada", ayuda),
                "La entrega requiere una fecha efectiva",
                "ZH002"
            )

            rechazar(
                "TRA007 - Fecha futura",
                sql_entrega,
                (futura, ayuda),
                "La fecha efectiva debe ser finita y no futura",
                "ZH002"
            )

            rechazar(
                "TRA008 - Fecha infinita",
                """
                UPDATE public.ayudas
                SET estado = 'entregada',
                    fecha_entrega_efectiva = 'infinity'::date
                WHERE id_ayuda = %s
                """,
                (ayuda,),
                "La fecha efectiva debe ser finita y no futura",
                "ZH002"
            )


            rechazar(
                "TRA021 - Fecha infinita negativa",
                """
                UPDATE public.ayudas
                SET estado = 'entregada',
                    fecha_entrega_efectiva = '-infinity'::date
                WHERE id_ayuda = %s
                """,
                (ayuda,),
                "La fecha efectiva debe ser finita y no futura",
                "ZH002"
            )

            conn.execute(sql_entrega, (anterior, ayuda))

            comprobar(
                "TRA009 - Entrega retroactiva y parcial",
                consultar() == {
                    "estado": "entregada",
                    "fecha_entrega_efectiva": anterior
                }
                and asignaciones() == originales
            )

            segunda = insertar("registrada", None)

            conn.execute(sql_entrega, (hoy, segunda))

            sin_asignaciones = conn.execute(
                """
                SELECT
                    a.estado,
                    a.fecha_entrega_efectiva,
                    (
                        SELECT COUNT(*)
                        FROM public.ayudas_necesidades AS an
                        WHERE an.id_ayuda = a.id_ayuda
                    ) AS asignaciones
                FROM public.ayudas AS a
                WHERE a.id_ayuda = %s
                """,
                (segunda,)
            ).fetchone()

            comprobar(
                "TRA010 - Entrega sin asignaciones",
                sin_asignaciones == {
                    "estado": "entregada",
                    "fecha_entrega_efectiva": hoy,
                    "asignaciones": 0
                }
            )

            rechazar(
                "TRA011 - Modificar fecha directamente",
                """
                UPDATE public.ayudas
                SET fecha_entrega_efectiva = %s
                WHERE id_ayuda = %s
                """,
                (hoy, ayuda),
                "La fecha efectiva requiere una transicion",
                "ZH002"
            )

            cambiar("verificada")

            comprobar(
                "TRA012 - Verificacion",
                consultar() == {
                    "estado": "verificada",
                    "fecha_entrega_efectiva": anterior
                }
            )

            cambiar("entregada")

            rechazar(
                "TRA013 - Verificar alterando fecha",
                """
                UPDATE public.ayudas
                SET estado = 'verificada',
                    fecha_entrega_efectiva = %s
                WHERE id_ayuda = %s
                """,
                (hoy, ayuda),
                "La transicion debe conservar la fecha efectiva",
                "ZH002"
            )

            cambiar("verificada")

            rechazar(
                "TRA014 - Salto a registrada",
                sql_estado,
                ("registrada", ayuda),
                "Transicion de ayuda no permitida",
                "ZH001"
            )

            cambiar("entregada")

            comprobar(
                "TRA015 - Revertir a entregada",
                consultar() == {
                    "estado": "entregada",
                    "fecha_entrega_efectiva": anterior
                }
            )

            cambiar("registrada")

            comprobar(
                "TRA016 - Revertir a registrada",
                consultar()["estado"] == "registrada"
            )

            comprobar(
                "TRA017 - Limpieza automatica de fecha",
                consultar()["fecha_entrega_efectiva"] is None
            )

            comprobar(
                "TRA018 - Conservacion de asignaciones",
                asignaciones() == originales
            )

            conn.execute(sql_entrega, (hoy, ayuda))

            comprobar(
                "TRA019 - Correccion mediante reversion",
                consultar() == {
                    "estado": "entregada",
                    "fecha_entrega_efectiva": hoy
                }
            )

            cambiar("entregada")

            comprobar(
                "TRA020 - Actualizacion sin cambio",
                consultar() == {
                    "estado": "entregada",
                    "fecha_entrega_efectiva": hoy
                }
                and asignaciones() == originales
            )

            # Revertir todos los cambios de las pruebas,
            # incluida la segunda ayuda temporal.

            conn.rollback()

            print("\nROLLBACK DE PRUEBAS: PASS")

    finally:

        limpiar(ids)

    with conectar() as conn:

        for tabla in (
            "comunidades",
            "afectaciones",
            "organizaciones",
            "recursos",
            "necesidades",
            "ayudas",
            "ayudas_necesidades"
        ):

            from psycopg import sql

            consulta = sql.SQL(
                "SELECT COUNT(*) AS total FROM public.{}"
            ).format(sql.Identifier(tabla))

            total = conn.execute(consulta).fetchone()["total"]

            if total != 0:
                raise AssertionError(
                    f"Registros residuales en {tabla}: {total}"
                )

        print("LIMPIEZA GLOBAL: 7/7 PASS")

    print(f"\nRESULTADO: {len(aprobadas)}/22 PASS")

    if len(aprobadas) != 22:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
