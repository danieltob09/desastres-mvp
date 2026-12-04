import json
from getpass import getpass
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

    casos = [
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
                "id_comunidad": 87,
                "fecha_reporte": "2026-12-02"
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
                "id_comunidad": 89,
                "fecha_reporte": "2026-12-02"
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
                "id_comunidad": 89,
                "fecha_reporte": "2026-12-03"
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


if __name__ == "__main__":
    main()
