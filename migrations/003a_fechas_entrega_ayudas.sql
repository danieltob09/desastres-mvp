BEGIN;

DO $$
BEGIN
    IF current_database() <>
        'desastres_seguridad_test_20261123203623'
    THEN
        RAISE EXCEPTION
            'Migracion permitida exclusivamente en laboratorio';
    END IF;
END;
$$;

SET LOCAL lock_timeout = '10s';
SET LOCAL statement_timeout = '30s';

LOCK TABLE public.ayudas
    IN ACCESS EXCLUSIVE MODE;

DO $$
BEGIN
    IF EXISTS (SELECT 1 FROM public.ayudas) THEN
        RAISE EXCEPTION
            'Existen ayudas. Se requiere estrategia de migracion de datos';
    END IF;
END;
$$;

ALTER TABLE public.ayudas
    RENAME COLUMN fecha_entrega
    TO fecha_entrega_prevista;

ALTER TABLE public.ayudas
    ADD COLUMN fecha_entrega_efectiva DATE;

ALTER INDEX public.idx_ayudas_fecha
    RENAME TO idx_ayudas_fecha_prevista;

ALTER TABLE public.ayudas
    RENAME CONSTRAINT ayudas_fecha_entrega_not_null
    TO ayudas_fecha_entrega_prevista_not_null;

COMMIT;
