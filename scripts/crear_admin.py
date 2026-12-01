from getpass import getpass

from backend.database import get_connection
from backend.auth.security import hash_password


def main():
    with get_connection() as conn:
        with conn.cursor() as cur:
            cur.execute("SELECT current_database()")
            database = cur.fetchone()["current_database"]

            if database != "desastres_seguridad_test_20261123203623":
                raise RuntimeError("Base de datos incorrecta")

            cur.execute("""
                SELECT id_rol
                FROM public.roles
                WHERE nombre = 'administrador'
                  AND estado = TRUE
            """)

            role = cur.fetchone()

            if not role:
                raise RuntimeError("Rol administrador no disponible")

            nombres = input("Nombres: ").strip()
            apellidos = input("Apellidos: ").strip()
            correo = input("Correo: ").strip().lower()

            if not nombres or not apellidos or not correo:
                raise ValueError("Los campos son obligatorios")

            password = getpass("Contrasena: ")
            confirmation = getpass("Confirmar contrasena: ")

            if password != confirmation:
                raise ValueError("Las contrasenas no coinciden")

            if len(password) < 15:
                raise ValueError("Minimo 15 caracteres")

            hashed = hash_password(password)

            cur.execute("""
                INSERT INTO public.usuarios (
                    id_rol,
                    nombres,
                    apellidos,
                    correo,
                    contrasena_hash,
                    estado
                )
                VALUES (%s, %s, %s, %s, %s, TRUE)
                RETURNING id_usuario
            """, (
                role["id_rol"],
                nombres,
                apellidos,
                correo,
                hashed
            ))

            user = cur.fetchone()

    print("Administrador creado correctamente")
    print("ID:", user["id_usuario"])


if __name__ == "__main__":
    main()
