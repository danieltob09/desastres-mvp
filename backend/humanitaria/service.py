from backend.database import get_connection

from backend.humanitaria.schemas import (
    ComunidadCreate,
    AfectacionCreate,
    OrganizacionCreate,
    RecursoCreate,
)


class ErrorHumanitario(Exception):
    pass


class ReferenciaInvalida(ErrorHumanitario):
    pass


class ConflictoHumanitario(ErrorHumanitario):
    pass


def listar_comunidades():
    with get_connection() as conn:
        return conn.execute("""
            SELECT
                c.id_comunidad,
                c.id_municipio,
                c.nombre,
                c.descripcion,
                c.direccion,
                c.latitud,
                c.longitud,
                c.poblacion_estimada,
                c.fecha_registro,
                c.estado,
                m.nombre AS municipio,
                d.nombre AS departamento
            FROM public.comunidades AS c
            JOIN public.municipios AS m
                ON m.id_municipio = c.id_municipio
            JOIN public.departamentos AS d
                ON d.id_departamento = m.id_departamento
            ORDER BY c.nombre, c.id_comunidad
        """).fetchall()


def crear_comunidad(datos: ComunidadCreate):
    with get_connection() as conn:
        with conn.transaction():

            municipio = conn.execute("""
                SELECT id_municipio
                FROM public.municipios
                WHERE id_municipio = %s
                FOR KEY SHARE
            """, (datos.id_municipio,)).fetchone()

            if municipio is None:
                raise ReferenciaInvalida(
                    "El municipio indicado no existe."
                )

            return conn.execute("""
                INSERT INTO public.comunidades (
                    id_municipio,
                    nombre,
                    descripcion,
                    direccion,
                    latitud,
                    longitud,
                    poblacion_estimada,
                    estado
                )
                VALUES (
                    %(id_municipio)s,
                    %(nombre)s,
                    %(descripcion)s,
                    %(direccion)s,
                    %(latitud)s,
                    %(longitud)s,
                    %(poblacion_estimada)s,
                    %(estado)s
                )
                RETURNING
                    id_comunidad,
                    id_municipio,
                    nombre,
                    descripcion,
                    direccion,
                    latitud,
                    longitud,
                    poblacion_estimada,
                    estado,
                    fecha_registro
            """, datos.model_dump()).fetchone()


def listar_afectaciones():
    with get_connection() as conn:
        return conn.execute("""
            SELECT
                a.id_afectacion,
                a.id_desastre,
                a.id_comunidad,
                a.personas_afectadas,
                a.familias_afectadas,
                a.personas_fallecidas,
                a.personas_heridas,
                a.personas_desaparecidas,
                a.viviendas_afectadas,
                a.perdidas_economicas,
                a.descripcion,
                a.fecha_reporte,
                a.fecha_registro,
                d.nombre AS desastre,
                d.estado_verificacion,
                c.nombre AS comunidad
            FROM public.afectaciones AS a
            JOIN public.desastres AS d
                ON d.id_desastre = a.id_desastre
            JOIN public.comunidades AS c
                ON c.id_comunidad = a.id_comunidad
            ORDER BY
                a.fecha_reporte DESC,
                a.id_afectacion DESC
        """).fetchall()


def crear_afectacion(datos: AfectacionCreate):
    with get_connection() as conn:
        with conn.transaction():

            desastre = conn.execute("""
                SELECT
                    id_desastre,
                    estado_verificacion
                FROM public.desastres
                WHERE id_desastre = %s
                FOR SHARE
            """, (datos.id_desastre,)).fetchone()

            if desastre is None:
                raise ReferenciaInvalida(
                    "El desastre indicado no existe."
                )

            if desastre["estado_verificacion"] == "rechazado":
                raise ConflictoHumanitario(
                    "El desastre fue rechazado."
                )

            comunidad = conn.execute("""
                SELECT
                    id_comunidad,
                    estado
                FROM public.comunidades
                WHERE id_comunidad = %s
                FOR SHARE
            """, (datos.id_comunidad,)).fetchone()

            if comunidad is None:
                raise ReferenciaInvalida(
                    "La comunidad indicada no existe."
                )

            if not comunidad["estado"]:
                raise ConflictoHumanitario(
                    "La comunidad se encuentra inactiva."
                )

            return conn.execute("""
                INSERT INTO public.afectaciones (
                    id_desastre,
                    id_comunidad,
                    personas_afectadas,
                    familias_afectadas,
                    personas_fallecidas,
                    personas_heridas,
                    personas_desaparecidas,
                    viviendas_afectadas,
                    perdidas_economicas,
                    descripcion,
                    fecha_reporte
                )
                VALUES (
                    %(id_desastre)s,
                    %(id_comunidad)s,
                    %(personas_afectadas)s,
                    %(familias_afectadas)s,
                    %(personas_fallecidas)s,
                    %(personas_heridas)s,
                    %(personas_desaparecidas)s,
                    %(viviendas_afectadas)s,
                    %(perdidas_economicas)s,
                    %(descripcion)s,
                    %(fecha_reporte)s
                )
                RETURNING *
            """, datos.model_dump()).fetchone()


