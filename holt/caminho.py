"""Caminho do dado: do relatório até a origem, mostrando em que ponto o problema começa.

Exemplo de saída:

    RELATÓRIO  Vendas Diárias (+3)       ✗ atualizou, mas com dado velho
        ▲
    GOLD       dtg_vendas_diarias        ✗ dados até 12/12
               gold/dtg_vendas_diarias.sql · DAG BI-VENDAS
        ▲
    SILVER     dts_pagamentos            ✗ dados até 12/12   ◀ O PROBLEMA COMEÇA AQUI
               silver/dts_pagamentos.sql · DAG BI-VENDAS, task falhou
        ▲
    BRONZE     dtb_pagamentos            ✓ dados até 13/12
               ingestão DI-RDS-1 · origem rds-vendas.pagamentos
"""

from . import diagnostico as dg
from .config import data_br
from .linhagem import camada

LARGURA_NOME = 26


def _trecho_ate_a_causa(linhagem, tabela, causa):
    """Tabelas entre a tabela do relatório e a causa raiz, de cima para baixo."""
    if tabela == causa:
        return [causa]
    for fonte in linhagem.fontes_diretas(tabela):
        if fonte == causa or causa in linhagem.ascendentes(fonte):
            return [tabela] + _trecho_ate_a_causa(linhagem, fonte, causa)
    return []


def _situacao(tabela, inc, frescor, acima_da_causa=()):
    info = frescor.get(tabela)
    if inc["categoria"] in ("tipo_coluna", "coluna_ausente"):
        if tabela == inc["causa_raiz"]:
            return f"✗ {inc['coluna']} mudou nesta query"
        if inc["causa_raiz"] in acima_da_causa:
            return f"→ só repassa {inc['coluna']}"
    if inc["categoria"] == "variacao_indicador" and tabela == inc["causa_raiz"]:
        return f"✗ {inc['coluna']} fora do padrão"
    if not info:
        return ""
    data = data_br(info["data_max"])[:5]
    return f"✗ dados até {data}" if dg.tabela_atrasada(info) else f"✓ dados até {data}"


def _detalhe(tabela, linhagem, inc):
    arquivos = linhagem.arquivos_da_tabela(tabela)
    dag = linhagem.dags.get(tabela, {})
    partes = []
    if arquivos:
        principal = next((a for a in arquivos if "incremental_" not in a), arquivos[0])
        partes.append(principal + (" + incremental" if len(arquivos) > 1 else ""))
    if dag.get("origem"):
        partes.append(f"ingestão {dag['dag']} · origem {dag['origem']}")
    elif dag:
        execucao = inc.get("execucao") or {}
        falhou = tabela == execucao.get("task_falha") and execucao.get("status") == "failed"
        partes.append(f"DAG {dag['dag']}" + (", task falhou" if falhou else ""))
    return " · ".join(partes)


def _linha(rotulo, nome, situacao, marcador=""):
    return f"{rotulo:<10} {nome:<{LARGURA_NOME}} {situacao}{'   ◀ ' + marcador if marcador else ''}".rstrip()


def montar(inc, linhagem, frescor):
    causa = inc["causa_raiz"]
    if not causa.startswith("dt") or not inc["relatorios"]:
        return []
    relatorio, trecho = None, [causa]
    for nome in inc["relatorios"]:
        for tabela in linhagem.relatorios[nome]["tabelas"]:
            candidato = _trecho_ate_a_causa(linhagem, tabela, causa)
            if relatorio is None or len(candidato) > len(trecho):
                relatorio, trecho = nome, candidato or [causa]

    outros = len(inc["relatorios"]) - 1
    nome_relatorio = relatorio + (f" (+{outros})" if outros else "")
    if inc["tipo"] == "falha_atualizacao":
        situacao_relatorio = "✗ atualização falhou"
    elif inc["categoria"] == "dado_atrasado":
        situacao_relatorio = "✗ atualizou, mas com dado velho"
    else:
        situacao_relatorio = "✗ atualizou, mas com dado errado"

    linhas = [_linha("RELATÓRIO", nome_relatorio, situacao_relatorio)]
    for tabela in trecho:
        marcador = "O PROBLEMA COMEÇA AQUI" if tabela == causa else ""
        linhas += [
            "    ▲",
            _linha(
                camada(tabela).upper(),
                tabela,
                _situacao(tabela, inc, frescor, linhagem.ascendentes(tabela)),
                marcador,
            ),
            " " * 11 + _detalhe(tabela, linhagem, inc),
        ]
    for fonte in linhagem.fontes_diretas(causa):
        linhas += [
            "    ▲",
            _linha(camada(fonte).upper(), fonte, _situacao(fonte, inc, frescor)),
            " " * 11 + _detalhe(fonte, linhagem, inc),
        ]
    return linhas


def explicar(inc, linhagem, frescor):
    """Uma frase lendo o caminho de baixo para cima."""
    causa = inc["causa_raiz"]
    if inc["categoria"] == "dado_atrasado":
        fontes_ok = [
            f for f in linhagem.fontes_diretas(causa) if f in frescor and not dg.tabela_atrasada(frescor[f])
        ]
        base = f"a {', '.join(fontes_ok)} está em dia, mas " if fontes_ok else ""
        return (
            f"Lendo de baixo para cima: {base}a {causa} parou em {data_br(inc['data_max'])}, "
            "e tudo o que depende dela ficou sem dados novos."
        )
    if inc["categoria"] in ("tipo_coluna", "coluna_ausente"):
        return (
            f"A query da {causa} mudou a coluna {inc['coluna']}. As camadas acima só repassam a coluna, "
            "e o erro aparece no Power BI."
        )
    if inc["categoria"] == "variacao_indicador":
        return f"O cálculo de {inc['coluna']} fica na {causa}. Tudo abaixo dela está em dia."
    return f"O problema começa na {causa}. Tudo o que depende dela é afetado."
