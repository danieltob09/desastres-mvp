import secrets
from decimal import Decimal

from scripts.test_concurrencia_asignaciones import (
    conectar,
    preparar,
    limpiar,
    LAB_DATABASE,
)

from scripts.test_http_humanitaria import solicitar

from scripts.test_http_estados import (
    comprobar_laboratorio_vacio,
)

from backend.auth.security import hash_password


def main():

    codigo, health = solicitar("GET", "/health")

    assert codigo == 200
    assert health.get("base_datos") == LAB_DATABASE

    comprobar_laboratorio_vacio()

    correo = (
        f"lab-nec-est-{secrets.token_hex(8)}"
        "@example.invalid"
    )

    password = secrets.token_urlsafe(24)

    ids = None
    ayuda_b = None
    user_id = None
    aprobadas = 0

    try:

        ids = preparar()

        necesidad = ids["necesidades"][0]
        ayuda_a = ids["ayuda"]

        with conectar() as conn:

            rol = conn.execute("""
                SELECT id_rol
                FROM public.roles
                WHERE nombre = 'administrador'
                  AND estado = TRUE
            """).fetchone()

            assert rol is not None

            user_id = conn.execute("""
                INSERT INTO public.usuarios (
                    id_rol,
                    nombres,
                    apellidos,
                    correo,
                    contrasena_hash,
                    estado
                )
                VALUES (
                    %s, 'Prueba', 'NEC-ESTADOS',
                    %s, %s, TRUE
                )
                RETURNING id_usuario
            """, (
                rol["id_rol"],
                correo,
                hash_password(password),
            )).fetchone()["id_usuario"]

            hoy = conn.execute("""
                SELECT CURRENT_DATE AS hoy
            """).fetchone()["hoy"].isoformat()

            ayuda_b = conn.execute("""
                INSERT INTO public.ayudas (
                    id_afectacion,
                    id_organizacion,
                    id_recurso,
                    cantidad,
                    fecha_entrega_prevista,
                    estado
                )
                VALUES (
                    %s, %s, %s, 350,
                    CURRENT_DATE, 'registrada'
                )
                RETURNING id_ayuda
            """, (
                ids["afectacion"],
                ids["organizacion"],
                ids["recurso"],
            )).fetchone()["id_ayuda"]

        codigo, respuesta = solicitar(
            "POST",
            "/auth/login",
            {
                "correo": correo,
                "contrasena": password,
            },
        )

        del password

        assert codigo == 200, codigo

        token = respuesta["access_token"]

        print("AUTENTICACION TEMPORAL: PASS")

        def consultar():

            codigo, filas = solicitar(
                "GET",
                "/admin/necesidades",
                token=token,
            )

            assert codigo == 200, (codigo, filas)
            assert isinstance(filas, list)

            encontrados = [
                n for n in filas
                if n["id_necesidad"] == necesidad
            ]

            assert len(encontrados) == 1

            return encontrados[0]

        def comprobar(
            caso,
            estado,
            asignado,
            verificado,
        ):

            nonlocal aprobadas

            fila = consultar()

            asignado = Decimal(asignado)
            verificado = Decimal(verificado)

            esperados = {
                "cantidad_requerida": Decimal("500"),
                "cantidad_asignada": asignado,
                "cantidad_verificada": verificado,
                "saldo_asignacion": (
                    Decimal("500") - asignado
                ),
                "saldo_atencion": (
                    Decimal("500") - verificado
                ),
            }

            assert fila["estado"] == estado, (
                caso, fila["estado"], estado
            )

            for campo, esperado in esperados.items():

                actual = Decimal(str(fila[campo]))

                assert actual == esperado, (
                    caso, campo, actual, esperado
                )

            aprobadas += 1

            print(
                f"{caso} | {estado} | "
                f"Asignado: {asignado} | "
                f"Verificado: {verificado} | PASS"
            )

        def cambiar(ayuda, estado):

            datos = {"estado": estado}

            if estado == "entregada":

                with conectar() as conn:

                    actual = conn.execute("""
                        SELECT estado
                        FROM public.ayudas
                        WHERE id_ayuda = %s
                    """, (ayuda,)).fetchone()["estado"]

                if actual == "registrada":
                    datos["fecha_entrega_efectiva"] = hoy

            codigo, respuesta = solicitar(
                "PATCH",
                f"/admin/ayudas/{ayuda}/estado",
                datos,
                token,
            )

            assert codigo == 200, (
                ayuda, estado, codigo, respuesta
            )

        print("\n=== COBERTURA VERIFICADA ===")

        comprobar(
            "NEC-EST-001",
            "pendiente", "150", "0",
        )

        codigo, respuesta = solicitar(
            "POST",
            "/admin/asignaciones",
            {
                "id_ayuda": ayuda_b,
                "id_necesidad": necesidad,
                "cantidad_asignada": "350.00",
            },
            token,
        )

        assert codigo == 201, (codigo, respuesta)

        comprobar(
            "NEC-EST-002",
            "pendiente", "500", "0",
        )

        cambiar(ayuda_a, "entregada")

        comprobar(
            "NEC-EST-003",
            "pendiente", "500", "0",
        )

        cambiar(ayuda_a, "verificada")

        comprobar(
            "NEC-EST-004",
            "parcial", "500", "150",
        )

        cambiar(ayuda_b, "entregada")

        comprobar(
            "NEC-EST-005",
            "parcial", "500", "150",
        )

        cambiar(ayuda_b, "verificada")

        comprobar(
            "NEC-EST-006",
            "atendida", "500", "500",
        )

        print("\n=== REVERSIONES ===")

        cambiar(ayuda_a, "entregada")

        comprobar(
            "NEC-EST-007",
            "parcial", "500", "350",
        )

        cambiar(ayuda_b, "entregada")

        comprobar(
            "NEC-EST-008",
            "pendiente", "500", "0",
        )

        print("\n=== VISIBILIDAD TRANSACCIONAL ===")

        with conectar() as conn:

            resultado = conn.execute("""
                UPDATE public.ayudas
                SET estado = 'verificada'
                WHERE id_ayuda = %s
            """, (ayuda_a,))

            assert resultado.rowcount == 1

            comprobar(
                "NEC-EST-009",
                "pendiente", "500", "0",
            )

            conn.commit()

        comprobar(
            "NEC-EST-010",
            "parcial", "500", "150",
        )

        print("\n=== ROLLBACK ===")

        with conectar() as conn:

            resultado = conn.execute("""
                UPDATE public.ayudas
                SET estado = 'verificada'
                WHERE id_ayuda = %s
            """, (ayuda_b,))

            assert resultado.rowcount == 1

            comprobar(
                "NEC-EST-011",
                "parcial", "500", "150",
            )

            conn.rollback()

        comprobar(
            "NEC-EST-012",
            "parcial", "500", "150",
        )

        cambiar(ayuda_b, "verificada")

        comprobar(
            "NEC-EST-013",
            "atendida", "500", "500",
        )

        assert aprobadas == 13

    finally:

        print("\n=== LIMPIEZA AUTOMATICA ===")

        with conectar() as conn:

            if ayuda_b is not None:

                conn.execute("""
                    DELETE FROM public.ayudas_necesidades
                    WHERE id_ayuda = %s
                """, (ayuda_b,))

                conn.execute("""
                    DELETE FROM public.ayudas
                    WHERE id_ayuda = %s
                """, (ayuda_b,))

            conn.execute("""
                DELETE FROM public.usuarios
                WHERE correo = %s
            """, (correo,))

        if ids is not None:
            limpiar(ids)

        comprobar_laboratorio_vacio()

    print(f"\nRESULTADO: {aprobadas}/13 PASS")
    print("HTTP ESTADOS NECESIDADES: PASS")


if __name__ == "__main__":
    main()