def listar_organizaciones():
    with get_connection() as conn:
        return conn.execute("""
            SELECT
                id_organizacion,
                nombre,
                tipo,
                correo,
                telefono,
                descripcion,
                estado
            FROM public.organizaciones
            ORDER BY nombre, id_organizacion
        """).fetchall()


def crear_organizacion(datos: OrganizacionCreate):
    with get_connection() as conn:
        with conn.transaction():

            return conn.execute("""
                INSERT INTO public.organizaciones (
                    nombre,
                    tipo,
                    correo,
                    telefono,
                    descripcion,
                    estado
                )
                VALUES (
                    %(nombre)s,
                    %(tipo)s,
                    %(correo)s,
                    %(telefono)s,
                    %(descripcion)s,
                    %(estado)s
                )
                RETURNING *
            """, datos.model_dump()).fetchone()


def listar_categorias_necesidad():
    with get_connection() as conn:
        return conn.execute("""
            SELECT
                id_categoria,
                nombre,
                descripcion,
                estado
            FROM public.categorias_necesidad
            WHERE estado = TRUE
            ORDER BY nombre, id_categoria
        """).fetchall()


def listar_recursos():
    with get_connection() as conn:
        return conn.execute("""
            SELECT
                r.id_recurso,
                r.id_categoria,
                r.nombre,
                r.descripcion,
                r.unidad_medida,
                r.estado,
                c.nombre AS categoria,
                c.estado AS categoria_activa
            FROM public.recursos AS r
            JOIN public.categorias_necesidad AS c
                ON c.id_categoria = r.id_categoria
            ORDER BY r.nombre, r.id_recurso
        """).fetchall()


def crear_recurso(datos: RecursoCreate):
    with get_connection() as conn:
        with conn.transaction():

            categoria = conn.execute("""
                SELECT
                    id_categoria,
                    estado
                FROM public.categorias_necesidad
                WHERE id_categoria = %s
                FOR SHARE
            """, (datos.id_categoria,)).fetchone()

            if categoria is None:
                raise ReferenciaInvalida(
                    "La categoria indicada no existe."
                )

            if not categoria["estado"]:
                raise ConflictoHumanitario(
                    "La categoria se encuentra inactiva."
                )

            return conn.execute("""
                INSERT INTO public.recursos (
                    id_categoria,
                    nombre,
                    descripcion,
                    unidad_medida,
                    estado
                )
                VALUES (
                    %(id_categoria)s,
                    %(nombre)s,
                    %(descripcion)s,
                    %(unidad_medida)s,
                    %(estado)s
                )
                RETURNING *
            """, datos.model_dump()).fetchone()


from backend.humanitaria.schemas import NecesidadCreate


def listar_necesidades():

    with get_connection() as conn:

        return conn.execute("""
            SELECT
                n.id_necesidad,
                n.id_afectacion,
                n.id_categoria,
                n.descripcion,
                n.cantidad_requerida,
                n.unidad_medida,
                n.prioridad,
                v.estado_calculado AS estado,
                v.cantidad_asignada,
                v.cantidad_verificada,
                v.saldo_asignacion,
                v.saldo_atencion,
                n.fecha_registro,
                c.nombre AS categoria,
                c.estado AS categoria_activa,
                d.nombre AS desastre,
                co.nombre AS comunidad
            FROM public.necesidades AS n
            JOIN public.v_estados_necesidades AS v
                ON v.id_necesidad = n.id_necesidad
            JOIN public.categorias_necesidad AS c
                ON c.id_categoria = n.id_categoria
            JOIN public.afectaciones AS a
                ON a.id_afectacion = n.id_afectacion
            JOIN public.desastres AS d
                ON d.id_desastre = a.id_desastre
            JOIN public.comunidades AS co
                ON co.id_comunidad = a.id_comunidad
            ORDER BY
                n.fecha_registro DESC,
                n.id_necesidad DESC
        """).fetchall()


