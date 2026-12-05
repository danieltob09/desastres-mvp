import time

from decimal import Decimal
from threading import Event, local
from concurrent.futures import ThreadPoolExecutor
from unittest.mock import patch

from backend.humanitaria.schemas import AyudaEstadoUpdate

from backend.humanitaria.service import (
    actualizar_estado_ayuda,
    ConflictoHumanitario,
)

from scripts.test_concurrencia_asignaciones import (
    conectar,
    preparar,
    limpiar,
)

from scripts.test_servicio_estados import (
    conexion_servicio,
    consultar,
    verificar_laboratorio,
)


class FalloInducido(RuntimeError):
    pass


class ConexionInstrumentada:

    def __init__(self, conn, despues_update):

        self.conn = conn
        self.despues_update = despues_update

    def __enter__(self):

        self.conn.__enter__()
        return self

    def __exit__(self, tipo, valor, traceback):

        return self.conn.__exit__(
            tipo, valor, traceback
        )

    def transaction(self, *args, **kwargs):

        return self.conn.transaction(*args, **kwargs)

    def execute(self, consulta, *args, **kwargs):

        cursor = self.conn.execute(
            consulta, *args, **kwargs
        )

        normalizada = " ".join(
            str(consulta).upper().split()
        )

        if normalizada.startswith(
            "UPDATE PUBLIC.AYUDAS SET"
        ):

            self.despues_update(self.conn, cursor)

        return cursor


def abrir_conexion():

    conn = conexion_servicio()

    try:

        conn.execute("SET lock_timeout = '10s'")
        conn.execute("SET statement_timeout = '15s'")

        conn.commit()

        return conn

    except Exception:

        conn.close()
        raise


def ejecutar(ayuda, datos):

    return actualizar_estado_ayuda(
        ayuda,
        AyudaEstadoUpdate(**datos),
    )


def verificar_integridad(
    ayuda,
    original,
    asignaciones_originales,
    estado,
    fecha,
):

    registro, asignaciones = consultar(ayuda)

    assert registro["estado"] == estado

    assert registro["fecha_entrega_efectiva"] == fecha

    assert registro["cantidad"] == Decimal("200")

    assert asignaciones == asignaciones_originales

    for campo, valor in original.items():

        if campo not in (
            "estado",
            "fecha_entrega_efectiva",
        ):

            assert registro[campo] == valor

    print("ESTADO Y FECHA: PASS")
    print("CANTIDAD TOTAL: PASS")
    print("ASIGNACIONES CONSERVADAS: PASS")
    print("OTROS CAMPOS CONSERVADOS: PASS")


def probar_concurrencia(codigo):

    print(f"\n=== {codigo} ===")

    ids = preparar()

    try:

        ayuda = ids["ayuda"]

        with conectar() as conn:

            fechas = conn.execute("""
                SELECT
                    CURRENT_DATE AS hoy,
                    CURRENT_DATE - 2 AS anterior
            """).fetchone()

        hoy = fechas["hoy"]
        anterior = fechas["anterior"]

        entrega = {
            "estado": "entregada",
            "fecha_entrega_efectiva": anterior,
        }

        if codigo == "CSRV-001":

            datos_a = entrega
            datos_b = {"estado": "verificada"}

            estado_a = "entregada"
            fecha_a = anterior

            estado_final = "verificada"
            fecha_final = anterior

            error_b = None

        elif codigo == "CSRV-002":

            datos_a = entrega

            datos_b = {
                "estado": "entregada",
                "fecha_entrega_efectiva": hoy,
            }

            estado_a = "entregada"
            fecha_a = anterior

            estado_final = "entregada"
            fecha_final = anterior

            error_b = (
                "La fecha efectiva requiere "
                "una transicion de estado."
            )

        elif codigo == "CSRV-003":

            with patch(
                "backend.humanitaria.service.get_connection",
                side_effect=abrir_conexion,
            ):

                ejecutar(ayuda, entrega)

            datos_a = {"estado": "registrada"}
            datos_b = {"estado": "verificada"}

            estado_a = "registrada"
            fecha_a = None

            estado_final = "registrada"
            fecha_final = None

            error_b = (
                "Transicion de ayuda no permitida: "
                "registrada -> verificada"
            )

        else:

            raise ValueError(codigo)

        original, asignaciones = consultar(ayuda)

        assert len(asignaciones) == 1

        assert (
            asignaciones[0]["cantidad_asignada"]
            == Decimal("150")
        )

        escrita_a = Event()
        conectada_b = Event()
        liberar_a = Event()

        contexto = local()
        pids = {}

        def despues_update(conn, cursor):

            assert cursor.rowcount == 1

            if contexto.rol == "A":

                escrita_a.set()

                if not liberar_a.wait(timeout=8):

                    raise RuntimeError(
                        "Tiempo de espera agotado en A"
                    )

        def fabrica():

            conn = abrir_conexion()

            rol = contexto.rol

            pids[rol] = conn.info.backend_pid

            if rol == "B":

                conectada_b.set()

            return ConexionInstrumentada(
                conn,
                despues_update,
            )

        def trabajador_a():

            contexto.rol = "A"

            resultado = ejecutar(ayuda, datos_a)

            return resultado

        def trabajador_b():

            contexto.rol = "B"

            if not escrita_a.wait(timeout=5):

                raise RuntimeError(
                    "A no completo su UPDATE"
                )

            try:

                resultado = ejecutar(ayuda, datos_b)

                return ("COMMIT", resultado)

            except ConflictoHumanitario as exc:

                return ("CONFLICTO", str(exc))

        bloqueo = False

        with patch(
            "backend.humanitaria.service.get_connection",
            side_effect=fabrica,
        ):

            with ThreadPoolExecutor(
                max_workers=2
            ) as executor:

                futuro_a = executor.submit(
                    trabajador_a
                )

                futuro_b = executor.submit(
                    trabajador_b
                )

                try:

                    if not conectada_b.wait(timeout=6):

                        raise RuntimeError(
                            "B no obtuvo su conexion"
                        )

                    with conectar() as observador:

                        limite = time.monotonic() + 3

                        while time.monotonic() < limite:

                            bloqueadores = (
                                observador.execute("""
                                    SELECT pg_blocking_pids(%s)
                                        AS bloqueadores
                                """, (
                                    pids["B"],
                                )).fetchone()["bloqueadores"]
                            )

                            if pids["A"] in bloqueadores:

                                bloqueo = True
                                break

                            time.sleep(0.05)

                finally:

                    liberar_a.set()

                resultado_a = futuro_a.result(
                    timeout=20
                )

                resultado_b = futuro_b.result(
                    timeout=20
                )

        assert bloqueo, "Bloqueo real no confirmado"

        print("BLOQUEO REAL: PASS")

        assert resultado_a["id_ayuda"] == ayuda
        assert resultado_a["estado"] == estado_a

        assert (
            resultado_a["fecha_entrega_efectiva"]
            == fecha_a
        )

        print("TRANSACCION A CONFIRMADA: PASS")

        if error_b is None:

            assert resultado_b[0] == "COMMIT"

            registro_b = resultado_b[1]

            assert registro_b["id_ayuda"] == ayuda
            assert registro_b["estado"] == estado_final

            assert (
                registro_b["fecha_entrega_efectiva"]
                == fecha_final
            )

        else:

            assert resultado_b == (
                "CONFLICTO", error_b
            )

        print("RESULTADO TRANSACCION B: PASS")

        verificar_integridad(
            ayuda,
            original,
            asignaciones,
            estado_final,
            fecha_final,
        )

        print(f"{codigo}: PASS")

    finally:

        limpiar(ids)


