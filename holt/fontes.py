"""Ponto único de acesso às fontes. O resto do Holt só chama estas funções.

Na demo, cada uma lê dados_ficticios/. Em produção (HOLT_MODO=producao), chama a API real.
As implementações ficam em holt/integracoes/.
"""

from .integracoes import obter
from .integracoes import _comum

ler_json = _comum.ler_json
salvar_json = _comum.salvar_json


def relatorios():
    """Power BI: relatórios e as consultas de cada dataset."""
    return obter("powerbi").relatorios()


def historico_atualizacao():
    """Power BI: última atualização agendada de cada relatório."""
    return obter("powerbi").historico_atualizacao()


def execucoes_airflow(dags=None):
    """Airflow: última execução de cada DAG, com o log da task que falhou."""
    return obter("airflow").execucoes(dags)


def frescor_tabelas():
    """Lake (Trino): data mais recente, volume e nulos de cada tabela monitorada."""
    return obter("lake").frescor()


def indicadores():
    """Lake (Trino): histórico diário dos indicadores monitorados."""
    return obter("lake").indicadores()


def alertas_data_quality():
    """Data quality: checagens que falharam no último dia."""
    return obter("data_quality").alertas()


def prs_mesclados():
    """GitHub: PRs mesclados recentemente nos dois repositórios."""
    return obter("github").prs_mesclados()


def abrir_card(relatorio, descricao, usuario, contexto):
    """Jira: abre um card de investigação e devolve a chave."""
    return obter("jira").abrir_card(relatorio, descricao, usuario, contexto)


def cards_concluidos():
    """Jira: cards abertos pelo Holt que o time já concluiu."""
    return obter("jira").cards_concluidos()


def postar_slack(destino, texto):
    """Slack: envia uma mensagem para um canal ou usuário."""
    obter("slack").postar(destino, texto)
