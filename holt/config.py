"""Configurações do Holt. Na demo, a data é fixa para o cenário fictício ser sempre o mesmo."""

import datetime as dt
import json
import os
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
DADOS = RAIZ / "dados_ficticios"
ESTADO = Path(os.environ.get("HOLT_ESTADO", RAIZ / "estado"))

# demo: tudo vem de dados_ficticios/. producao: cada fonte é chamada pela API real
# (ver config_producao.exemplo.json e docs/integracoes-reais.md).
MODO = os.environ.get("HOLT_MODO", "demo")


def config_producao():
    caminho = os.environ.get("HOLT_CONFIG", str(RAIZ / "config_producao.json"))
    return json.loads(Path(caminho).read_text(encoding="utf-8"))


if MODO == "producao":
    _cfg = config_producao()
    REPO_QUERIES = Path(_cfg["repositorios"]["consultas-lake"]["clone_local"])
    REPO_DAGS = Path(_cfg["repositorios"]["dags-lake"]["clone_local"])
else:
    REPO_QUERIES = DADOS / "consultas-lake"
    REPO_DAGS = DADOS / "dags-lake"

HOJE = dt.date(2026, 12, 14) if MODO == "demo" else dt.date.today()

# Uma tabela está atrasada quando o dado mais recente é anterior a ontem.
DIAS_TOLERANCIA = 1
# PRs mesclados nos últimos N dias entram como suspeitos.
DIAS_PR_SUSPEITO = 3
# Coluna com mais nulos que isso no último dia vira alerta de falha silenciosa.
LIMITE_NULOS = 0.2
# Indicador que se afasta mais que isso da média dos 7 dias anteriores vira alerta.
LIMITE_VARIACAO = 0.5

CANAL_ALERTAS = "#dados-alertas"
ANALISTAS = {"thiago", "dani"}

MODELO_CLAUDE = os.environ.get("HOLT_MODELO", "claude-sonnet-5-5")


def data_br(texto_iso):
    """2026-12-13 ou 2026-12-13T16:05:00 -> 13/12/2026 ou 13/12/2026 16:05"""
    data, _, hora = texto_iso.partition("T")
    ano, mes, dia = data.split("-")
    return f"{dia}/{mes}/{ano}" + (f" {hora[:5]}" if hora else "")
