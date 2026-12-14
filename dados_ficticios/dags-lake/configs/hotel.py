TASK_CONFIGS = [
    {"task_id": "dts_reservas_hotel", "athena_table_name": "dts_reservas_hotel", "path_query": "silver/dts_reservas_hotel.sql", "carga": "incremental"},
    {"task_id": "dtg_reservas_hotel", "athena_table_name": "dtg_reservas_hotel", "path_query": "gold/dtg_reservas_hotel.sql", "carga": "full"},
]
