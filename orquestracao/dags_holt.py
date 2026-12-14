"""Exemplo de como o Holt rodaria no Airflow da empresa (não roda na demo).

Duas DAGs:
- holt_varredura: de hora em hora, procura falhas e avisa quem perguntou sobre relatórios que normalizaram.
- holt_lista: a cada 3 horas, publica a lista de relatórios com problema no canal do time.

Variáveis de ambiente esperadas no worker: HOLT_MODO=producao, HOLT_CONFIG e as credenciais
descritas em config_producao.exemplo.json.
"""

import datetime as dt

from airflow import DAG
from airflow.operators.python import PythonOperator

PADRAO = {"owner": "dados", "retries": 1, "retry_delay": dt.timedelta(minutes=5)}


def varrer():
    from holt import fontes, varredura
    from holt.bot import HoltBot

    _, normalizados = varredura.executar_varredura()
    bot = HoltBot()
    for usuario, aviso in bot.avisos_de_normalizacao(normalizados) + bot.avisos_de_cards():
        fontes.postar_slack(usuario, aviso)


def publicar():
    from holt import fontes, varredura
    from holt.config import CANAL_ALERTAS

    incidentes = varredura.incidentes_atuais()
    if incidentes:
        fontes.postar_slack(CANAL_ALERTAS, varredura.publicar_lista(incidentes))


with DAG(
    "holt_varredura",
    schedule="0 * * * *",
    start_date=dt.datetime(2026, 12, 1),
    catchup=False,
    default_args=PADRAO,
    tags=["holt"],
) as dag_varredura:
    PythonOperator(task_id="varrer", python_callable=varrer)

with DAG(
    "holt_lista",
    schedule="15 */3 * * *",
    start_date=dt.datetime(2026, 12, 1),
    catchup=False,
    default_args=PADRAO,
    tags=["holt"],
) as dag_lista:
    PythonOperator(task_id="publicar_lista", python_callable=publicar)