def crear_necesidad(datos: NecesidadCreate):

    with get_connection() as conn:

        with conn.transaction():

            afectacion = conn.execute("""
                SELECT id_afectacion
                FROM public.afectaciones
                WHERE id_afectacion = %s
                FOR KEY SHARE
            """, (datos.id_afectacion,)).fetchone()

            if afectacion is None:
                raise ReferenciaInvalida(
                    "La afectacion indicada no existe."
                )

            categoria = conn.execute("""
                SELECT id_categoria, estado
                FROM public.categorias_necesidad
                WHERE id_categoria = %s
                FOR SHARE
            """, (datos.id_categoria,)).fetchone()

            if categoria is None:
                raise ReferenciaInvalida(
                    "La categoria indicada no existe."
                )

            if not categoria["estado"]:
                raise ConflictoHumanitario(
                    "La categoria se encuentra inactiva."
                )

            return conn.execute("""
                INSERT INTO public.necesidades (
                    id_afectacion,
                    id_categoria,
                    descripcion,
                    cantidad_requerida,
                    unidad_medida,
                    prioridad
                )
                VALUES (
                    %(id_afectacion)s,
                    %(id_categoria)s,
                    %(descripcion)s,
                    %(cantidad_requerida)s,
                    %(unidad_medida)s,
                    %(prioridad)s
                )
                RETURNING *
            """, datos.model_dump()).fetchone()


from backend.humanitaria.schemas import (
    AyudaCreate,
    AyudaEstadoUpdate,
    AsignacionCreate,
)


def listar_ayudas():

    with get_connection() as conn:

        return conn.execute("""
            SELECT
                ay.id_ayuda,
                ay.id_afectacion,
                ay.id_organizacion,
                ay.id_recurso,
                ay.cantidad,
                ay.fecha_entrega_prevista,
                ay.fecha_entrega_efectiva,
                ay.descripcion,
                ay.estado,
                ay.fecha_registro,
                o.nombre AS organizacion,
                o.estado AS organizacion_activa,
                r.nombre AS recurso,
                r.estado AS recurso_activo,
                r.unidad_medida,
                c.id_categoria,
                c.nombre AS categoria,
                c.estado AS categoria_activa,
                d.nombre AS desastre,
                co.nombre AS comunidad
            FROM public.ayudas AS ay
            JOIN public.organizaciones AS o
                ON o.id_organizacion = ay.id_organizacion
            JOIN public.recursos AS r
                ON r.id_recurso = ay.id_recurso
            JOIN public.categorias_necesidad AS c
                ON c.id_categoria = r.id_categoria
            JOIN public.afectaciones AS a
                ON a.id_afectacion = ay.id_afectacion
            JOIN public.desastres AS d
                ON d.id_desastre = a.id_desastre
            JOIN public.comunidades AS co
                ON co.id_comunidad = a.id_comunidad
            ORDER BY
                ay.fecha_registro DESC,
                ay.id_ayuda DESC
        """).fetchall()


def crear_ayuda(datos: AyudaCreate):

    with get_connection() as conn:

        with conn.transaction():

            conn.execute("""
                SET TRANSACTION ISOLATION LEVEL
                READ COMMITTED
            """)

            afectacion = conn.execute("""
                SELECT id_afectacion
                FROM public.afectaciones
                WHERE id_afectacion = %s
                FOR KEY SHARE
            """, (
                datos.id_afectacion,
            )).fetchone()

            if afectacion is None:
                raise ReferenciaInvalida(
                    "La afectacion indicada no existe."
                )

            organizacion = conn.execute("""
                SELECT id_organizacion
                FROM public.organizaciones
                WHERE id_organizacion = %s
                FOR KEY SHARE
            """, (
                datos.id_organizacion,
            )).fetchone()

            if organizacion is None:
                raise ReferenciaInvalida(
                    "La organizacion indicada no existe."
                )

            recurso = conn.execute("""
                SELECT
                    id_recurso,
                    id_categoria,
                    estado,
                    lower(btrim(unidad_medida)) =
                        lower(btrim(%s::text))
                        AS unidad_coincide
                FROM public.recursos
                WHERE id_recurso = %s
                FOR SHARE
            """, (
                datos.unidad_medida_esperada,
                datos.id_recurso
            )).fetchone()

            if recurso is None:
                raise ReferenciaInvalida(
                    "El recurso indicado no existe."
                )

            if not recurso["estado"]:
                raise ConflictoHumanitario(
                    "El recurso se encuentra inactivo."
                )

            if (
                recurso["id_categoria"]
                != datos.id_categoria_esperada
            ):
                raise ConflictoHumanitario(
                    "La categoria del recurso no coincide "
                    "con la categoria esperada."
                )

            if not recurso["unidad_coincide"]:
                raise ConflictoHumanitario(
                    "La unidad de medida del recurso no "
                    "coincide con la unidad esperada."
                )

            parametros = datos.model_dump(
                exclude={
                    "id_categoria_esperada",
                    "unidad_medida_esperada"
                }
            )

            return conn.execute("""
                INSERT INTO public.ayudas (
                    id_afectacion,
                    id_organizacion,
                    id_recurso,
                    cantidad,
                    fecha_entrega_prevista,
                    descripcion
                )
                VALUES (
                    %(id_afectacion)s,
                    %(id_organizacion)s,
                    %(id_recurso)s,
                    %(cantidad)s,
                    %(fecha_entrega_prevista)s,
                    %(descripcion)s
                )
                RETURNING *
            """, parametros).fetchone()


