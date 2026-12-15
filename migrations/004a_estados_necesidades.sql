CREATE VIEW public.v_estados_necesidades AS
SELECT
    n.id_necesidad,
    n.cantidad_requerida,

    COALESCE(t.asignado, 0)
        AS cantidad_asignada,

    COALESCE(t.verificado, 0)
        AS cantidad_verificada,

    n.cantidad_requerida - COALESCE(t.asignado, 0)
        AS saldo_asignacion,

    n.cantidad_requerida - COALESCE(t.verificado, 0)
        AS saldo_atencion,

    CASE
        WHEN COALESCE(t.verificado, 0) = 0
            THEN 'pendiente'
        WHEN t.verificado < n.cantidad_requerida
            THEN 'parcial'
        ELSE 'atendida'
    END AS estado_calculado

FROM public.necesidades n

LEFT JOIN LATERAL (
    SELECT
        SUM(an.cantidad_asignada) AS asignado,

        SUM(an.cantidad_asignada) FILTER (
            WHERE a.estado = 'verificada'
        ) AS verificado

    FROM public.ayudas_necesidades an

    JOIN public.ayudas a
        ON a.id_ayuda = an.id_ayuda

    WHERE an.id_necesidad = n.id_necesidad

) t ON TRUE;

COMMENT ON VIEW public.v_estados_necesidades IS
    'Estado de necesidades calculado por cobertura de ayudas verificadas';
