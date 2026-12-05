BEGIN;

SET LOCAL lock_timeout = '10s';
SET LOCAL statement_timeout = '30s';

DO $$
BEGIN
    IF current_database()
        <> 'desastres_seguridad_test_20261123203623'
    THEN
        RAISE EXCEPTION
            'Migracion permitida exclusivamente en laboratorio';
    END IF;
END;
$$;

LOCK TABLE public.ayudas IN ACCESS EXCLUSIVE MODE;

DO $$
BEGIN
    IF EXISTS (SELECT 1 FROM public.ayudas) THEN
        RAISE EXCEPTION
            'La tabla ayudas debe estar vacia';
    END IF;
END;
$$;

ALTER TABLE public.ayudas
ADD CONSTRAINT chk_ayudas_estado_fecha_efectiva
CHECK (
    (
        estado = 'registrada'
        AND fecha_entrega_efectiva IS NULL
    )
    OR
    (
        estado IN ('entregada', 'verificada')
        AND fecha_entrega_efectiva IS NOT NULL
    )
);

CREATE FUNCTION public.validar_transicion_ayuda()
RETURNS trigger
LANGUAGE plpgsql
AS $function$
BEGIN

    IF current_setting('transaction_isolation')
        <> 'read committed'
    THEN
        RAISE EXCEPTION
            'La gestion de estados requiere READ COMMITTED';
    END IF;

    -- Toda ayuda debe comenzar como registrada.

    IF TG_OP = 'INSERT' THEN

        IF NEW.estado IS DISTINCT FROM 'registrada' THEN
            RAISE EXCEPTION
                'Una ayuda debe iniciar en estado registrada';
        END IF;

        IF NEW.fecha_entrega_efectiva IS NOT NULL THEN
            RAISE EXCEPTION
                'Una ayuda registrada no admite fecha efectiva';
        END IF;

        RETURN NEW;

    END IF;

    -- Una actualizacion sin cambio de estado
    -- no puede modificar la fecha efectiva.

    IF NEW.estado IS NOT DISTINCT FROM OLD.estado THEN

        IF NEW.fecha_entrega_efectiva
            IS DISTINCT FROM OLD.fecha_entrega_efectiva
        THEN
            RAISE EXCEPTION
                'La fecha efectiva requiere una transicion de estado';
        END IF;

        RETURN NEW;

    END IF;

    -- REGISTRADA -> ENTREGADA

    IF OLD.estado = 'registrada'
        AND NEW.estado = 'entregada'
    THEN

        IF NEW.fecha_entrega_efectiva IS NULL THEN
            RAISE EXCEPTION
                'La entrega requiere una fecha efectiva';
        END IF;

        IF NOT isfinite(NEW.fecha_entrega_efectiva)
            OR NEW.fecha_entrega_efectiva > CURRENT_DATE
        THEN
            RAISE EXCEPTION
                'La fecha efectiva debe ser finita y no futura';
        END IF;

    -- ENTREGADA -> VERIFICADA
    -- VERIFICADA -> ENTREGADA

    ELSIF (
        OLD.estado = 'entregada'
        AND NEW.estado = 'verificada'
    ) OR (
        OLD.estado = 'verificada'
        AND NEW.estado = 'entregada'
    )
    THEN

        IF NEW.fecha_entrega_efectiva
            IS DISTINCT FROM OLD.fecha_entrega_efectiva
        THEN
            RAISE EXCEPTION
                'La transicion debe conservar la fecha efectiva';
        END IF;

    -- ENTREGADA -> REGISTRADA

    ELSIF OLD.estado = 'entregada'
        AND NEW.estado = 'registrada'
    THEN

        NEW.fecha_entrega_efectiva := NULL;

    -- Cualquier otra transicion queda prohibida.

    ELSE

        RAISE EXCEPTION
            'Transicion de ayuda no permitida: % -> %',
            OLD.estado,
            NEW.estado;

    END IF;

    RETURN NEW;

END;
$function$;

CREATE TRIGGER trg_validar_transicion_ayuda
BEFORE INSERT OR UPDATE OF estado, fecha_entrega_efectiva
ON public.ayudas
FOR EACH ROW
EXECUTE FUNCTION public.validar_transicion_ayuda();

COMMIT;
