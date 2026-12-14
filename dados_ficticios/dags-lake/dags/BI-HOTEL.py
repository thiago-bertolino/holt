"""DAG fictícia BI-HOTEL. Só define a orquestração; as queries vêm do repositório consultas-lake."""
from configs.hotel import TASK_CONFIGS

DAG_ID = "BI-HOTEL"
SCHEDULE = "30 3 * * *"

# Em produção, aqui o Airflow monta uma task por item de TASK_CONFIGS.
