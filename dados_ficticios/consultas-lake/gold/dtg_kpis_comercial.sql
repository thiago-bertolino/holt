-- Gold: indicadores do comercial
SELECT
    data,
    SUM(pedidos) AS pedidos,
    SUM(valor_vendido) AS gmv,
    SUM(valor_vendido) / NULLIF(SUM(pedidos), 0) AS ticket_medio
FROM db_gold.dtg_vendas_diarias
GROUP BY 1
