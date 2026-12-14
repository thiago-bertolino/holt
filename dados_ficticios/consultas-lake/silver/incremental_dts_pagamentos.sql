-- Incremental: pagamentos alterados na janela da carga
SELECT id_pagamento
FROM db_bronze.dtb_pagamentos
WHERE updated_at >= '{run_sinse}'
