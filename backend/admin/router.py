import psycopg

from fastapi import APIRouter, Depends, HTTPException, Path

from backend.database import get_connection
from backend.auth.dependencies import require_admin
from backend.auth.schemas import AuthenticatedUser
from backend.admin.schemas import DisasterReview


router = APIRouter(
    prefix="/admin",
    tags=["Administracion"],
    dependencies=[Depends(require_admin)],
)


@router.get("/desastres")
def listar_desastres_admin():
    try:
        with get_connection() as conn:
            return conn.execute("""
                SELECT
                    d.id_desastre,
                    d.codigo_externo,
                    d.nombre,
                    d.descripcion,
                    d.fecha_inicio,
                    d.fecha_fin,
                    d.latitud,
                    d.longitud,
                    d.estado,
                    d.estado_verificacion,
                    d.verificado_por,
                    d.fecha_verificacion,
                    d.fecha_registro,
                    td.id_tipo_desastre,
                    td.nombre AS tipo_desastre,
                    m.id_municipio,
                    m.nombre AS municipio,
                    dep.id_departamento,
                    dep.nombre AS departamento
                FROM public.desastres AS d
                JOIN public.tipos_desastre AS td
                    ON td.id_tipo_desastre = d.id_tipo_desastre
                JOIN public.municipios AS m
                    ON m.id_municipio = d.id_municipio
                JOIN public.departamentos AS dep
                    ON dep.id_departamento = m.id_departamento
                ORDER BY d.fecha_inicio DESC, d.id_desastre DESC
            """).fetchall()

    except psycopg.Error as exc:
        raise HTTPException(
            status_code=503,
            detail="No fue posible consultar los desastres."
        ) from exc


@router.patch("/desastres/{id_desastre}/revision")
def revisar_desastre(
    datos: DisasterReview,
    id_desastre: int = Path(gt=0, le=2147483647),
    admin: AuthenticatedUser = Depends(require_admin),
):
    try:
        with get_connection() as conn:
            with conn.transaction():

                actual = conn.execute("""
                    SELECT id_desastre, estado_verificacion
                    FROM public.desastres
                    WHERE id_desastre = %s
                    FOR UPDATE
                """, (id_desastre,)).fetchone()

                if actual is None:
                    raise HTTPException(
                        status_code=404,
                        detail="Desastre no encontrado."
                    )

                if actual["estado_verificacion"] != "pendiente":
                    raise HTTPException(
                        status_code=409,
                        detail="El desastre ya fue revisado."
                    )

                row = conn.execute("""
                    UPDATE public.desastres
                    SET
                        estado_verificacion = %s,
                        verificado_por = %s,
                        fecha_verificacion = CURRENT_TIMESTAMP
                    WHERE id_desastre = %s
                    RETURNING
                        id_desastre,
                        nombre,
                        estado,
                        estado_verificacion,
                        verificado_por,
                        fecha_verificacion
                """, (
                    datos.estado_verificacion,
                    admin.id_usuario,
                    id_desastre,
                )).fetchone()

        return row

    except psycopg.Error as exc:
        raise HTTPException(
            status_code=503,
            detail="No fue posible revisar el desastre."
        ) from exc
