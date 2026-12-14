-- Gold: uso de cupons por campanha
SELECT
    c.campanha,
    DATE(c.usado_em) AS data,
    COUNT(*) AS usos,
    SUM(c.desconto) AS desconto_total
FROM db_bronze.dtb_cupons c
GROUP BY 1, 2
