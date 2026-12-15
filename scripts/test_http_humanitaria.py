import json
from getpass import getpass
from uuid import uuid4
from datetime import date
from scripts.test_concurrencia_asignaciones import conectar
from urllib.request import Request, urlopen
from urllib.error import HTTPError

BASE = "http://127.0.0.1:8000"
LAB = "desastres_seguridad_test_20261123203623"


def solicitar(metodo, ruta, datos=None, token=None):
    headers = {}

    if token:
        headers["Authorization"] = f"Bearer {token}"

    cuerpo = None

    if datos is not None:
        headers["Content-Type"] = "application/json"
        cuerpo = json.dumps(datos).encode("utf-8")

    request = Request(
        BASE + ruta,
        data=cuerpo,
        headers=headers,
        method=metodo
    )

    try:
        with urlopen(request, timeout=10) as response:
            return response.status, json.load(response)

    except HTTPError as exc:
        return exc.code, json.loads(exc.read())



def validar_laboratorio(conn):
    base = conn.execute(
        "SELECT current_database() AS db"
    ).fetchone()["db"]

    if base != LAB:
        raise RuntimeError("Base de datos incorrecta")


def preparar_comunidades(marca):

    with conectar() as conn:

        validar_laboratorio(conn)

        conn.execute("SET LOCAL lock_timeout = '5s'")
        conn.execute("SET LOCAL statement_timeout = '15s'")

        municipio = conn.execute("""
            SELECT id_municipio
            FROM public.municipios
            WHERE id_municipio = 149
        """).fetchone()

        assert municipio is not None

        desastres = conn.execute("""
            SELECT id_desastre, estado_verificacion
            FROM public.desastres
            WHERE id_desastre IN (2, 3)
        """).fetchall()

        estados = {
            d["id_desastre"]: d["estado_verificacion"]
            for d in desastres
        }

        assert estados == {
            2: "rechazado",
            3: "verificado",
        }, estados

        ids = []

        for sufijo, estado in (
            ("INACTIVA", False),
            ("ACTIVA", True),
        ):

            fila = conn.execute("""
                INSERT INTO public.comunidades (
                    id_municipio,
                    nombre,
                    estado
                )
                VALUES (149, %s, %s)
                RETURNING id_comunidad
            """, (
                f"{marca}-{sufijo}",
                estado,
            )).fetchone()

            ids.append(fila["id_comunidad"])

        conn.commit()

    print("PASS | Comunidades temporales:", ids)

    return ids


def limpiar_comunidades(marca):

    with conectar() as conn:

        validar_laboratorio(conn)

        conn.execute("SET LOCAL lock_timeout = '5s'")
        conn.execute("SET LOCAL statement_timeout = '15s'")

        filas = conn.execute("""
            SELECT id_comunidad
            FROM public.comunidades
            WHERE nombre IN (%s, %s)
            FOR UPDATE
        """, (
            f"{marca}-INACTIVA",
            f"{marca}-ACTIVA",
        )).fetchall()

        for fila in filas:

            identificador = fila["id_comunidad"]

            conn.execute("""
                DELETE FROM public.afectaciones
                WHERE id_comunidad = %s
            """, (identificador,))

            conn.execute("""
                DELETE FROM public.comunidades
                WHERE id_comunidad = %s
            """, (identificador,))

        conn.commit()

    print("PASS | Limpieza de comunidades temporales")


def main():

    codigo, health = solicitar("GET", "/health")

    if codigo != 200 or health.get("base_datos") != LAB:
        raise RuntimeError("Base de datos incorrecta")

    print("LABORATORIO VALIDADO: PASS")

    correo = input("Correo administrador: ")
    contrasena = getpass("Contrasena: ")

    codigo, respuesta = solicitar(
        "POST",
        "/auth/login",
        {
            "correo": correo,
            "contrasena": contrasena
        }
    )

    del contrasena

    if codigo != 200:
        raise RuntimeError("Autenticacion fallida")

    token = respuesta["access_token"]
    del respuesta

    print("AUTENTICACION: PASS")

    marca = "LAB-HUM-" + uuid4().hex

    try:

        id_inactiva, id_activa = preparar_comunidades(marca)

        casos = [
            (
                "HTTP-012",
                "/admin/afectaciones",
                {
                    "id_desastre": 3,
                    "id_comunidad": 2147483647,
                    "fecha_reporte": date.today().isoformat()
                },
                422,
                "La comunidad indicada no existe.",
                token
            ),
            (
                "HTTP-006",
                "/admin/comunidades",
                {
                    "id_municipio": 2147483647,
                    "nombre": "LAB-HUM-003 Referencia invalida"
                },
                422,
                "El municipio indicado no existe.",
                token
            ),
            (
                "HTTP-009",
                "/admin/afectaciones",
                {
                    "id_desastre": 3,
                    "id_comunidad": id_inactiva,
                    "fecha_reporte": date.today().isoformat()
                },
                409,
                "La comunidad se encuentra inactiva.",
                token
            ),
            (
                "HTTP-010",
                "/admin/afectaciones",
                {
                    "id_desastre": 2,
                    "id_comunidad": id_activa,
                    "fecha_reporte": date.today().isoformat()
                },
                409,
                "El desastre fue rechazado.",
                token
            ),
            (
                "HTTP-011A",
                "/admin/comunidades",
                {
                    "id_municipio": 149,
                    "nombre": "LAB-HUM-003 Sin autenticacion"
                },
                401,
                "Credenciales invalidas o expiradas",
                None
            ),
            (
                "HTTP-011B",
                "/admin/afectaciones",
                {
                    "id_desastre": 3,
                    "id_comunidad": id_activa,
                    "fecha_reporte": date.today().isoformat()
                },
                401,
                "Credenciales invalidas o expiradas",
                None
            )
        ]

        aprobadas = 0

        for caso, ruta, datos, esperado, detalle, jwt in casos:

            codigo, respuesta = solicitar(
                "POST", ruta, datos, jwt
            )

            print(f"\n{caso}")
            print("HTTP:", codigo)
            print("RESPUESTA:", respuesta)

            if codigo != esperado:
                raise RuntimeError(
                    f"{caso}: codigo inesperado"
                )

            if respuesta.get("detail") != detalle:
                raise RuntimeError(
                    f"{caso}: mensaje inesperado"
                )

            print("PASS")
            aprobadas += 1

        print(f"\nRESULTADO: {aprobadas}/{len(casos)} PASS")

    finally:
        limpiar_comunidades(marca)


if __name__ == "__main__":
    main()