def probar_rollback():

    print("\n=== CSRV-004 ===")

    ids = preparar()

    try:

        ayuda = ids["ayuda"]

        original, asignaciones = consultar(ayuda)

        assert original["estado"] == "registrada"

        assert (
            original["fecha_entrega_efectiva"]
            is None
        )

        with conectar() as conn:

            hoy = conn.execute("""
                SELECT CURRENT_DATE AS hoy
            """).fetchone()["hoy"]

        escritura_confirmada = Event()

        def despues_update(conn, cursor):

            assert cursor.rowcount == 1

            registro = conn.execute("""
                SELECT estado, fecha_entrega_efectiva
                FROM public.ayudas
                WHERE id_ayuda = %s
            """, (ayuda,)).fetchone()

            assert registro["estado"] == "entregada"

            assert (
                registro["fecha_entrega_efectiva"]
                == hoy
            )

            escritura_confirmada.set()

            raise FalloInducido(
                "Excepcion posterior al UPDATE"
            )

        def fabrica():

            return ConexionInstrumentada(
                abrir_conexion(),
                despues_update,
            )

        with patch(
            "backend.humanitaria.service.get_connection",
            side_effect=fabrica,
        ):

            try:

                ejecutar(
                    ayuda,
                    {
                        "estado": "entregada",
                        "fecha_entrega_efectiva": hoy,
                    },
                )

            except FalloInducido as exc:

                assert str(exc) == (
                    "Excepcion posterior al UPDATE"
                )

            else:

                raise AssertionError(
                    "No se produjo el fallo inducido"
                )

        assert escritura_confirmada.is_set()

        print("ESCRITURA REAL ANTES DEL FALLO: PASS")

        assert consultar(ayuda) == (
            original,
            asignaciones,
        )

        print("ROLLBACK COMPLETO: PASS")

        verificar_integridad(
            ayuda,
            original,
            asignaciones,
            "registrada",
            None,
        )

        with patch(
            "backend.humanitaria.service.get_connection",
            side_effect=abrir_conexion,
        ):

            resultado = ejecutar(
                ayuda,
                {
                    "estado": "entregada",
                    "fecha_entrega_efectiva": hoy,
                },
            )

        assert resultado["estado"] == "entregada"

        verificar_integridad(
            ayuda,
            original,
            asignaciones,
            "entregada",
            hoy,
        )

        print("RECUPERACION POSTERIOR AL ROLLBACK: PASS")

        print("CSRV-004: PASS")

    finally:

        limpiar(ids)


def main():

    verificar_laboratorio()

    aprobadas = 0

    try:

        for codigo in (
            "CSRV-001",
            "CSRV-002",
            "CSRV-003",
        ):

            probar_concurrencia(codigo)

            aprobadas += 1

        probar_rollback()

        aprobadas += 1

    finally:

        verificar_laboratorio()

    assert aprobadas == 4

    print(f"\nRESULTADO: {aprobadas}/4 PASS")


if __name__ == "__main__":
    main()
