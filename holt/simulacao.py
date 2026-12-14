"""Só para a demo: simula o time corrigindo os problemas, para mostrar o Holt avisando quem perguntou."""

import shutil

from . import fontes
from .config import ESTADO


def zerar_estado():
    shutil.rmtree(ESTADO, ignore_errors=True)
    ESTADO.mkdir(parents=True)


def corrigir_pagamentos_e_credencial():
    """PR de correção do placeholder mesclado, DAG reprocessada (data quality volta a passar) e credencial trocada."""
    correcoes = fontes.ler_json(ESTADO / "correcoes.json", {})
    correcoes.setdefault("execucoes", {})["BI-VENDAS"] = {
        "dag_id": "BI-VENDAS",
        "data": "2026-12-14",
        "status": "success",
        "inicio": "2026-12-14T10:30:00",
    }
    frescor = correcoes.setdefault("frescor", {})
    for tabela, linhas in (
        ("dts_pagamentos", 17955),
        ("dtg_vendas_diarias", 1240),
        ("dtg_kpis_comercial", 1),
    ):
        frescor[tabela] = {"data_max": "2026-12-13", "linhas_ultimo_dia": linhas, "taxa_nulos": {}}
    correcoes.setdefault("historico_atualizacao", {})["rpt-07"] = {
        "relatorio_id": "rpt-07",
        "inicio": "2026-12-14T10:45:00",
        "status": "Completed",
    }
    correcoes.setdefault("data_quality", {})["dts_pagamentos:contagem silver x bronze"] = "ok"
    fontes.salvar_json(ESTADO / "correcoes.json", correcoes)


def concluir_card(chave):
    """O time conclui um card de investigação aberto pelo Holt."""
    from .integracoes import obter

    obter("jira").concluir(chave)
