BEGIN ISOLATION LEVEL READ COMMITTED;

DO $$
BEGIN
    IF current_database() <> 'desastres_seguridad_test_20261123203623'
    THEN
        RAISE EXCEPTION 'Base de datos incorrecta';
    END IF;
END $$;

CREATE INDEX idx_ayudas_necesidades_necesidad ON public.ayudas_necesidades USING btree (id_necesidad);

ALTER TABLE public.ayudas
ADD CONSTRAINT chk_ayudas_cantidad_finita
CHECK ((cantidad <> ALL (ARRAY['NaN'::numeric, 'Infinity'::numeric, '-Infinity'::numeric])));

ALTER TABLE public.necesidades
ADD CONSTRAINT chk_necesidades_cantidad_finita
CHECK ((cantidad_requerida <> ALL (ARRAY['NaN'::numeric, 'Infinity'::numeric, '-Infinity'::numeric])));

CREATE OR REPLACE FUNCTION public.validar_actualizacion_ayuda()
 RETURNS trigger
 LANGUAGE plpgsql
AS $function$
DECLARE
    v_total NUMERIC;
BEGIN
    IF current_setting('transaction_isolation')
        <> 'read committed'
    THEN
        RAISE EXCEPTION
            'La actualizacion requiere READ COMMITTED';
    END IF;

    SELECT COALESCE(SUM(cantidad_asignada), 0)
    INTO v_total
    FROM public.ayudas_necesidades
    WHERE id_ayuda = OLD.id_ayuda;

    IF NEW.cantidad < v_total THEN
        RAISE EXCEPTION
            'La cantidad de la ayuda es inferior a lo asignado';
    END IF;

    IF v_total > 0 AND (
        NEW.id_afectacion
            IS DISTINCT FROM OLD.id_afectacion
        OR NEW.id_recurso
            IS DISTINCT FROM OLD.id_recurso
    )
    THEN
        RAISE EXCEPTION
            'No se permite cambiar la afectacion o recurso de una ayuda asignada';
    END IF;

    RETURN NEW;
END;
$function$;

CREATE TRIGGER trg_validar_actualizacion_ayuda BEFORE UPDATE OF cantidad, id_afectacion, id_recurso ON public.ayudas FOR EACH ROW EXECUTE FUNCTION public.validar_actualizacion_ayuda();

CREATE OR REPLACE FUNCTION public.validar_actualizacion_necesidad()
 RETURNS trigger
 LANGUAGE plpgsql
AS $function$
DECLARE
    v_total NUMERIC;
BEGIN
    IF current_setting('transaction_isolation')
        <> 'read committed'
    THEN
        RAISE EXCEPTION
            'La actualizacion requiere READ COMMITTED';
    END IF;

    SELECT COALESCE(SUM(cantidad_asignada), 0)
    INTO v_total
    FROM public.ayudas_necesidades
    WHERE id_necesidad = OLD.id_necesidad;

    IF NEW.cantidad_requerida < v_total THEN
        RAISE EXCEPTION
            'La cantidad requerida es inferior a lo asignado';
    END IF;

    IF v_total > 0 AND (
        NEW.id_afectacion
            IS DISTINCT FROM OLD.id_afectacion
        OR NEW.id_categoria
            IS DISTINCT FROM OLD.id_categoria
        OR lower(btrim(NEW.unidad_medida))
            IS DISTINCT FROM
            lower(btrim(OLD.unidad_medida))
    )
    THEN
        RAISE EXCEPTION
            'No se permite cambiar la compatibilidad de una necesidad asignada';
    END IF;

    RETURN NEW;
END;
$function$;

CREATE TRIGGER trg_validar_actualizacion_necesidad BEFORE UPDATE OF cantidad_requerida, id_afectacion, id_categoria, unidad_medida ON public.necesidades FOR EACH ROW EXECUTE FUNCTION public.validar_actualizacion_necesidad();

CREATE OR REPLACE FUNCTION public.validar_actualizacion_recurso()
 RETURNS trigger
 LANGUAGE plpgsql
AS $function$
BEGIN
    IF current_setting('transaction_isolation')
        <> 'read committed'
    THEN
        RAISE EXCEPTION
            'La actualizacion requiere READ COMMITTED';
    END IF;

    IF (
        NEW.id_categoria
            IS DISTINCT FROM OLD.id_categoria
        OR lower(btrim(NEW.unidad_medida))
            IS DISTINCT FROM
            lower(btrim(OLD.unidad_medida))
    )
    AND EXISTS (
        SELECT 1
        FROM public.ayudas AS a
        JOIN public.ayudas_necesidades AS an
            ON an.id_ayuda = a.id_ayuda
        WHERE a.id_recurso = OLD.id_recurso
    )
    THEN
        RAISE EXCEPTION
            'No se permite cambiar la categoria o unidad de un recurso asignado';
    END IF;

    RETURN NEW;
END;
$function$;

CREATE TRIGGER trg_validar_actualizacion_recurso BEFORE UPDATE OF id_categoria, unidad_medida ON public.recursos FOR EACH ROW EXECUTE FUNCTION public.validar_actualizacion_recurso();

COMMIT;
