-- Gold: reservas de hotel com dados do parceiro
SELECT
    r.data_check_in AS data,
    r.cidade,
    pa.nome_parceiro,
    COUNT(*) AS reservas,
    SUM(r.noites) AS noites,
    r.valor_diaria
FROM db_silver.dts_reservas_hotel r
LEFT JOIN db_bronze.dtb_parceiros pa ON pa.id_parceiro = r.id_parceiro
WHERE r.status <> 'cancelada'
GROUP BY 1, 2, 3, 6
