import logging

import psycopg

from fastapi import APIRouter, Depends, HTTPException

from backend.auth.dependencies import require_admin

from backend.humanitaria.schemas import (
    ComunidadCreate,
    AfectacionCreate,
    OrganizacionCreate,
    RecursoCreate,
)

from backend.humanitaria import service


logger = logging.getLogger(__name__)


router = APIRouter(
    prefix="/admin",
    tags=["Gestion humanitaria"],
    dependencies=[Depends(require_admin)],
)


def ejecutar_servicio(operacion, *args):

    try:
        return operacion(*args)

    except service.RecursoNoEncontrado as exc:
        raise HTTPException(
            status_code=404,
            detail=str(exc)
        ) from exc

    except service.ReferenciaInvalida as exc:
        raise HTTPException(
            status_code=422,
            detail=str(exc)
        ) from exc

    except service.ConflictoHumanitario as exc:
        raise HTTPException(
            status_code=409,
            detail=str(exc)
        ) from exc

    except psycopg.errors.UniqueViolation as exc:
        raise HTTPException(
            status_code=409,
            detail="El registro ya existe."
        ) from exc

    except psycopg.errors.ForeignKeyViolation as exc:
        raise HTTPException(
            status_code=422,
            detail="Una referencia indicada no es valida."
        ) from exc

    except psycopg.errors.CheckViolation as exc:
        raise HTTPException(
            status_code=422,
            detail="Los datos incumplen una restriccion."
        ) from exc

    except (
        psycopg.errors.DeadlockDetected,
        psycopg.errors.SerializationFailure,
        psycopg.errors.LockNotAvailable,
    ) as exc:
        raise HTTPException(
            status_code=409,
            detail="Conflicto transaccional. Intente nuevamente."
        ) from exc

    except psycopg.OperationalError as exc:
        logger.error(
            "Error operativo en servicio humanitario: %s",
            exc.sqlstate
        )

        raise HTTPException(
            status_code=503,
            detail="Servicio de datos temporalmente no disponible."
        ) from exc

    except psycopg.Error as exc:

        conflictos_estado = {
            "ZH001": "Transicion de ayuda no permitida.",
            "ZH002": "Fecha efectiva incompatible con el estado.",
            "ZH003": "Estado inicial de ayuda no permitido.",
        }

        if exc.sqlstate in conflictos_estado:
            raise HTTPException(
                status_code=409,
                detail=conflictos_estado[exc.sqlstate]
            ) from exc

        logger.error(
            "Error de persistencia humanitaria: %s",
            exc.sqlstate
        )

        raise HTTPException(
            status_code=500,
            detail="Error interno de persistencia."
        ) from exc


@router.get("/comunidades")
def listar_comunidades():
    return ejecutar_servicio(
        service.listar_comunidades
    )


@router.post("/comunidades", status_code=201)
def crear_comunidad(datos: ComunidadCreate):
    return ejecutar_servicio(
        service.crear_comunidad,
        datos
    )


@router.get("/afectaciones")
def listar_afectaciones():
    return ejecutar_servicio(
        service.listar_afectaciones
    )


@router.post("/afectaciones", status_code=201)
def crear_afectacion(datos: AfectacionCreate):
    return ejecutar_servicio(
        service.crear_afectacion,
        datos
    )


@router.get("/organizaciones")
def listar_organizaciones():
    return ejecutar_servicio(
        service.listar_organizaciones
    )


@router.post("/organizaciones", status_code=201)
def crear_organizacion(datos: OrganizacionCreate):
    return ejecutar_servicio(
        service.crear_organizacion,
        datos
    )


@router.get("/recursos")
def listar_recursos():
    return ejecutar_servicio(
        service.listar_recursos
    )


@router.post("/recursos", status_code=201)
def crear_recurso(datos: RecursoCreate):
    return ejecutar_servicio(
        service.crear_recurso,
        datos
    )


@router.get("/catalogos/categorias-necesidad")
def listar_categorias_necesidad():
    return ejecutar_servicio(
        service.listar_categorias_necesidad
    )


from backend.humanitaria.schemas import NecesidadCreate

from backend.humanitaria.service import (
    listar_necesidades,
    crear_necesidad
)


@router.get("/necesidades")
def obtener_necesidades():
    return ejecutar_servicio(listar_necesidades)


@router.post("/necesidades", status_code=201)
def registrar_necesidad(datos: NecesidadCreate):
    return ejecutar_servicio(crear_necesidad, datos)


from backend.humanitaria.schemas import (
    AyudaCreate,
    AyudaEstadoUpdate,
    AsignacionCreate,
    Identificador,
)

from backend.humanitaria.service import (
    listar_ayudas,
    crear_ayuda
)


@router.get("/ayudas")
def obtener_ayudas():
    return ejecutar_servicio(listar_ayudas)


@router.post("/ayudas", status_code=201)
def registrar_ayuda(datos: AyudaCreate):
    return ejecutar_servicio(crear_ayuda, datos)


@router.patch("/ayudas/{id_ayuda}/estado", status_code=200)
def cambiar_estado_ayuda(
    id_ayuda: Identificador,
    datos: AyudaEstadoUpdate
):
    return ejecutar_servicio(
        service.actualizar_estado_ayuda,
        id_ayuda,
        datos
    )


@router.get("/asignaciones")
def obtener_asignaciones():
    return ejecutar_servicio(
        service.listar_asignaciones
    )


@router.post("/asignaciones", status_code=201)
def registrar_asignacion(datos: AsignacionCreate):
    return ejecutar_servicio(
        service.crear_asignacion,
        datos
    )