# Gestion transaccional de estados de ayudas

class RecursoNoEncontrado(ErrorHumanitario):
    pass


def actualizar_estado_ayuda(
    id_ayuda: int,
    datos: AyudaEstadoUpdate
):

    with get_connection() as conn:

        with conn.transaction():

            conn.execute("""
                SET TRANSACTION ISOLATION LEVEL
                READ COMMITTED
            """)

            ayuda = conn.execute("""
                SELECT
                    id_ayuda,
                    estado,
                    fecha_entrega_efectiva,
                    CURRENT_DATE AS hoy
                FROM public.ayudas
                WHERE id_ayuda = %s
                FOR UPDATE
            """, (id_ayuda,)).fetchone()

            if ayuda is None:
                raise RecursoNoEncontrado(
                    "La ayuda indicada no existe."
                )

            actual = ayuda["estado"]
            destino = datos.estado

            fecha_actual = ayuda[
                "fecha_entrega_efectiva"
            ]

            fecha_enviada = (
                "fecha_entrega_efectiva"
                in datos.model_fields_set
            )

            fecha_solicitada = (
                datos.fecha_entrega_efectiva
            )

            fecha_final = fecha_actual

            if actual == destino:

                if (
                    fecha_enviada
                    and fecha_solicitada != fecha_actual
                ):
                    raise ConflictoHumanitario(
                        "La fecha efectiva requiere "
                        "una transicion de estado."
                    )

            elif (
                actual == "registrada"
                and destino == "entregada"
            ):

                if fecha_solicitada is None:
                    raise ConflictoHumanitario(
                        "La entrega requiere una "
                        "fecha efectiva."
                    )

                if fecha_solicitada > ayuda["hoy"]:
                    raise ConflictoHumanitario(
                        "La fecha efectiva no puede "
                        "ser futura."
                    )

                fecha_final = fecha_solicitada

            elif (actual, destino) in (
                ("entregada", "verificada"),
                ("verificada", "entregada")
            ):

                if (
                    fecha_enviada
                    and fecha_solicitada != fecha_actual
                ):
                    raise ConflictoHumanitario(
                        "La transicion debe conservar "
                        "la fecha efectiva."
                    )

            elif (
                actual == "entregada"
                and destino == "registrada"
            ):

                if (
                    fecha_enviada
                    and fecha_solicitada is not None
                ):
                    raise ConflictoHumanitario(
                        "Una ayuda registrada no "
                        "admite fecha efectiva."
                    )

                fecha_final = None

            else:

                raise ConflictoHumanitario(
                    f"Transicion de ayuda no permitida: "
                    f"{actual} -> {destino}"
                )

            return conn.execute("""
                UPDATE public.ayudas
                SET
                    estado = %s,
                    fecha_entrega_efectiva = %s
                WHERE id_ayuda = %s
                RETURNING *
            """, (
                destino,
                fecha_final,
                id_ayuda
            )).fetchone()


# Gestion transaccional de asignaciones

def listar_asignaciones():
    with get_connection() as conn:
        return conn.execute("""
            SELECT
                an.id_ayuda_necesidad,
                an.id_ayuda,
                an.id_necesidad,
                an.cantidad_asignada,
                n.id_afectacion,
                n.descripcion AS necesidad,
                n.cantidad_requerida,
                r.nombre AS recurso,
                r.unidad_medida,
                o.nombre AS organizacion,
                ay.estado AS estado_ayuda
            FROM public.ayudas_necesidades AS an
            JOIN public.ayudas AS ay
                ON ay.id_ayuda = an.id_ayuda
            JOIN public.necesidades AS n
                ON n.id_necesidad = an.id_necesidad
            JOIN public.recursos AS r
                ON r.id_recurso = ay.id_recurso
            JOIN public.organizaciones AS o
                ON o.id_organizacion = ay.id_organizacion
            ORDER BY an.id_ayuda_necesidad DESC
        """).fetchall()


