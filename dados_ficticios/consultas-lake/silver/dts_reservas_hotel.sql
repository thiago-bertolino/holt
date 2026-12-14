-- Silver: reservas de hotel
SELECT
    r.id_reserva,
    r.id_pedido,
    r.id_parceiro,
    r.cidade,
    r.noites,
    CONCAT('R$ ', CAST(r.valor_diaria AS VARCHAR)) AS valor_diaria,
    DATE(r.check_in) AS data_check_in,
    r.status
FROM db_bronze.dtb_reservas_hotel r
