TASK_CONFIGS = [
    {"task_id": "dts_pedidos", "athena_table_name": "dts_pedidos", "path_query": "silver/dts_pedidos.sql", "carga": "incremental"},
    {"task_id": "dts_pagamentos", "athena_table_name": "dts_pagamentos", "path_query": "silver/dts_pagamentos.sql", "carga": "incremental"},
    {"task_id": "dtg_vendas_diarias", "athena_table_name": "dtg_vendas_diarias", "path_query": "gold/dtg_vendas_diarias.sql", "carga": "full"},
]
