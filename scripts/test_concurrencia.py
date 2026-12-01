import json
import secrets
from getpass import getpass
from concurrent.futures import ThreadPoolExecutor
from threading import Barrier
from urllib.request import Request, urlopen
from urllib.error import HTTPError

BASE = "http://127.0.0.1:8000"
LAB = "desastres_seguridad_test_20261123203623"

def request(method, path, body=None, token=None):
    headers = {"Content-Type": "application/json"}

    if token:
        headers["Authorization"] = f"Bearer {token}"

    data = json.dumps(body).encode() if body is not None else None
    req = Request(BASE + path, data=data,
                  headers=headers, method=method)

    try:
        with urlopen(req, timeout=15) as response:
            return response.status, json.loads(response.read())
    except HTTPError as exc:
        return exc.code, json.loads(exc.read())

def check(name, condition):
    print(name, "PASS" if condition else "FAIL")
    if not condition:
        raise RuntimeError(name)

status, health = request("GET", "/health")

check("LAB", status == 200 and health.get("base_datos") == LAB)

correo = input("Correo administrador: ").strip()
password = getpass("Contrasena: ")

status, auth = request("POST", "/auth/login", {
    "correo": correo,
    "contrasena": password,
})

del password

check("LOGIN", status == 200)
token = auth["access_token"]

codigo = "TEST-CONC-" + secrets.token_hex(6)

status, event = request("POST", "/desastres", {
    "id_tipo_desastre": 1,
    "id_municipio": 1,
    "codigo_externo": codigo,
    "nombre": "PRUEBA FICTICIA DE CONCURRENCIA",
    "descripcion": "Registro exclusivo de laboratorio",
    "fecha_inicio": "2026-12-01",
    "estado": "registrado",
}, token)

check("RBAC-006 REGISTRO AUTORIZADO", status == 201)

event_id = event["id_desastre"]
print("Evento temporal:", event_id)
print("Codigo externo:", codigo)

status, _ = request("GET", f"/desastres/{event_id}")
check("EVENTO NUEVO OCULTO", status == 404)

barrier = Barrier(2)

def review():
    barrier.wait(timeout=10)
    return request(
        "PATCH",
        f"/admin/desastres/{event_id}/revision",
        {"estado_verificacion": "rechazado"},
        token,
    )

with ThreadPoolExecutor(max_workers=2) as executor:
    futures = [executor.submit(review) for _ in range(2)]
    results = [future.result() for future in futures]

codes = sorted(result[0] for result in results)

print("Respuestas concurrentes:", codes)
check("CONCURRENCIA", codes == [200, 409])

status, _ = request("GET", f"/desastres/{event_id}")
check("EVENTO RECHAZADO OCULTO", status == 404)

print("\nPruebas completadas correctamente")
