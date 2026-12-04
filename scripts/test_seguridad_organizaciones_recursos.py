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

    marca = f"LAB-HUM-004-SEG-{secrets.token_hex(8)}"
    correo = f"{marca.lower()}@example.invalid"
    password = secrets.token_urlsafe(24)

    user_id = None
    categoria_id = None
    aprobadas = 0

    def validar(nombre, condicion):

        nonlocal aprobadas

        if not condicion:
            raise RuntimeError(f"{nombre}: FAIL")

        aprobadas += 1
        print(f"{nombre}: PASS")

    def probar(nombre, metodo, ruta, esperado,
               datos=None, token=None, detalle=None):

        codigo, respuesta = solicitar(
            metodo, ruta, datos, token
        )

        if codigo != esperado:
            print("RESPUESTA:", respuesta)

        condicion = codigo == esperado

        if detalle is not None:
            condicion = (
                condicion
                and respuesta.get("detail") == detalle
            )

        validar(
            f"{nombre} | HTTP {codigo}",
            condicion
        )

        return respuesta

    try:

        with conectar() as conn:

            roles = {
                fila["nombre"]: fila["id_rol"]
                for fila in conn.execute("""
                    SELECT id_rol, nombre
                    FROM public.roles
                    WHERE estado = TRUE
                """).fetchall()
            }

            categoria = conn.execute("""
                INSERT INTO public.categorias_necesidad (
                    nombre, descripcion, estado
                )
                VALUES (%s, %s, TRUE)
                RETURNING id_categoria
            """, (
                marca,
                "Categoria temporal de seguridad"
            )).fetchone()

            categoria_id = categoria["id_categoria"]

            usuario = conn.execute("""
                INSERT INTO public.usuarios (
                    id_rol, nombres, apellidos,
                    correo, contrasena_hash, estado
                )
                VALUES (
                    %s, 'Prueba', 'Seguridad',
                    %s, %s, TRUE
                )
                RETURNING id_usuario
            """, (
                roles["administrador"],
                correo,
                hash_password(password)
            )).fetchone()

            user_id = usuario["id_usuario"]

        operaciones = [
            ("GET", "/admin/organizaciones", None),
            ("GET", "/admin/recursos", None),
            (
                "GET",
                "/admin/catalogos/categorias-necesidad",
                None
            ),
            (
                "POST",
                "/admin/organizaciones",
                {
                    "nombre": marca,
                    "tipo": "humanitaria"
                }
            ),
            (
                "POST",
                "/admin/recursos",
                {
                    "id_categoria": categoria_id,
                    "nombre": marca,
                    "unidad_medida": "unidades"
                }
            )
        ]

        print("\n=== ACCESO ANONIMO ===")

        for metodo, ruta, datos in operaciones:

            probar(
                "ANONIMO", metodo, ruta,
                401, datos
            )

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

        print("\n=== ADMINISTRADOR ===")

        for metodo, ruta, datos in operaciones[:3]:

            probar(
                "ADMIN", metodo, ruta,
                200, datos, token
            )

        codigo, recurso = solicitar(
            "POST",
            "/admin/recursos",
            {
                "id_categoria": categoria_id,
                "nombre": marca,
                "unidad_medida": "unidades"
            },
            token
        )

        if codigo != 201:
            raise RuntimeError("No se creo el recurso historico")

        recurso_id = recurso["id_recurso"]

        print("\n=== CATEGORIA INACTIVA ===")

        with conectar() as conn:

            resultado = conn.execute("""
                UPDATE public.categorias_necesidad
                SET estado = FALSE
                WHERE id_categoria = %s
                  AND nombre = %s
            """, (categoria_id, marca))

            if resultado.rowcount != 1:
                raise RuntimeError("Desactivacion fallida")

        codigo, catalogo = solicitar(
            "GET",
            "/admin/catalogos/categorias-necesidad",
            token=token
        )

        validar(
            "CAT-002 | Categoria excluida",
            codigo == 200
            and all(
                c["id_categoria"] != categoria_id
                for c in catalogo
            )
        )

        probar(
            "REC-005",
            "POST",
            "/admin/recursos",
            409,
            {
                "id_categoria": categoria_id,
                "nombre": marca + "-invalido",
                "unidad_medida": "unidades"
            },
            token,
            "La categoria se encuentra inactiva."
        )

        codigo, recursos = solicitar(
            "GET",
            "/admin/recursos",
            token=token
        )

        validar(
            "HIST-001 | Conservacion historica",
            codigo == 200
            and any(
                r["id_recurso"] == recurso_id
                and r["id_categoria"] == categoria_id
                and r["categoria_activa"] is False
                for r in recursos
            )
        )

        for rol in ("investigador", "usuario"):

            print(f"\n=== ROL {rol.upper()} ===")

            with conectar() as conn:

                resultado = conn.execute("""
                    UPDATE public.usuarios
                    SET id_rol = %s
                    WHERE id_usuario = %s
                      AND correo = %s
                """, (
                    roles[rol],
                    user_id,
                    correo
                ))

                if resultado.rowcount != 1:
                    raise RuntimeError("Cambio de rol fallido")

            for metodo, ruta, datos in operaciones:

                probar(
                    rol.upper(),
                    metodo, ruta,
                    403, datos, token
                )

    finally:

        with conectar() as conn:

            for tabla in (
                "recursos",
                "organizaciones",
                "categorias_necesidad"
            ):

                resultado = conn.execute(
                    f"DELETE FROM public.{tabla} "
                    "WHERE nombre LIKE %s",
                    (marca + "%",)
                )

                print(
                    f"LIMPIEZA {tabla}:",
                    resultado.rowcount
                )

            conn.execute("""
                DELETE FROM public.usuarios
                WHERE correo = %s
            """, (correo,))

        with conectar() as conn:

            residual = 0

            for tabla in (
                "recursos",
                "organizaciones",
                "categorias_necesidad"
            ):

                residual += conn.execute(
                    f"SELECT COUNT(*) AS total "
                    f"FROM public.{tabla} "
                    "WHERE nombre LIKE %s",
                    (marca + "%",)
                ).fetchone()["total"]

            residual += conn.execute("""
                SELECT COUNT(*) AS total
                FROM public.usuarios
                WHERE correo = %s
            """, (correo,)).fetchone()["total"]

        validar(
            "LIM-001 | Limpieza independiente",
            residual == 0
        )

    print(f"\nRESULTADO: {aprobadas}/22 PASS")


if __name__ == "__main__":
    main()
