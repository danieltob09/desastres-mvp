BEGIN ISOLATION LEVEL READ COMMITTED;

DO $$
BEGIN
    IF current_database() <> 'desastres_seguridad_test_20261123203623'
    THEN
        RAISE EXCEPTION 'Base de datos incorrecta';
    END IF;
END $$;

CREATE OR REPLACE FUNCTION public.validar_asignacion_ayuda()
 RETURNS trigger
 LANGUAGE plpgsql
AS $function$
DECLARE
    v_ayuda public.ayudas%ROWTYPE;
    v_necesidad public.necesidades%ROWTYPE;
    v_recurso public.recursos%ROWTYPE;

    v_total_ayuda NUMERIC;
    v_total_necesidad NUMERIC;
    v_excluir INTEGER := NULL;
BEGIN
    IF current_setting('transaction_isolation')
        <> 'read committed'
    THEN
        RAISE EXCEPTION
            'La asignacion requiere READ COMMITTED';
    END IF;

    -- Proteger la identidad de la asignacion.

    IF TG_OP = 'UPDATE' THEN
        IF NEW.id_ayuda_necesidad
                IS DISTINCT FROM OLD.id_ayuda_necesidad
            OR NEW.id_ayuda
                IS DISTINCT FROM OLD.id_ayuda
            OR NEW.id_necesidad
                IS DISTINCT FROM OLD.id_necesidad
        THEN
            RAISE EXCEPTION
                'No se permite modificar la identidad de la asignacion';
        END IF;

        v_excluir := OLD.id_ayuda_necesidad;
    END IF;

    -- Validar cantidad.

    IF NEW.cantidad_asignada IS NULL
        OR NEW.cantidad_asignada <= 0
        OR NEW.cantidad_asignada IN (
            'NaN'::numeric,
            'Infinity'::numeric,
            '-Infinity'::numeric
        )
    THEN
        RAISE EXCEPTION
            'La cantidad asignada debe ser positiva y finita';
    END IF;

    -- Mantener el orden original de bloqueos.

    SELECT *
    INTO STRICT v_ayuda
    FROM public.ayudas
    WHERE id_ayuda = NEW.id_ayuda
    FOR UPDATE;

    SELECT *
    INTO STRICT v_necesidad
    FROM public.necesidades
    WHERE id_necesidad = NEW.id_necesidad
    FOR UPDATE;

    SELECT *
    INTO STRICT v_recurso
    FROM public.recursos
    WHERE id_recurso = v_ayuda.id_recurso
    FOR SHARE;

    -- Validar afectacion.

    IF v_ayuda.id_afectacion <>
        v_necesidad.id_afectacion
    THEN
        RAISE EXCEPTION
            'La ayuda y la necesidad pertenecen a afectaciones diferentes';
    END IF;

    -- Validar categoria.

    IF v_recurso.id_categoria <>
        v_necesidad.id_categoria
    THEN
        RAISE EXCEPTION
            'La categoria del recurso no coincide con la necesidad';
    END IF;

    -- Validar unidad de medida.

    IF lower(btrim(v_recurso.unidad_medida)) <>
        lower(btrim(v_necesidad.unidad_medida))
    THEN
        RAISE EXCEPTION
            'Las unidades de medida no son compatibles';
    END IF;

    -- Calcular asignaciones excluyendo la fila
    -- que se modifica, cuando corresponda.

    SELECT COALESCE(SUM(cantidad_asignada), 0)
    INTO v_total_ayuda
    FROM public.ayudas_necesidades
    WHERE id_ayuda = NEW.id_ayuda
    AND (
        v_excluir IS NULL
        OR id_ayuda_necesidad <> v_excluir
    );

    SELECT COALESCE(SUM(cantidad_asignada), 0)
    INTO v_total_necesidad
    FROM public.ayudas_necesidades
    WHERE id_necesidad = NEW.id_necesidad
    AND (
        v_excluir IS NULL
        OR id_ayuda_necesidad <> v_excluir
    );

    -- Validar disponibilidad.

    IF v_total_ayuda + NEW.cantidad_asignada
        > v_ayuda.cantidad
    THEN
        RAISE EXCEPTION
            'Cantidad asignada supera la disponibilidad de la ayuda';
    END IF;

    -- Validar capacidad requerida.

    IF v_total_necesidad + NEW.cantidad_asignada
        > v_necesidad.cantidad_requerida
    THEN
        RAISE EXCEPTION
            'Cantidad asignada supera la necesidad requerida';
    END IF;

    RETURN NEW;
END;
$function$;

DROP TRIGGER trg_validar_asignacion_ayuda ON public.ayudas_necesidades;

CREATE TRIGGER trg_validar_asignacion_ayuda BEFORE INSERT OR UPDATE ON public.ayudas_necesidades FOR EACH ROW EXECUTE FUNCTION public.validar_asignacion_ayuda();

COMMIT;
