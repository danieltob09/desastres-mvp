from decimal import Decimal

from pydantic import ValidationError

from backend.humanitaria.schemas import (
    ComunidadCreate,
    AfectacionCreate,
    OrganizacionCreate,
    RecursoCreate,
    NecesidadCreate,
    AyudaCreate,
    AsignacionCreate,
)


CASOS_VALIDOS = [
    (ComunidadCreate, {
        "id_municipio": 149,
        "nombre": "Comunidad ficticia",
        "poblacion_estimada": 250
    }),
    (AfectacionCreate, {
        "id_desastre": 3,
        "id_comunidad": 1,
        "personas_afectadas": 100,
        "fecha_reporte": "2026-12-02"
    }),
    (OrganizacionCreate, {
        "nombre": "Organizacion ficticia",
        "tipo": "humanitaria"
    }),
    (RecursoCreate, {
        "id_categoria": 2,
        "nombre": "Agua potable",
        "unidad_medida": "litros"
    }),
    (NecesidadCreate, {
        "id_afectacion": 1,
        "id_categoria": 2,
        "descripcion": "Suministro de agua",
        "cantidad_requerida": "500.00",
        "unidad_medida": "litros"
    }),
    (AyudaCreate, {
        "id_afectacion": 1,
        "id_organizacion": 1,
        "id_recurso": 1,
        "id_categoria_esperada": 2,
        "unidad_medida_esperada": "litros",
        "cantidad": "200.00",
        "fecha_entrega_prevista": "2026-12-02"
    }),
    (AsignacionCreate, {
        "id_ayuda": 1,
        "id_necesidad": 1,
        "cantidad_asignada": "150.00"
    })
]


CASOS_INVALIDOS = [
    (0, "id_municipio", 0),
    (0, "id_municipio", 2147483648),
    (0, "nombre", "   "),
    (0, "nombre", "A" * 151),
    (0, "latitud", "91"),
    (0, "longitud", "-181"),
    (0, "latitud", "4.12345678"),
    (0, "poblacion_estimada", -1),
    (0, "id_comunidad", 100),

    (1, "personas_afectadas", -1),
    (1, "familias_afectadas", -1),
    (1, "perdidas_economicas", "-100"),
    (1, "perdidas_economicas", "NaN"),
    (1, "fecha_reporte", "2026-02-30"),

    (2, "tipo", "desconocida"),
    (2, "correo", "a" * 151),
    (2, "telefono", "1" * 21),

    (3, "unidad_medida", "   "),
    (3, "unidad_medida", "a" * 51),

    (4, "cantidad_requerida", "0"),
    (4, "cantidad_requerida", "-10"),
    (4, "cantidad_requerida", "NaN"),
    (4, "cantidad_requerida", "Infinity"),
    (4, "cantidad_requerida", "10.123"),
    (4, "cantidad_requerida", "10000000000.00"),
    (4, "prioridad", "urgente"),
    (4, "estado", "atendida"),

    (5, "cantidad", "-200"),
    (5, "cantidad", "NaN"),
    (5, "id_categoria_esperada", 0),
    (5, "unidad_medida_esperada", ""),
    (5, "estado", "verificada"),

    (6, "cantidad_asignada", "0"),
    (6, "cantidad_asignada", "-150"),
    (6, "cantidad_asignada", "Infinity"),
    (6, "id_necesidad", 0)
]


def main():
    aprobadas = 0
    total = 0

    for modelo, datos in CASOS_VALIDOS:
        total += 1

        instancia = modelo.model_validate(datos)

        print("PASS VALIDO:", modelo.__name__)

        aprobadas += 1

    for indice, campo, valor in CASOS_INVALIDOS:
        total += 1

        modelo, datos = CASOS_VALIDOS[indice]
        entrada = {**datos, campo: valor}

        try:
            modelo.model_validate(entrada)

        except ValidationError as exc:
            errores = exc.errors()

            if not any(
                error["loc"] == (campo,)
                for error in errores
            ):
                raise RuntimeError(
                    f"Error inesperado: {errores}"
                ) from exc

            print(
                "PASS RECHAZADO:",
                modelo.__name__,
                campo
            )

            aprobadas += 1

        else:
            raise RuntimeError(
                f"Entrada invalida aceptada: "
                f"{modelo.__name__}.{campo}"
            )

    total += 1

    ayuda = AyudaCreate.model_validate(
        CASOS_VALIDOS[5][1]
    )

    if not isinstance(ayuda.cantidad, Decimal):
        raise RuntimeError("Cantidad no es Decimal")

    if ayuda.cantidad != Decimal("200.00"):
        raise RuntimeError("Cantidad incorrecta")

    print("PASS PRECISION DECIMAL")
    aprobadas += 1

    total += 1

    comunidad = ComunidadCreate(
        id_municipio=149,
        nombre="  Comunidad ficticia  "
    )

    if comunidad.nombre != "Comunidad ficticia":
        raise RuntimeError("Normalizacion incorrecta")

    print("PASS NORMALIZACION")
    aprobadas += 1

    print(f"RESULTADO: {aprobadas}/{total} PASS")


if __name__ == "__main__":
    main()
