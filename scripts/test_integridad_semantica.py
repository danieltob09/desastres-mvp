
import psycopg

from scripts.test_concurrencia_asignaciones import (
    conectar,
    preparar,
    limpiar,
)

from scripts.test_concurrencia_integridad import (
    ejecutar_concurrencia,
)


MENSAJE = (
    "No se permite cambiar la categoria o unidad "
    "de un recurso con ayudas registradas"
)

CAMBIOS = {
    "categoria": """
        UPDATE public.recursos
        SET id_categoria = 7
        WHERE id_recurso = %s
    """,
    "unidad": """
        UPDATE public.recursos
        SET unidad_medida = 'kg'
        WHERE id_recurso = %s
    """
}


def eliminar_asignaciones(ids):
    with conectar() as conn:
        conn.execute(
            """
            DELETE FROM public.ayudas_necesidades
            WHERE id_ayuda = %s
            """,
            (ids["ayuda"],)
        )


def eliminar_ayuda(ids):
    eliminar_asignaciones(ids)

    with conectar() as conn:
        conn.execute(
            """
            DELETE FROM public.ayudas
            WHERE id_ayuda = %s
            """,
            (ids["ayuda"],)
        )


def registrar_ayuda(conn, ids, recurso):
    return conn.execute(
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
            recurso
        )
    ).fetchone()["id_ayuda"]


def consultar_recurso(ids):
    with conectar() as conn:
        return conn.execute(
            """
            SELECT
                r.id_categoria,
                r.unidad_medida,
                (
                    SELECT COUNT(*)
                    FROM public.ayudas a
                    WHERE a.id_recurso = r.id_recurso
                ) AS ayudas
            FROM public.recursos r
            WHERE r.id_recurso = %s
            """,
            (ids["recurso"],)
        ).fetchone()


def probar_secuencial(codigo, campo, con_ayuda):
    print(f"\n{codigo}: cambio de {campo}")

    ids = preparar()

    try:
        if con_ayuda:
            eliminar_asignaciones(ids)
        else:
            eliminar_ayuda(ids)

        inicial = consultar_recurso(ids)

        if inicial["ayudas"] != int(con_ayuda):
            raise RuntimeError("Escenario inicial incorrecto")

        error = None

        try:
            with conectar() as conn:
                resultado = conn.execute(
                    CAMBIOS[campo],
                    (ids["recurso"],)
                )

                if resultado.rowcount != 1:
                    raise RuntimeError("Recurso no encontrado")

        except psycopg.Error as exc:
            error = (
                exc.sqlstate,
                exc.diag.message_primary
            )

        final = consultar_recurso(ids)

        print("Estado inicial:", inicial)
        print("Estado final:", final)
        print("Error:", error)

        if con_ayuda:
            return (
                error == ("P0001", MENSAJE)
                and final == inicial
            )

        esperado = {
            "id_categoria": 7 if campo == "categoria" else 2,
            "unidad_medida": "kg" if campo == "unidad" else "litros",
            "ayudas": 0
        }

        return error is None and final == esperado

    finally:
        limpiar(ids)


def probar_recurso_inexistente():
    print("\nSEM-005: recurso inexistente")

    ids = preparar()

    try:
        with conectar() as conn:
            inexistente = conn.execute(
                """
                SELECT NOT EXISTS (
                    SELECT 1
                    FROM public.recursos
                    WHERE id_recurso = -1
                ) AS correcto
                """
            ).fetchone()["correcto"]

        if not inexistente:
            raise RuntimeError("Identificador ocupado")

        try:
            with conectar() as conn:
                registrar_ayuda(conn, ids, -1)

                # Impedir que una insercion inesperada
                # llegue a confirmarse.
                raise RuntimeError("Insercion invalida permitida")

        except psycopg.Error as exc:
            print("SQLSTATE:", exc.sqlstate)
            print("Motivo:", exc.diag.message_primary)

            return (
                exc.sqlstate == "23503"
                and exc.diag.message_primary ==
                    "El recurso asociado no existe"
            )

    finally:
        limpiar(ids)


def probar_concurrente(codigo, campo):
    print(f"\n{codigo}: INSERT ayuda vs UPDATE {campo}")

    ids = preparar()
    nuevas = []

    try:
        eliminar_ayuda(ids)

        inicial = consultar_recurso(ids)

        if inicial["ayudas"] != 0:
            raise RuntimeError("Existen ayudas previas")

        def operacion_a(conn):
            nueva = registrar_ayuda(
                conn,
                ids,
                ids["recurso"]
            )

            nuevas.append(nueva)

        def operacion_b(conn):
            resultado = conn.execute(
                CAMBIOS[campo],
                (ids["recurso"],)
            )

            if resultado.rowcount != 1:
                raise RuntimeError("Recurso no encontrado")

        bloqueo, resultado_a, resultado_b = (
            ejecutar_concurrencia(
                operacion_a,
                operacion_b
            )
        )

        final = consultar_recurso(ids)

        print("Estado final:", final)

        comprobaciones = {
            "Sin ayudas iniciales":
                inicial["ayudas"] == 0,
            "Bloqueo confirmado": bloqueo,
            "A confirmada":
                resultado_a[0] == "COMMIT",
            "B rechazada":
                resultado_b[0] == "ROLLBACK",
            "SQLSTATE correcto":
                resultado_b[1] == "P0001",
            "Motivo correcto":
                resultado_b[2] == MENSAJE,
            "Categoria conservada":
                final["id_categoria"] == 2,
            "Unidad conservada":
                final["unidad_medida"] == "litros",
            "Ayuda registrada":
                final["ayudas"] == 1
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


def main():
    pruebas = (
        ("SEM-001", lambda: probar_secuencial(
            "SEM-001", "categoria", False
        )),
        ("SEM-002", lambda: probar_secuencial(
            "SEM-002", "unidad", False
        )),
        ("SEM-003", lambda: probar_secuencial(
            "SEM-003", "categoria", True
        )),
        ("SEM-004", lambda: probar_secuencial(
            "SEM-004", "unidad", True
        )),
        ("SEM-005", probar_recurso_inexistente),
        ("SEM-006", lambda: probar_concurrente(
            "SEM-006", "categoria"
        )),
        ("SEM-007", lambda: probar_concurrente(
            "SEM-007", "unidad"
        ))
    )

    superadas = 0

    for codigo, prueba in pruebas:
        if not prueba():
            raise SystemExit(f"{codigo} FAIL")

        print(f"{codigo} PASS")
        superadas += 1

    print(
        f"\nPRUEBAS SEMANTICAS: "
        f"{superadas}/{len(pruebas)}"
    )


if __name__ == "__main__":
    main()
