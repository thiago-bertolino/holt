-- Silver: pagamentos aprovados e estornados
SELECT
    pg.id_pagamento,
    pg.id_pedido,
    pg.meio_pagamento,
    CAST(pg.valor AS DECIMAL(12, 2)) AS valor,
    pg.status,
    DATE(pg.pago_em) AS data_pagamento,
    pg.updated_at
FROM db_bronze.dtb_pagamentos pg
