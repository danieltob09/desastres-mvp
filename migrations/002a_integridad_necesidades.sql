BEGIN;

DO $$
BEGIN
    IF current_database() <>
        'desastres_seguridad_test_20261123203623'
    THEN
        RAISE EXCEPTION 'Base de datos incorrecta';
    END IF;
END $$;

ALTER TABLE public.necesidades
    ALTER COLUMN cantidad_requerida SET NOT NULL,
    ALTER COLUMN unidad_medida SET NOT NULL;

ALTER TABLE public.necesidades
    ADD CONSTRAINT chk_necesidades_unidad_no_vacia
    CHECK (btrim(unidad_medida) <> '');

COMMIT;
