import os
from dotenv import load_dotenv

LAB_DATABASE = "desastres_seguridad_test_20261123203623"

load_dotenv()

os.environ["DB_NAME"] = LAB_DATABASE

from backend.auth.security import get_jwt_secret
from backend.database import get_connection

get_jwt_secret()

with get_connection() as conn:
    database = conn.execute(
        "SELECT current_database() AS db"
    ).fetchone()["db"]

    if database != LAB_DATABASE:
        raise RuntimeError("Base de datos incorrecta")

    print("Base de datos validada:", database, flush=True)

print("Configuracion JWT validada", flush=True)

import uvicorn
from backend.main import app

uvicorn.run(app, host="127.0.0.1", port=8000)
