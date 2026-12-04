import secrets

from scripts.test_concurrencia_asignaciones import conectar
from scripts.test_http_humanitaria import solicitar
from backend.auth.security import hash_password

LAB = "desastres_seguridad_test_20261123203623"


def main():

    codigo, health = solicitar("GET", "/health")

    if codigo != 200 or health.get("base_datos") != LAB:
        raise RuntimeError("Laboratorio incorrecto")

    print("LABORATORIO VALIDADO: PASS")

    marca = f"LAB-HUM-004-{secrets.token_hex(8)}"
    correo = f"{marca.lower()}@example.invalid"
    password = secrets.token_urlsafe(24)

    aprobadas = 0
    user_id = None
    token = None

    def probar(nombre, metodo, ruta, esperado,
               datos=None, detalle=None):

        nonlocal aprobadas

        codigo, respuesta = solicitar(
            metodo, ruta, datos, token
        )

        print(f"\n{nombre}: HTTP {codigo}")

        if codigo != esperado:
            print("RESPUESTA:", respuesta)
            raise RuntimeError(
                f"Esperado {esperado}, recibido {codigo}"
            )

        if detalle is not None:
            if respuesta.get("detail") != detalle:
                raise RuntimeError("Mensaje inesperado")

        aprobadas += 1
        print("PASS")

        return respuesta

    try:

        with conectar() as conn:

            rol = conn.execute("""
                SELECT id_rol
                FROM public.roles
                WHERE nombre = 'administrador'
                  AND estado = TRUE
            """).fetchone()

            if rol is None:
                raise RuntimeError("Rol no disponible")

            usuario = conn.execute("""
                INSERT INTO public.usuarios (
                    id_rol, nombres, apellidos,
                    correo, contrasena_hash, estado
                )
                VALUES (
                    %s, 'Prueba', 'HUM-004',
                    %s, %s, TRUE
                )
                RETURNING id_usuario
            """, (
                rol["id_rol"],
                correo,
                hash_password(password)
            )).fetchone()

            user_id = usuario["id_usuario"]

        codigo, auth = solicitar(
            "POST",
            "/auth/login",
            {
                "correo": correo,
                "contrasena": password
            }
        )

        del password

        if codigo != 200:
            raise RuntimeError("Login fallido")

        token = auth["access_token"]
        del auth

        print("AUTENTICACION TEMPORAL: PASS")

        probar(
            "ORG-001", "GET",
            "/admin/organizaciones", 200
        )

        organizacion = probar(
            "ORG-002", "POST",
            "/admin/organizaciones", 201,
            {
                "nombre": marca,
                "tipo": "humanitaria",
                "correo": correo,
                "descripcion": "Organizacion ficticia"
            }
        )

        probar(
            "ORG-003", "POST",
            "/admin/organizaciones", 422,
            {
                "nombre": marca + "-tipo",
                "tipo": "invalido"
            }
        )

        probar(
            "ORG-004", "POST",
            "/admin/organizaciones", 422,
            {
                "nombre": "   ",
                "tipo": "humanitaria"
            }
        )

        categorias = probar(
            "CAT-001", "GET",
            "/admin/catalogos/categorias-necesidad",
            200
        )

        if not categorias:
            raise RuntimeError("Catalogo vacio")

        if not all(c["estado"] is True for c in categorias):
            raise RuntimeError("Categoria inactiva publicada")

        categoria_id = categorias[0]["id_categoria"]

        probar(
            "REC-001", "GET",
            "/admin/recursos", 200
        )

        recurso = probar(
            "REC-002", "POST",
            "/admin/recursos", 201,
            {
                "id_categoria": categoria_id,
                "nombre": marca,
                "unidad_medida": "unidades",
                "descripcion": "Recurso ficticio"
            }
        )

        with conectar() as conn:

            inexistente = conn.execute("""
                SELECT candidato AS id
                FROM generate_series(1, 10000) AS candidato
                WHERE NOT EXISTS (
                    SELECT 1
                    FROM public.categorias_necesidad
                    WHERE id_categoria = candidato
                )
                LIMIT 1
            """).fetchone()

            if inexistente is None:
                raise RuntimeError("Sin ID libre de prueba")

        probar(
            "REC-003", "POST",
            "/admin/recursos", 422,
            {
                "id_categoria": inexistente["id"],
                "nombre": marca + "-categoria",
                "unidad_medida": "unidades"
            },
            "La categoria indicada no existe."
        )

        probar(
            "REC-004", "POST",
            "/admin/recursos", 422,
            {
                "id_categoria": categoria_id,
                "nombre": marca + "-unidad",
                "unidad_medida": "   "
            }
        )

        with conectar() as conn:

            org = conn.execute("""
                SELECT *
                FROM public.organizaciones
                WHERE nombre LIKE %s
            """, (marca + "%",)).fetchall()

            rec = conn.execute("""
                SELECT *
                FROM public.recursos
                WHERE nombre LIKE %s
            """, (marca + "%",)).fetchall()

            if len(org) != 1 or len(rec) != 1:
                raise RuntimeError(
                    "Cantidad de registros inesperada"
                )

            if (
                org[0]["id_organizacion"]
                != organizacion["id_organizacion"]
                or org[0]["tipo"] != "humanitaria"
                or org[0]["correo"] != correo
                or rec[0]["id_recurso"]
                != recurso["id_recurso"]
                or rec[0]["id_categoria"] != categoria_id
                or rec[0]["unidad_medida"] != "unidades"
            ):
                raise RuntimeError("Persistencia incorrecta")

        print("\nPERSISTENCIA: PASS")
        print("REGISTROS INVALIDOS PERSISTIDOS: 0")

        aprobadas += 2

    finally:

        with conectar() as conn:

            for tabla in ("recursos", "organizaciones"):

                resultado = conn.execute(
                    f"DELETE FROM public.{tabla} "
                    "WHERE nombre LIKE %s",
                    (marca + "%",)
                )

                print(
                    f"LIMPIEZA {tabla}:",
                    resultado.rowcount
                )

            if user_id is not None:

                resultado = conn.execute("""
                    DELETE FROM public.usuarios
                    WHERE id_usuario = %s
                      AND correo = %s
                """, (user_id, correo))

                if resultado.rowcount != 1:
                    raise RuntimeError("Limpieza RBAC fallida")

        print("LIMPIEZA TEMPORAL: PASS")

    print(f"\nRESULTADO: {aprobadas}/11 PASS")


if __name__ == "__main__":
    main()
