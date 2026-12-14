"""DAG fictícia BI-COMERCIAL. Só define a orquestração; as queries vêm do repositório consultas-lake."""
from configs.comercial import TASK_CONFIGS

DAG_ID = "BI-COMERCIAL"
SCHEDULE = "30 4 * * *"

# Em produção, aqui o Airflow monta uma task por item de TASK_CONFIGS.
