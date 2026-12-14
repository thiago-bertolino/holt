-- Gold: reembolsos por motivo
SELECT
    DATE(e.estornado_em) AS data,
    e.motivo,
    COUNT(*) AS reembolsos,
    SUM(e.valor) AS valor_reembolsado
FROM db_bronze.dtb_estornos e
GROUP BY 1, 2
