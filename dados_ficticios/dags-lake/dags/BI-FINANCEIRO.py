"""DAG fictícia BI-FINANCEIRO. Só define a orquestração; as queries vêm do repositório consultas-lake."""
from configs.financeiro import TASK_CONFIGS

DAG_ID = "BI-FINANCEIRO"
SCHEDULE = "0 4 * * *"

# Em produção, aqui o Airflow monta uma task por item de TASK_CONFIGS.
