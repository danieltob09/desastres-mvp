from decimal import Decimal
from unittest.mock import patch

from psycopg import sql

from backend.humanitaria.schemas import AyudaEstadoUpdate

from backend.humanitaria.service import (
    actualizar_estado_ayuda,
    ConflictoHumanitario,
    RecursoNoEncontrado,
)

from scripts.test_concurrencia_asignaciones import (
    conectar,
    preparar,
    limpiar,
    LAB_DATABASE,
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


def verificar_laboratorio():

    with conectar() as conn:

        for tabla in TABLAS:

            consulta = sql.SQL(
                "SELECT COUNT(*) AS total FROM public.{}"
            ).format(sql.Identifier(tabla))

            total = conn.execute(
                consulta
            ).fetchone()["total"]

            if total != 0:
                raise RuntimeError(
                    f"Laboratorio no vacio: {tabla}={total}"
                )

    print("LABORATORIO VACIO: 7/7 PASS")


def conexion_servicio():

    from backend.database import get_connection

    conn = get_connection()

    try:

        base = conn.execute(
            "SELECT current_database() AS db"
        ).fetchone()["db"]

        conn.rollback()

        if base != LAB_DATABASE:
            raise RuntimeError(
                "Base de datos incorrecta"
            )

        return conn

    except Exception:

        conn.close()
        raise


def consultar(ayuda):

    with conectar() as conn:

        registro = conn.execute("""
            SELECT *
            FROM public.ayudas
            WHERE id_ayuda = %s
        """, (ayuda,)).fetchone()

        asignaciones = conn.execute("""
            SELECT *
            FROM public.ayudas_necesidades
            WHERE id_ayuda = %s
            ORDER BY id_ayuda_necesidad
        """, (ayuda,)).fetchall()

        return registro, asignaciones


def main():

    verificar_laboratorio()

    ids = preparar()

    aprobadas = 0

    try:

        ayuda = ids["ayuda"]

        with conectar() as conn:

            fechas = conn.execute("""
                SELECT
                    CURRENT_DATE AS hoy,
                    CURRENT_DATE - 2 AS anterior,
                    CURRENT_DATE + 1 AS futura
            """).fetchone()

            inexistente = conn.execute("""
                SELECT candidato AS id
                FROM generate_series(
                    2147483647,
                    2147483547,
                    -1
                ) AS candidato
                WHERE NOT EXISTS (
                    SELECT 1
                    FROM public.ayudas
                    WHERE id_ayuda = candidato
                )
                LIMIT 1
            """).fetchone()["id"]

        anterior = fechas["anterior"]
        hoy = fechas["hoy"]
        futura = fechas["futura"]

        original, asignaciones_originales = (
            consultar(ayuda)
        )

        assert original["estado"] == "registrada"
        assert original["cantidad"] == Decimal("200")
        assert len(asignaciones_originales) == 1

        assert (
            asignaciones_originales[0]["cantidad_asignada"]
            == Decimal("150")
        )

        def comprobar(
            codigo,
            datos,
            estado,
            fecha,
            error=None,
            identificador=None
        ):

            nonlocal aprobadas

            antes = consultar(ayuda)

            objetivo = (
                ayuda
                if identificador is None
                else identificador
            )

            try:

                resultado = actualizar_estado_ayuda(
                    objetivo,
                    AyudaEstadoUpdate(**datos)
                )

            except (
                ConflictoHumanitario,
                RecursoNoEncontrado
            ) as exc:

                if error is None or type(exc) is not error:
                    raise

                assert consultar(ayuda) == antes

            else:

                if error is not None:
                    raise AssertionError(
                        f"{codigo}: excepcion no generada"
                    )

                assert resultado["id_ayuda"] == ayuda
                assert resultado["estado"] == estado

                assert (
                    resultado["fecha_entrega_efectiva"]
                    == fecha
                )

            registro, asignaciones = consultar(ayuda)

            assert registro["estado"] == estado

            assert (
                registro["fecha_entrega_efectiva"]
                == fecha
            )

            for campo, valor in original.items():

                if campo not in (
                    "estado",
                    "fecha_entrega_efectiva"
                ):
                    assert registro[campo] == valor

            assert asignaciones == asignaciones_originales

            aprobadas += 1

            print(f"{codigo}: PASS")

        with patch(
            "backend.humanitaria.service.get_connection",
            side_effect=conexion_servicio
        ):

            comprobar(
                "SRV001 - Ayuda inexistente",
                {"estado": "registrada"},
                "registrada", None,
                RecursoNoEncontrado,
                inexistente
            )

            comprobar(
                "SRV002 - Estado inicial sin cambio",
                {"estado": "registrada"},
                "registrada", None
            )

            comprobar(
                "SRV003 - Salto prohibido",
                {"estado": "verificada"},
                "registrada", None,
                ConflictoHumanitario
            )

            comprobar(
                "SRV004 - Entrega sin fecha",
                {"estado": "entregada"},
                "registrada", None,
                ConflictoHumanitario
            )

            comprobar(
                "SRV005 - Entrega con fecha nula",
                {
                    "estado": "entregada",
                    "fecha_entrega_efectiva": None
                },
                "registrada", None,
                ConflictoHumanitario
            )

            comprobar(
                "SRV006 - Fecha futura",
                {
                    "estado": "entregada",
                    "fecha_entrega_efectiva": futura
                },
                "registrada", None,
                ConflictoHumanitario
            )

            comprobar(
                "SRV007 - Entrega retroactiva",
                {
                    "estado": "entregada",
                    "fecha_entrega_efectiva": anterior
                },
                "entregada", anterior
            )

            comprobar(
                "SRV008 - Entrega repetida sin fecha",
                {"estado": "entregada"},
                "entregada", anterior
            )

            comprobar(
                "SRV009 - Entrega repetida misma fecha",
                {
                    "estado": "entregada",
                    "fecha_entrega_efectiva": anterior
                },
                "entregada", anterior
            )

            comprobar(
                "SRV010 - Alteracion directa de fecha",
                {
                    "estado": "entregada",
                    "fecha_entrega_efectiva": hoy
                },
                "entregada", anterior,
                ConflictoHumanitario
            )

            comprobar(
                "SRV011 - Eliminar fecha directamente",
                {
                    "estado": "entregada",
                    "fecha_entrega_efectiva": None
                },
                "entregada", anterior,
                ConflictoHumanitario
            )

            comprobar(
                "SRV012 - Verificar alterando fecha",
                {
                    "estado": "verificada",
                    "fecha_entrega_efectiva": hoy
                },
                "entregada", anterior,
                ConflictoHumanitario
            )

            comprobar(
                "SRV013 - Verificar con fecha nula",
                {
                    "estado": "verificada",
                    "fecha_entrega_efectiva": None
                },
                "entregada", anterior,
                ConflictoHumanitario
            )

            comprobar(
                "SRV014 - Verificacion correcta",
                {"estado": "verificada"},
                "verificada", anterior
            )

            comprobar(
                "SRV015 - Verificacion repetida",
                {"estado": "verificada"},
                "verificada", anterior
            )

            comprobar(
                "SRV016 - Reversion directa prohibida",
                {"estado": "registrada"},
                "verificada", anterior,
                ConflictoHumanitario
            )

            comprobar(
                "SRV017 - Revertir a entregada",
                {"estado": "entregada"},
                "entregada", anterior
            )

            comprobar(
                "SRV018 - Reversion con fecha incompatible",
                {
                    "estado": "registrada",
                    "fecha_entrega_efectiva": anterior
                },
                "entregada", anterior,
                ConflictoHumanitario
            )

            comprobar(
                "SRV019 - Revertir a registrada",
                {"estado": "registrada"},
                "registrada", None
            )

            comprobar(
                "SRV020 - Entrega corregida",
                {
                    "estado": "entregada",
                    "fecha_entrega_efectiva": hoy
                },
                "entregada", hoy
            )

            comprobar(
                "SRV021 - Reversion con null explicito",
                {
                    "estado": "registrada",
                    "fecha_entrega_efectiva": None
                },
                "registrada", None
            )

    finally:

        limpiar(ids)
        verificar_laboratorio()

    print(f"\nRESULTADO: {aprobadas}/21 PASS")

    if aprobadas != 21:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
