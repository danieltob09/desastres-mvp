from scripts.test_concurrencia_asignaciones import (
    conectar,
    preparar,
    asignar,
    limpiar,
)

from scripts.test_concurrencia_integridad import (
    ejecutar_concurrencia,
    consultar_saldo,
)



def probar_recurso_inverso(codigo):
    from scripts.test_integridad_semantica import (
        CAMBIOS,
        eliminar_ayuda,
        registrar_ayuda,
        consultar_recurso,
    )

    print(f"\n{codigo}: UPDATE recurso vs INSERT ayuda")

    campo = (
        "categoria" if codigo == "CON-010"
        else "unidad"
    )

    ids = preparar()
    nuevas = []

    try:
        eliminar_ayuda(ids)

        inicial = consultar_recurso(ids)

        if inicial["ayudas"] != 0:
            raise RuntimeError("Existen ayudas previas")

        def operacion_a(conn):
            resultado = conn.execute(
                CAMBIOS[campo],
                (ids["recurso"],)
            )

            if resultado.rowcount != 1:
                raise RuntimeError("Recurso no encontrado")

        def operacion_b(conn):
            nueva = registrar_ayuda(
                conn,
                ids,
                ids["recurso"]
            )

            nuevas.append(nueva)

        bloqueo, resultado_a, resultado_b = (
            ejecutar_concurrencia(
                operacion_a,
                operacion_b
            )
        )

        final = consultar_recurso(ids)

        saldo = (
            consultar_saldo(nuevas[0])
            if nuevas else None
        )

        print("Estado inicial:", inicial)
        print("Estado final:", final)
        print("Saldo:", saldo)

        comprobaciones = {
            "Sin ayudas iniciales":
                inicial["ayudas"] == 0,
            "Bloqueo confirmado":
                bloqueo,
            "A confirmada":
                resultado_a[0] == "COMMIT",
            "B confirmada":
                resultado_b[0] == "COMMIT",
            "Categoria correcta":
                final["id_categoria"] ==
                    (7 if campo == "categoria" else 2),
            "Unidad correcta":
                final["unidad_medida"] ==
                    ("kg" if campo == "unidad" else "litros"),
            "Ayuda registrada":
                final["ayudas"] == 1,
            "Saldo correcto":
                saldo is not None
                and saldo["total"] == 200
                and saldo["asignado"] == 0
                and saldo["disponible"] == 200
                and saldo["asignaciones"] == 0
        }

        for nombre, correcto in comprobaciones.items():
            print("PASS" if correcto else "FAIL", nombre)

        return all(comprobaciones.values())

    finally:
        if nuevas:
            with conectar() as conn:
                conn.execute(
                    """
                    DELETE FROM public.ayudas
                    WHERE id_ayuda = ANY(%s)
                    """,
                    (nuevas,)
                )

        limpiar(ids)


def probar(codigo):
    if codigo in ("CON-010", "CON-011"):
        return probar_recurso_inverso(codigo)

    print(f"\n{codigo}: concurrencia inversa")

    ids = preparar()

    try:
        ayuda = ids["ayuda"]
        necesidad = ids["necesidades"][1]
        recurso = ids["recurso"]

        operaciones = {
            "CON-007": (
                """
                UPDATE public.ayudas
                SET cantidad = 160
                WHERE id_ayuda = %s
                """,
                (ayuda,),
                "Cantidad asignada supera la disponibilidad de la ayuda"
            ),
            "CON-008": (
                """
                UPDATE public.necesidades
                SET cantidad_requerida = 20
                WHERE id_necesidad = %s
                """,
                (necesidad,),
                "Cantidad asignada supera la necesidad requerida"
            ),

        }

        def operacion_a(conn):
            if codigo == "CON-009":
                asignar(conn, ayuda, necesidad)
            else:
                sql, parametros, _ = operaciones[codigo]

                resultado = conn.execute(sql, parametros)

                if resultado.rowcount != 1:
                    raise RuntimeError("Registro no encontrado")

        def operacion_b(conn):
            if codigo == "CON-009":
                resultado = conn.execute(
                    """
                    UPDATE public.ayudas_necesidades
                    SET cantidad_asignada = 180
                    WHERE id_ayuda = %s
                    AND id_necesidad = %s
                    """,
                    (ayuda, ids["necesidades"][0])
                )

                if resultado.rowcount != 1:
                    raise RuntimeError("Asignacion no encontrada")
            else:
                asignar(conn, ayuda, necesidad)

        if codigo == "CON-009":
            mensaje = (
                "Cantidad asignada supera "
                "la disponibilidad de la ayuda"
            )
        else:
            mensaje = operaciones[codigo][2]

        bloqueo, resultado_a, resultado_b = (
            ejecutar_concurrencia(
                operacion_a,
                operacion_b
            )
        )

        saldo = consultar_saldo(ayuda)

        with conectar() as conn:
            estado = conn.execute(
                """
                SELECT
                    n.cantidad_requerida,
                    r.id_categoria,
                    r.unidad_medida
                FROM public.necesidades AS n
                CROSS JOIN public.recursos AS r
                WHERE n.id_necesidad = %s
                AND r.id_recurso = %s
                """,
                (necesidad, recurso)
            ).fetchone()

            asignaciones = conn.execute(
                """
                SELECT id_necesidad, cantidad_asignada
                FROM public.ayudas_necesidades
                WHERE id_ayuda = %s
                """,
                (ayuda,)
            ).fetchall()

        esperados = {
            "CON-007": (160, 150, 10, 1, 500, 2, "litros"),
            "CON-008": (200, 150, 50, 1, 20, 2, "litros"),
            "CON-009": (200, 190, 10, 2, 500, 2, "litros"),
        }

        real = (
            saldo["total"],
            saldo["asignado"],
            saldo["disponible"],
            saldo["asignaciones"],
            estado["cantidad_requerida"],
            estado["id_categoria"],
            estado["unidad_medida"]
        )

        asignaciones_esperadas = {}

        if codigo in ("CON-007", "CON-008", "CON-009"):
            asignaciones_esperadas[ids["necesidades"][0]] = 150

        if codigo == "CON-009":
            asignaciones_esperadas[necesidad] = 40

        asignaciones_reales = {
            fila["id_necesidad"]: fila["cantidad_asignada"]
            for fila in asignaciones
        }

        print("Saldo final:", saldo)
        print("Estado final:", estado)
        print("Asignaciones:", asignaciones)

        comprobaciones = {
            "Bloqueo confirmado": bloqueo,
            "A confirmada": resultado_a[0] == "COMMIT",
            "B rechazada": resultado_b[0] == "ROLLBACK",
            "SQLSTATE correcto": resultado_b[1] == "P0001",
            "Motivo correcto": resultado_b[2] == mensaje,
            "Estado final correcto": real == esperados[codigo],
            "Asignaciones correctas":
                asignaciones_reales == asignaciones_esperadas
        }

        for nombre, correcto in comprobaciones.items():
            print("PASS" if correcto else "FAIL", nombre)

        return all(comprobaciones.values())

    finally:
        limpiar(ids)


def main():
    pruebas = [
        "CON-007",
        "CON-008",
        "CON-009",
        "CON-010",
        "CON-011"
    ]

    superadas = 0

    for codigo in pruebas:
        if not probar(codigo):
            raise SystemExit(f"{codigo} FAIL")

        print(f"{codigo} PASS")
        superadas += 1

    print(f"\nPRUEBAS INVERSAS: {superadas}/{len(pruebas)}")


if __name__ == "__main__":
    main()
