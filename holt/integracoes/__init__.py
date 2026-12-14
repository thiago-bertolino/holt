"""Integrações do Holt. Cada sistema tem duas versões com a mesma interface:

- Demo: lê os arquivos de dados_ficticios/ (o que roda neste repositório).
- API: chama o sistema real. Escrita a partir da documentação oficial de cada API e não testada
  contra os serviços reais, porque o projeto não chegou a ser implantado.

A escolha é feita pela variável de ambiente HOLT_MODO (demo ou producao).
"""

from functools import lru_cache

from ..config import MODO, config_producao


@lru_cache(maxsize=None)
def obter(sistema):
    from . import airflow, data_quality, github, jira, lake, powerbi, slack

    modulos = {
        "powerbi": powerbi,
        "airflow": airflow,
        "lake": lake,
        "data_quality": data_quality,
        "github": github,
        "jira": jira,
        "slack": slack,
    }
    modulo = modulos[sistema]
    if MODO == "producao":
        return modulo.API(config_producao())
    return modulo.Demo()
