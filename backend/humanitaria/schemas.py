from datetime import date
from decimal import Decimal
from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field


# Tipos reutilizables

Identificador = Annotated[
    int,
    Field(gt=0, le=2147483647)
]

EnteroNoNegativo = Annotated[
    int,
    Field(ge=0, le=2147483647)
]

Nombre = Annotated[
    str,
    Field(min_length=1, max_length=150)
]

UnidadMedida = Annotated[
    str,
    Field(min_length=1, max_length=50)
]

Cantidad = Annotated[
    Decimal,
    Field(
        gt=0,
        max_digits=12,
        decimal_places=2,
        allow_inf_nan=False
    )
]

PerdidasEconomicas = Annotated[
    Decimal,
    Field(
        ge=0,
        max_digits=18,
        decimal_places=2,
        allow_inf_nan=False
    )
]

Latitud = Annotated[
    Decimal,
    Field(
        ge=-90,
        le=90,
        max_digits=10,
        decimal_places=7,
        allow_inf_nan=False
    )
]

Longitud = Annotated[
    Decimal,
    Field(
        ge=-180,
        le=180,
        max_digits=10,
        decimal_places=7,
        allow_inf_nan=False
    )
]

Prioridad = Literal[
    "baja",
    "media",
    "alta",
    "critica"
]

TipoOrganizacion = Literal[
    "gubernamental",
    "humanitaria",
    "privada",
    "comunitaria",
    "otra"
]


class ModeloHumanitario(BaseModel):
    model_config = ConfigDict(
        extra="forbid",
        str_strip_whitespace=True,
        validate_default=True
    )


class ComunidadCreate(ModeloHumanitario):
    id_municipio: Identificador
    nombre: Nombre

    descripcion: str | None = None

    direccion: Annotated[
        str,
        Field(max_length=200)
    ] | None = None

    latitud: Latitud | None = None
    longitud: Longitud | None = None

    poblacion_estimada: EnteroNoNegativo | None = None

    estado: bool = True


class AfectacionCreate(ModeloHumanitario):
    id_desastre: Identificador
    id_comunidad: Identificador

    personas_afectadas: EnteroNoNegativo = 0
    familias_afectadas: EnteroNoNegativo = 0
    personas_fallecidas: EnteroNoNegativo = 0
    personas_heridas: EnteroNoNegativo = 0
    personas_desaparecidas: EnteroNoNegativo = 0
    viviendas_afectadas: EnteroNoNegativo = 0

    perdidas_economicas: PerdidasEconomicas | None = None

    descripcion: str | None = None
    fecha_reporte: date


class OrganizacionCreate(ModeloHumanitario):
    nombre: Nombre
    tipo: TipoOrganizacion

    correo: Annotated[
        str,
        Field(max_length=150)
    ] | None = None

    telefono: Annotated[
        str,
        Field(max_length=20)
    ] | None = None

    descripcion: str | None = None
    estado: bool = True


class RecursoCreate(ModeloHumanitario):
    id_categoria: Identificador
    nombre: Nombre
    descripcion: str | None = None
    unidad_medida: UnidadMedida
    estado: bool = True


class NecesidadCreate(ModeloHumanitario):
    id_afectacion: Identificador
    id_categoria: Identificador

    descripcion: Annotated[
        str,
        Field(min_length=1)
    ]

    cantidad_requerida: Cantidad
    unidad_medida: UnidadMedida
    prioridad: Prioridad = "media"


class AyudaCreate(ModeloHumanitario):
    id_afectacion: Identificador
    id_organizacion: Identificador
    id_recurso: Identificador

    id_categoria_esperada: Identificador
    unidad_medida_esperada: UnidadMedida

    cantidad: Cantidad
    fecha_entrega_prevista: date
    descripcion: str | None = None


class AsignacionCreate(ModeloHumanitario):
    id_ayuda: Identificador
    id_necesidad: Identificador
    cantidad_asignada: Cantidad


# Gestion de estados de ayudas

EstadoAyuda = Literal[
    "registrada",
    "entregada",
    "verificada"
]


class AyudaEstadoUpdate(ModeloHumanitario):
    estado: EstadoAyuda
    fecha_entrega_efectiva: date | None = None
