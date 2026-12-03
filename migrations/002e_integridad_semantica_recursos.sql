BEGIN ISOLATION LEVEL READ COMMITTED;

DO $$
BEGIN
    IF current_database() <>
        'desastres_seguridad_test_20261123203623'
    THEN
        RAISE EXCEPTION 'Base de datos incorrecta';
    END IF;
END $$;

SET LOCAL lock_timeout = '10s';

-- RN-REC-001:
-- Proteger categoria y unidad cuando existan
-- ayudas registradas para el recurso.

CREATE OR REPLACE FUNCTION
    public.validar_actualizacion_recurso()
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
        WHERE a.id_recurso = OLD.id_recurso
    )
    THEN
        RAISE EXCEPTION
            'No se permite cambiar la categoria o unidad de un recurso con ayudas registradas';
    END IF;

    RETURN NEW;
END;
$function$;

-- Sincronizar el registro de ayudas con
-- las modificaciones del recurso asociado.

CREATE FUNCTION public.bloquear_recurso_ayuda()
RETURNS trigger
LANGUAGE plpgsql
AS $function$
BEGIN
    IF current_setting('transaction_isolation')
        <> 'read committed'
    THEN
        RAISE EXCEPTION
            'El registro de ayudas requiere READ COMMITTED';
    END IF;

    PERFORM 1
    FROM public.recursos
    WHERE id_recurso = NEW.id_recurso
    FOR SHARE;

    IF NOT FOUND THEN
        RAISE EXCEPTION
            'El recurso asociado no existe'
            USING ERRCODE = '23503';
    END IF;

    RETURN NEW;
END;
$function$;

CREATE TRIGGER trg_bloquear_recurso_ayuda
BEFORE INSERT OR UPDATE OF id_recurso
ON public.ayudas
FOR EACH ROW
EXECUTE FUNCTION public.bloquear_recurso_ayuda();

COMMIT;
