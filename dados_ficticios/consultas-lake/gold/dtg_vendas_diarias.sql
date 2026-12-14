-- Gold: vendas aprovadas por dia, canal e produto
SELECT
    p.data_pedido AS data,
    p.canal,
    p.produto,
    COUNT(DISTINCT p.id_pedido) AS pedidos,
    SUM(pg.valor) AS valor_vendido
FROM db_silver.dts_pedidos p
JOIN db_silver.dts_pagamentos pg ON pg.id_pedido = p.id_pedido
WHERE pg.status = 'aprovado'
GROUP BY 1, 2, 3
