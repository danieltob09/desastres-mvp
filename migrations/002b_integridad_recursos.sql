BEGIN;

DO $$
BEGIN
    IF current_database() <>
        'desastres_seguridad_test_20261123203623'
    THEN
        RAISE EXCEPTION 'Base de datos incorrecta';
    END IF;
END $$;

ALTER TABLE public.recursos
    ADD CONSTRAINT chk_recursos_unidad_no_vacia
    CHECK (btrim(unidad_medida) <> '');

COMMIT;