def crear_asignacion(datos: AsignacionCreate):

    with get_connection() as conn:

        with conn.transaction():

            conn.execute("""
                SET TRANSACTION ISOLATION LEVEL
                READ COMMITTED
            """)

            # 1. Bloquear ayuda.

            ayuda = conn.execute("""
                SELECT
                    id_ayuda,
                    id_afectacion,
                    id_recurso,
                    cantidad
                FROM public.ayudas
                WHERE id_ayuda = %s
                FOR UPDATE
            """, (datos.id_ayuda,)).fetchone()

            if ayuda is None:
                raise ReferenciaInvalida(
                    "La ayuda indicada no existe."
                )

            # 2. Bloquear necesidad.

            necesidad = conn.execute("""
                SELECT
                    id_necesidad,
                    id_afectacion,
                    id_categoria,
                    unidad_medida,
                    cantidad_requerida
                FROM public.necesidades
                WHERE id_necesidad = %s
                FOR UPDATE
            """, (datos.id_necesidad,)).fetchone()

            if necesidad is None:
                raise ReferenciaInvalida(
                    "La necesidad indicada no existe."
                )

            # 3. Bloquear recurso.

            recurso = conn.execute("""
                SELECT
                    id_recurso,
                    id_categoria,
                    lower(btrim(unidad_medida)) =
                        lower(btrim(%s::text))
                        AS unidad_coincide
                FROM public.recursos
                WHERE id_recurso = %s
                FOR SHARE
            """, (
                necesidad["unidad_medida"],
                ayuda["id_recurso"]
            )).fetchone()

            if recurso is None:
                raise ReferenciaInvalida(
                    "El recurso asociado no existe."
                )

            # 4. Validar compatibilidad.

            if (
                ayuda["id_afectacion"]
                != necesidad["id_afectacion"]
            ):
                raise ConflictoHumanitario(
                    "La ayuda y la necesidad pertenecen "
                    "a afectaciones diferentes."
                )

            if (
                recurso["id_categoria"]
                != necesidad["id_categoria"]
            ):
                raise ConflictoHumanitario(
                    "La categoria del recurso no "
                    "coincide con la necesidad."
                )

            if not recurso["unidad_coincide"]:
                raise ConflictoHumanitario(
                    "Las unidades de medida "
                    "no son compatibles."
                )

            # 5. Impedir asignaciones duplicadas.

            existente = conn.execute("""
                SELECT id_ayuda_necesidad
                FROM public.ayudas_necesidades
                WHERE id_ayuda = %s
                  AND id_necesidad = %s
            """, (
                datos.id_ayuda,
                datos.id_necesidad
            )).fetchone()

            if existente is not None:
                raise ConflictoHumanitario(
                    "La asignacion ya existe."
                )

            # 6. Consultar cantidades bajo bloqueo.

            total_ayuda = conn.execute("""
                SELECT
                    COALESCE(SUM(cantidad_asignada), 0)
                    AS total
                FROM public.ayudas_necesidades
                WHERE id_ayuda = %s
            """, (datos.id_ayuda,)).fetchone()["total"]

            total_necesidad = conn.execute("""
                SELECT
                    COALESCE(SUM(cantidad_asignada), 0)
                    AS total
                FROM public.ayudas_necesidades
                WHERE id_necesidad = %s
            """, (
                datos.id_necesidad,
            )).fetchone()["total"]

            # 7. Validar disponibilidad.

            if (
                total_ayuda + datos.cantidad_asignada
                > ayuda["cantidad"]
            ):
                raise ConflictoHumanitario(
                    "Cantidad asignada supera la "
                    "disponibilidad de la ayuda."
                )

            if (
                total_necesidad + datos.cantidad_asignada
                > necesidad["cantidad_requerida"]
            ):
                raise ConflictoHumanitario(
                    "Cantidad asignada supera "
                    "la necesidad requerida."
                )

            # 8. Registrar bajo proteccion del trigger.

            return conn.execute("""
                INSERT INTO public.ayudas_necesidades (
                    id_ayuda,
                    id_necesidad,
                    cantidad_asignada
                )
                VALUES (
                    %(id_ayuda)s,
                    %(id_necesidad)s,
                    %(cantidad_asignada)s
                )
                RETURNING
                    id_ayuda_necesidad,
                    id_ayuda,
                    id_necesidad,
                    cantidad_asignada
            """, datos.model_dump()).fetchone()
