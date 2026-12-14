"""Regras de diagnóstico, sem IA.

Falha de atualização: o log do Power BI traz o erro, e as regras classificam o motivo.
Falha silenciosa: o Power BI atualizou, mas a tabela está atrasada ou com nulos demais.
"""

import datetime as dt
import re

from .config import DIAS_PR_SUSPEITO, DIAS_TOLERANCIA, HOJE, LIMITE_NULOS, LIMITE_VARIACAO

REGRAS_ERRO = [
    ("desativada_por_uso", r"RefreshDisabledDueToInactivity|AgendamentoDesligado|hasn't been used"),
    ("credencial", r"InvalidConnectionCredentials|credentials? (provided )?.*invalid|credential"),
    ("gateway", r"GatewayNotReachable|gateway .*(offline|unreachable)"),
    ("tipo_coluna", r"DataFormat\.Error|couldn't convert|type mismatch"),
    ("coluna_ausente", r"column .*(wasn't found|was not found|not found)"),
]

PADRAO_COLUNA = re.compile(r"Column:\s*(\w+)|column '(\w+)'", re.IGNORECASE)
PADRAO_TERMO_LOG = re.compile(r"KeyError: '(\w+)'|column '(\w+)'", re.IGNORECASE)


def classificar_erro(erro):
    """Devolve a categoria do erro de atualização e a coluna citada, se houver."""
    texto = f"{erro.get('codigo', '')} {erro.get('descricao', '')}"
    categoria = next(
        (nome for nome, padrao in REGRAS_ERRO if re.search(padrao, texto, re.IGNORECASE)), "outro"
    )
    achado = PADRAO_COLUNA.search(texto)
    coluna = next((g for g in achado.groups() if g), None) if achado else None
    return categoria, coluna


def termo_do_log(log):
    """Extrai do log da DAG o termo que ajuda a achar o PR culpado (ex.: um placeholder com erro)."""
    achado = PADRAO_TERMO_LOG.search(log or "")
    return next((g for g in achado.groups() if g), None) if achado else None


def tabela_atrasada(info):
    data_max = dt.date.fromisoformat(info["data_max"])
    return data_max < HOJE - dt.timedelta(days=DIAS_TOLERANCIA) or info.get("linhas_ultimo_dia", 1) == 0


def colunas_com_nulos(info):
    return [(coluna, taxa) for coluna, taxa in info.get("taxa_nulos", {}).items() if taxa > LIMITE_NULOS]


def raizes(tabelas_problema, linhagem):
    """Das tabelas com problema, as que não dependem de outra com problema: é ali que o problema começou."""
    return sorted(t for t in tabelas_problema if not (linhagem.ascendentes(t) & tabelas_problema))


def prs_suspeitos(prs, arquivos, termo=None):
    """PRs recentes que mexeram nos arquivos da linhagem. Os que citam o termo no diff vêm primeiro."""
    limite = dt.datetime.combine(HOJE - dt.timedelta(days=DIAS_PR_SUSPEITO), dt.time())
    candidatos = [
        pr
        for pr in prs
        if pr["repo"] == "consultas-lake"
        and dt.datetime.fromisoformat(pr["mesclado_em"]) >= limite
        and set(pr["arquivos"]) & set(arquivos)
    ]
    candidatos.sort(key=lambda pr: pr["mesclado_em"], reverse=True)
    candidatos.sort(key=lambda pr: not (termo and termo in pr["diff"]))
    return candidatos


def variacao_fora_do_padrao(serie):
    """Compara o último valor com a média dos 7 dias anteriores. Devolve (média, último, variação) ou None."""
    valores = serie["valores"]
    if len(valores) < 8:
        return None
    media = sum(valores[-8:-1]) / 7
    ultimo = valores[-1]
    if media == 0:
        return (media, ultimo, float("inf")) if ultimo else None
    variacao = (ultimo - media) / abs(media)
    return (media, ultimo, variacao) if abs(variacao) > LIMITE_VARIACAO else None
