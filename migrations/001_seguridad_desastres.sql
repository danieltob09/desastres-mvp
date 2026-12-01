BEGIN;

DO $$
BEGIN
    IF current_database() <> 'desastres_seguridad_test_20261123203623' THEN
        RAISE EXCEPTION 'Base de datos no autorizada para esta migracion';
    END IF;
END $$;

ALTER TABLE public.desastres
    ADD COLUMN estado_verificacion VARCHAR(20)
        NOT NULL DEFAULT 'pendiente',

    ADD COLUMN verificado_por INTEGER,

    ADD COLUMN fecha_verificacion TIMESTAMPTZ,

    ADD CONSTRAINT chk_desastres_verificacion
        CHECK (
            estado_verificacion IN (
                'pendiente',
                'verificado',
                'rechazado'
            )
        ),

    ADD CONSTRAINT fk_desastres_verificador
        FOREIGN KEY (verificado_por)
        REFERENCES public.usuarios(id_usuario)
        ON DELETE RESTRICT,

    ADD CONSTRAINT chk_desastres_revision
        CHECK (
            (
                estado_verificacion = 'pendiente'
                AND verificado_por IS NULL
                AND fecha_verificacion IS NULL
            )
            OR
            (
                estado_verificacion IN ('verificado', 'rechazado')
                AND verificado_por IS NOT NULL
                AND fecha_verificacion IS NOT NULL
            )
        );

CREATE INDEX idx_desastres_verificacion
    ON public.desastres(estado_verificacion);

COMMIT;
