import json
from getpass import getpass
from urllib.request import Request, urlopen
from urllib.error import HTTPError

BASE = "http://127.0.0.1:8000"
LAB = "desastres_seguridad_test_20261123203623"

def request(method, path, body=None, token=None):
    headers = {"Content-Type": "application/json"}

    if token:
        headers["Authorization"] = f"Bearer {token}"

    data = json.dumps(body).encode() if body is not None else None

    req = Request(
        BASE + path,
        data=data,
        headers=headers,
        method=method,
    )

    try:
        with urlopen(req, timeout=15) as response:
            return response.status, json.loads(response.read())

    except HTTPError as exc:
        return exc.code, json.loads(exc.read())

status, health = request("GET", "/health")

if status != 200 or health.get("base_datos") != LAB:
    raise RuntimeError("Base de datos incorrecta")

print("Laboratorio validado")

correo = input("Correo administrador: ").strip()
password = getpass("Contrasena: ")

status, auth = request("POST", "/auth/login", {
    "correo": correo,
    "contrasena": password,
})

del password

if status != 200:
    raise RuntimeError(f"Login fallido: HTTP {status}")

token = auth["access_token"]

status, me = request("GET", "/auth/me", token=token)

if status != 200 or me.get("rol") != "administrador":
    raise RuntimeError("Identidad administrativa no validada")

print("Administrador autenticado")

tests = [
    ("ADM-04", 2, {"estado_verificacion": "inventado"}, 422),
    ("ADM-05", 2, {
        "estado_verificacion": "verificado",
        "verificado_por": 25
    }, 422),
    ("ADM-06", 999999, {
        "estado_verificacion": "verificado"
    }, 404),
    ("ADM-11", 1, {
        "estado_verificacion": "rechazado"
    }, 409),
    ("ADM-12", 2, {
        "estado_verificacion": "rechazado"
    }, 200),
]

passed = 0

for name, event_id, body, expected in tests:
    status, result = request(
        "PATCH",
        f"/admin/desastres/{event_id}/revision",
        body,
        token,
    )

    ok = status == expected

    print(
        name,
        "PASS" if ok else "FAIL",
        f"HTTP {status}",
        f"Esperado: {expected}"
    )

    if not ok:
        print(result)
        break

    passed += 1

    if name == "ADM-12":
        print(result)

print(f"\nPruebas aprobadas: {passed}/{len(tests)}")

if passed == len(tests):
    status, result = request("GET", "/desastres/2")
    print("Evento rechazado:", status)

    status, result = request("GET", "/estadisticas/resumen")
    print("Resumen publico:", result)
