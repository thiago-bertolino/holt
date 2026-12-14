"""DAG fictícia BI-KPIS. Só define a orquestração; as queries vêm do repositório consultas-lake."""
from configs.kpis import TASK_CONFIGS

DAG_ID = "BI-KPIS"
SCHEDULE = "0 5 * * *"

# Em produção, aqui o Airflow monta uma task por item de TASK_CONFIGS.
