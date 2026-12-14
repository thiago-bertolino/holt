"""DAG fictícia BI-VENDAS. Só define a orquestração; as queries vêm do repositório consultas-lake."""
from configs.vendas import TASK_CONFIGS

DAG_ID = "BI-VENDAS"
SCHEDULE = "0 3 * * *"

# Em produção, aqui o Airflow monta uma task por item de TASK_CONFIGS.
