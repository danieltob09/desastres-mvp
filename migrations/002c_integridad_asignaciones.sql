
BEGIN;

DO $$
BEGIN
    IF current_database() <>
        'desastres_seguridad_test_20261123203623'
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
BEGIN
    IF current_setting('transaction_isolation')
        <> 'read committed'
    THEN
        RAISE EXCEPTION
            'La asignacion requiere READ COMMITTED';
    END IF;

    IF NEW.cantidad_asignada IS NULL
        OR NEW.cantidad_asignada <= 0
        OR NEW.cantidad_asignada = 'NaN'::numeric
    THEN
        RAISE EXCEPTION
            'La cantidad asignada debe ser positiva y finita';
    END IF;

    -- Bloquear la ayuda.
    SELECT *
    INTO STRICT v_ayuda
    FROM public.ayudas
    WHERE id_ayuda = NEW.id_ayuda
    FOR UPDATE;

    -- Bloquear la necesidad.
    SELECT *
    INTO STRICT v_necesidad
    FROM public.necesidades
    WHERE id_necesidad = NEW.id_necesidad
    FOR UPDATE;

    -- Consultar el recurso asociado.
    SELECT *
    INTO STRICT v_recurso
    FROM public.recursos
    WHERE id_recurso = v_ayuda.id_recurso
    FOR SHARE;

    -- ASG-001: misma afectacion.
    IF v_ayuda.id_afectacion <>
        v_necesidad.id_afectacion
    THEN
        RAISE EXCEPTION
            'La ayuda y la necesidad pertenecen a afectaciones diferentes';
    END IF;

    -- ASG-002: misma categoria.
    IF v_recurso.id_categoria <>
        v_necesidad.id_categoria
    THEN
        RAISE EXCEPTION
            'La categoria del recurso no coincide con la necesidad';
    END IF;

    -- ASG-003: misma unidad.
    IF lower(btrim(v_recurso.unidad_medida)) <>
        lower(btrim(v_necesidad.unidad_medida))
    THEN
        RAISE EXCEPTION
            'Las unidades de medida no son compatibles';
    END IF;

    -- Calcular cantidades ya asignadas.
    SELECT COALESCE(SUM(cantidad_asignada), 0)
    INTO v_total_ayuda
    FROM public.ayudas_necesidades
    WHERE id_ayuda = NEW.id_ayuda;

    SELECT COALESCE(SUM(cantidad_asignada), 0)
    INTO v_total_necesidad
    FROM public.ayudas_necesidades
    WHERE id_necesidad = NEW.id_necesidad;

    -- ASG-004: disponibilidad de la ayuda.
    IF v_total_ayuda + NEW.cantidad_asignada
        > v_ayuda.cantidad
    THEN
        RAISE EXCEPTION
            'Cantidad asignada supera la disponibilidad de la ayuda';
    END IF;

    -- ASG-005: capacidad de la necesidad.
    IF v_total_necesidad + NEW.cantidad_asignada
        > v_necesidad.cantidad_requerida
    THEN
        RAISE EXCEPTION
            'Cantidad asignada supera la necesidad requerida';
    END IF;

    RETURN NEW;
END;
$function$;

CREATE TRIGGER trg_validar_asignacion_ayuda BEFORE INSERT ON public.ayudas_necesidades FOR EACH ROW EXECUTE FUNCTION validar_asignacion_ayuda();

COMMIT;
