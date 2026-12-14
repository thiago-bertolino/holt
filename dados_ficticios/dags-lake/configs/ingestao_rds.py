TASK_CONFIGS = [
    {"task_id": "dtb_pedidos", "athena_table_name": "dtb_pedidos", "origem": "rds-vendas.pedidos", "carga": "incremental"},
    {"task_id": "dtb_pagamentos", "athena_table_name": "dtb_pagamentos", "origem": "rds-vendas.pagamentos", "carga": "incremental"},
    {"task_id": "dtb_reservas_hotel", "athena_table_name": "dtb_reservas_hotel", "origem": "rds-hotel.reservas", "carga": "incremental"},
    {"task_id": "dtb_parceiros", "athena_table_name": "dtb_parceiros", "origem": "rds-hotel.parceiros", "carga": "full"},
    {"task_id": "dtb_estornos", "athena_table_name": "dtb_estornos", "origem": "rds-financeiro.estornos", "carga": "incremental"},
    {"task_id": "dtb_cupons", "athena_table_name": "dtb_cupons", "origem": "rds-marketing.cupons", "carga": "full"},
]
