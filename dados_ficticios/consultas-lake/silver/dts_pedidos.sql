-- Silver: pedidos tratados
SELECT
    p.id_pedido,
    p.id_cliente,
    p.canal,
    p.produto,
    CAST(p.valor_total AS DECIMAL(12, 2)) AS valor_total,
    p.status,
    DATE(p.criado_em) AS data_pedido,
    p.updated_at
FROM db_bronze.dtb_pedidos p
WHERE p.updated_at >= '{run_since}'
