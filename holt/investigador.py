"""Comando "investigar <número>": o diagnóstico completo de um incidente, para o analista.

Três modos, escolhidos pela variável de ambiente HOLT_INVESTIGADOR:
- offline: monta o dossiê e um diagnóstico por regras, sem IA. É o padrão sem chave de API.
- api: manda o dossiê para o Claude pela API (precisa de ANTHROPIC_API_KEY e do pacote anthropic).
- claude-code: chama o Claude Code em modo não interativo (claude -p) dentro dos repositórios,
  com os subagentes de dados_ficticios/.claude/agents. É o desenho da versão de produção.
"""

import json
import os
import shutil
import subprocess

from . import fontes, varredura
from .config import DADOS, MODELO_CLAUDE, REPO_QUERIES, data_br
from .linhagem import Linhagem

INSTRUCAO = """Você é o Holt, investigador de falhas em dados.
Recebe o dossiê de um incidente: relatórios afetados, linhagem, queries, log da DAG e PRs recentes.
Descubra a causa raiz e responda em português, para um analista de dados, com:
1. O que aconteceu, em duas ou três frases.
2. As evidências, citando o arquivo, a linha do log ou o PR.
3. Como corrigir, passo a passo, incluindo o reprocessamento necessário.
4. O grau de confiança (alto, médio ou baixo) e o que conferir se não for alto.
Não invente nada que não esteja no dossiê."""


def _incidente(numero):
    return next((i for i in varredura.incidentes_atuais() if i["id"] == numero), None)


def montar_dossie(inc):
    linhagem = Linhagem()
    causa = inc["causa_raiz"]
    dossie = {
        "incidente": {
            k: inc.get(k)
            for k in ("id", "tipo", "categoria", "causa_raiz", "coluna", "resumo", "erro", "data_max")
        },
        "relatorios_afetados": inc["relatorios"],
        "suspeitos": inc.get("suspeitos", []),
    }
    if causa.startswith("dt"):
        dossie["linhagem"] = linhagem.arvore(causa)
        dossie["queries"] = {
            a: (REPO_QUERIES / a).read_text(encoding="utf-8") for a in linhagem.arquivos_da_tabela(causa)
        }
        dossie["dag"] = linhagem.dags.get(causa)
        frescor = fontes.frescor_tabelas()
        afetadas = [causa] + [t for t in linhagem.queries if causa in linhagem.ascendentes(t)]
        dossie["frescor"] = {t: frescor.get(t) for t in afetadas}
    if inc.get("coluna"):
        tabelas = [causa] + [t for nome in inc["relatorios"] for t in linhagem.relatorios[nome]["tabelas"]]
        com_a_coluna = [t for t in tabelas if inc["coluna"] in linhagem.colunas.get(t, {})]
        if com_a_coluna:
            ponto_de_partida = com_a_coluna[-1]
            dossie["linhagem_coluna"] = linhagem.linhagem_da_coluna(ponto_de_partida, inc["coluna"])
    if inc.get("execucao"):
        dossie["execucao_dag"] = inc["execucao"]
    if inc.get("alertas_dq"):
        dossie["alertas_data_quality"] = inc["alertas_dq"]
    if inc["categoria"] == "variacao_indicador":
        dossie["historico_indicador"] = fontes.indicadores().get(f"{causa}.{inc['coluna']}")
    return dossie


