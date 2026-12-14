-- Gold: taxa de cancelamento por dia e canal
SELECT
    p.data_pedido AS data,
    p.canal,
    COUNT(*) AS pedidos,
    COUNT_IF(p.status = 'cancelada') AS cancelados,
    COUNT_IF(p.status = 'cancelada') * 100.0 / COUNT(*) AS taxa_cancelamento
FROM db_silver.dts_pedidos p
GROUP BY 1, 2
