"""DAG fictícia DI-RDS-1. Só define a orquestração; as queries vêm do repositório consultas-lake."""
from configs.ingestao_rds import TASK_CONFIGS

DAG_ID = "DI-RDS-1"
SCHEDULE = "0 1 * * *"

# Em produção, aqui o Airflow monta uma task por item de TASK_CONFIGS.