def _diagnostico_por_regras(inc, dossie):
    linhas = [
        f"*Investigação do incidente {inc['id']}* ({varredura.ROTULOS[inc['tipo']]}, modo sem IA)",
        "",
        f"*O que aconteceu:* {inc['resumo']}",
        f"*Relatórios afetados:* {', '.join(inc['relatorios'])}",
    ]
    if inc.get("erro"):
        linhas.append(f"*Erro registrado no Power BI:* {inc['erro']}")
    if dossie.get("linhagem"):
        linhas += ["", "*Linhagem da causa raiz:*"] + [f"    {l}" for l in dossie["linhagem"]]
    if dossie.get("linhagem_coluna"):
        linhas += ["", f"*De onde vem a coluna {inc['coluna']}:*"] + [
            f"    {l}" for l in dossie["linhagem_coluna"]
        ]
    if dossie.get("frescor"):
        linhas += ["", "*Dado mais recente em cada tabela afetada:*"]
        linhas += [
            f"    {t}: {data_br(f['data_max'])}, {f['linhas_ultimo_dia']} linhas no último dia"
            for t, f in dossie["frescor"].items()
            if f
        ]
    if dossie.get("historico_indicador"):
        serie = dossie["historico_indicador"]
        linhas += [
            "",
            f"*Histórico de {inc['coluna']}:*",
            "    " + "  ".join(f"{data_br(d)[:5]}: {v:g}" for d, v in zip(serie["datas"], serie["valores"])),
        ]
    if inc.get("alertas_dq"):
        linhas += ["", "*Data quality:*"] + [
            f"    {a['tabela']}: {a['checagem']} falhou ({a['detalhe']})" for a in inc["alertas_dq"]
        ]
    if inc.get("execucao", {}) and inc["execucao"].get("log"):
        linhas += ["", "*Log da DAG:*"] + [f"    {l}" for l in inc["execucao"]["log"].splitlines()]
    if inc.get("suspeitos"):
        pr = inc["suspeitos"][0]
        linhas += [
            "",
            f"*Suspeito:* PR #{pr['numero']} em {pr['repo']}, de {pr['autor']}, mesclado em {data_br(pr['mesclado_em'])}",
            f"    {pr['titulo']}",
        ] + [f"    {l}" for l in pr["diff"].splitlines()]
        termo = inc.get("termo_log") or inc.get("coluna")
        if termo and termo in pr["diff"]:
            linhas.append(f"    O termo '{termo}' citado no problema aparece no diff deste PR.")
    linhas += ["", f"*Como corrigir:* {inc['acao_sugerida']}"]
    confianca = (
        "alta"
        if inc.get("suspeitos")
        and (inc.get("termo_log") or inc.get("coluna") or "") in inc["suspeitos"][0]["diff"]
        else "média"
    )
    if inc["categoria"] in ("credencial", "desativada_por_uso"):
        confianca = "alta"
    linhas.append(f"*Confiança:* {confianca}")
    return "\n".join(linhas)


def _via_api(dossie):
    import anthropic

    cliente = anthropic.Anthropic()
    resposta = cliente.messages.create(
        model=MODELO_CLAUDE,
        max_tokens=1500,
        system=INSTRUCAO,
        messages=[
            {
                "role": "user",
                "content": "Dossiê do incidente:\n" + json.dumps(dossie, ensure_ascii=False, indent=2),
            }
        ],
    )
    return "".join(bloco.text for bloco in resposta.content if bloco.type == "text")


def _via_claude_code(inc, dossie):
    pedido = (
        f"Use o subagente investigador-falha para investigar o incidente {inc['id']}. "
        "Os repositórios estão nas pastas consultas-lake e dags-lake. "
        "Dossiê inicial do Holt:\n" + json.dumps(dossie, ensure_ascii=False, indent=2)
    )
    resultado = subprocess.run(
        ["claude", "-p", pedido], cwd=DADOS, capture_output=True, text=True, timeout=900
    )
    return resultado.stdout.strip() or resultado.stderr.strip()


def investigar(numero):
    inc = _incidente(numero)
    if inc is None:
        return f"Não achei o incidente {numero} na lista atual. Mande 'lista' para ver os números."
    dossie = montar_dossie(inc)
    modo = os.environ.get("HOLT_INVESTIGADOR") or (
        "api" if os.environ.get("ANTHROPIC_API_KEY") else "offline"
    )
    try:
        if modo == "api":
            return f"*Investigação do incidente {numero}* (Claude, {MODELO_CLAUDE})\n\n" + _via_api(dossie)
        if modo == "claude-code" and shutil.which("claude"):
            return f"*Investigação do incidente {numero}* (Claude Code)\n\n" + _via_claude_code(inc, dossie)
    except Exception as erro:
        return (
            _diagnostico_por_regras(inc, dossie)
            + f"\n\n(Não consegui usar o modo {modo}: {erro}. Mostrei o diagnóstico por regras.)"
        )
    return _diagnostico_por_regras(inc, dossie)
