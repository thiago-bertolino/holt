"""Varredura: roda a cada hora, sem IA.

1. Lê o histórico de atualização do Power BI e classifica cada falha.
2. Procura falhas silenciosas: tabelas atrasadas ou com nulos demais.
3. Agrupa tudo pela causa raiz: 40 relatórios quebrados por uma tabela viram um incidente só.
4. Sugere o PR suspeito, quando há.

A lista publicada no Slack é atualizada a cada 3 horas (publicar_lista).
"""

import datetime as dt
import re

from . import diagnostico as dg
from . import fontes
from .config import CANAL_ALERTAS, ESTADO, HOJE, data_br
from .linhagem import Linhagem

TIPOS = {
    "tipo_coluna": "falha_atualizacao",
    "coluna_ausente": "falha_atualizacao",
    "credencial": "falha_atualizacao",
    "gateway": "falha_atualizacao",
    "outro": "falha_atualizacao",
    "desativada_por_uso": "uso",
    "dado_atrasado": "falha_silenciosa",
    "excesso_nulos": "falha_silenciosa",
    "variacao_indicador": "falha_silenciosa",
    "alerta_dq": "falha_silenciosa",
}

ROTULOS = {
    "falha_atualizacao": "Falha de atualização",
    "falha_silenciosa": "Falha silenciosa",
    "uso": "Atualização desligada",
}


def _resumo_pr(pr):
    return {k: pr[k] for k in ("numero", "repo", "titulo", "autor", "mesclado_em", "diff")}


def _tabela_do_arquivo(linhagem, arquivo):
    return next((t for t, q in linhagem.queries.items() if arquivo in q["arquivos"]), None)


def _falhas_de_atualizacao(linhagem, historico, prs):
    incidentes = {}
    for nome, relatorio in linhagem.relatorios.items():
        registro = historico.get(relatorio["id"])
        if not registro or registro["status"] == "Completed":
            continue
        categoria, coluna = dg.classificar_erro(registro.get("erro", {}))
        erro = registro.get("erro", {}).get("descricao", "")
        suspeitos, causa = [], relatorio["dataset"]

        if categoria in ("tipo_coluna", "coluna_ausente") and coluna:
            tabelas = linhagem.tabelas_do_relatorio(nome)
            arquivos = [a for t in tabelas for a in linhagem.arquivos_da_tabela(t)]
            suspeitos = dg.prs_suspeitos(prs, arquivos, termo=coluna)
            com_coluna = [pr for pr in suspeitos if coluna in pr["diff"]]
            if com_coluna:
                causa = _tabela_do_arquivo(linhagem, com_coluna[0]["arquivos"][0])
            else:
                candidatas = {t for t in tabelas if coluna in linhagem.sql_da_tabela(t)}
                causa = dg.raizes(candidatas, linhagem)[0] if candidatas else causa
        elif categoria == "desativada_por_uso":
            causa = nome

        chave = f"{categoria}:{causa}"
        item = incidentes.setdefault(
            chave,
            {
                "chave": chave,
                "tipo": TIPOS[categoria],
                "categoria": categoria,
                "causa_raiz": causa,
                "coluna": coluna,
                "relatorios": [],
                "erro": erro,
                "suspeitos": [_resumo_pr(pr) for pr in suspeitos[:3]],
            },
        )
        item["relatorios"].append(nome)
    return list(incidentes.values())


def _arquivos_da_linhagem(linhagem, tabela):
    return [a for t in {tabela} | linhagem.ascendentes(tabela) for a in linhagem.arquivos_da_tabela(t)]


def _falhas_silenciosas(linhagem, frescor, execucoes, prs):
    incidentes = []
    atrasadas = {t for t, info in frescor.items() if dg.tabela_atrasada(info)}
    for raiz in dg.raizes(atrasadas, linhagem):
        info_dag = linhagem.dags.get(raiz, {})
        execucao = execucoes.get(info_dag.get("dag"), {})
        termo = dg.termo_do_log(execucao.get("log"))
        suspeitos = dg.prs_suspeitos(prs, linhagem.arquivos_da_tabela(raiz), termo=termo)
        incidentes.append(
            {
                "chave": f"dado_atrasado:{raiz}",
                "tipo": "falha_silenciosa",
                "categoria": "dado_atrasado",
                "causa_raiz": raiz,
                "data_max": frescor[raiz]["data_max"],
                "relatorios": linhagem.relatorios_afetados(raiz),
                "tabelas_afetadas": sorted(
                    t for t in atrasadas if t == raiz or raiz in linhagem.ascendentes(t)
                ),
                "dag": info_dag or None,
                "execucao": (
                    {k: execucao.get(k) for k in ("dag_id", "data", "status", "task_falha", "log")}
                    if execucao
                    else None
                ),
                "termo_log": termo,
                "suspeitos": [_resumo_pr(pr) for pr in suspeitos[:3]],
            }
        )
    for tabela, info in frescor.items():
        for coluna, taxa in dg.colunas_com_nulos(info):
            incidentes.append(
                {
                    "chave": f"excesso_nulos:{tabela}.{coluna}",
                    "tipo": "falha_silenciosa",
                    "categoria": "excesso_nulos",
                    "causa_raiz": tabela,
                    "coluna": coluna,
                    "taxa_nulos": taxa,
                    "relatorios": linhagem.relatorios_afetados(tabela),
                    "suspeitos": [
                        _resumo_pr(pr)
                        for pr in dg.prs_suspeitos(prs, linhagem.arquivos_da_tabela(tabela), termo=coluna)[:3]
                    ],
                }
            )
    return incidentes


def _variacoes_de_indicador(linhagem, indicadores, prs):
    incidentes = []
    for nome, serie in indicadores.items():
        achado = dg.variacao_fora_do_padrao(serie)
        if not achado:
            continue
        tabela, coluna = nome.split(".", 1)
        media, ultimo, variacao = achado
        suspeitos = dg.prs_suspeitos(prs, _arquivos_da_linhagem(linhagem, tabela), termo=coluna)
        incidentes.append(
            {
                "chave": f"variacao_indicador:{nome}",
                "tipo": "falha_silenciosa",
                "categoria": "variacao_indicador",
                "causa_raiz": tabela,
                "coluna": coluna,
                "media_7_dias": round(media, 2),
                "ultimo_valor": ultimo,
                "data_ultimo_valor": serie["datas"][-1],
                "variacao": None if variacao == float("inf") else round(variacao, 3),
                "relatorios": linhagem.relatorios_afetados(tabela),
                "suspeitos": [_resumo_pr(pr) for pr in suspeitos[:3]],
            }
        )
    return incidentes


def _anexar_data_quality(incidentes, alertas, linhagem):
    """Alertas do data quality entram como evidência do incidente da mesma tabela, ou viram incidente próprio."""
    sobra = []
    for alerta in alertas:
        donos = [
            i for i in incidentes if alerta["tabela"] in {i["causa_raiz"], *i.get("tabelas_afetadas", [])}
        ]
        for inc in donos:
            inc.setdefault("alertas_dq", []).append(alerta)
        if not donos:
            sobra.append(alerta)
    for alerta in sobra:
        incidentes.append(
            {
                "chave": f"alerta_dq:{alerta['tabela']}:{alerta['checagem']}",
                "tipo": "falha_silenciosa",
                "categoria": "alerta_dq",
                "causa_raiz": alerta["tabela"],
                "relatorios": linhagem.relatorios_afetados(alerta["tabela"]),
                "alertas_dq": [alerta],
                "suspeitos": [],
            }
        )
    return incidentes


def _resumo_e_acao(inc):
    pr = inc["suspeitos"][0] if inc.get("suspeitos") else None
    ref_pr = f"PR #{pr['numero']} ({pr['titulo']})" if pr else None
    cat, causa = inc["categoria"], inc["causa_raiz"]
    if cat == "tipo_coluna":
        resumo = (
            f"A coluna {inc['coluna']} mudou de tipo na {causa} e o Power BI não consegue converter o valor."
        )
        acao = (
            f"Revisar o {ref_pr}, voltar o tipo da coluna e reprocessar a {causa}."
            if pr
            else f"Ver o que mudou na coluna {inc['coluna']} da {causa}."
        )
    elif cat == "coluna_ausente":
        resumo = f"A coluna {inc['coluna']} não existe mais na {causa}."
        acao = (
            f"Revisar o {ref_pr} e ajustar a query ou o relatório."
            if pr
            else "Ver se a coluna foi renomeada ou removida."
        )
    elif cat == "credencial":
        dono = re.search(r"owner:\s*(.+?)\)?$", inc.get("erro", ""), re.IGNORECASE)
        resumo = f"A credencial do dataset {causa} deixou de valer." + (
            f" Dona da credencial: {dono.group(1)})." if dono else ""
        )
        acao = "Trocar a credencial por uma conta de serviço ativa e disparar a atualização do dataset."
    elif cat == "gateway":
        resumo = f"O gateway do dataset {causa} não respondeu."
        acao = "Verificar o gateway e disparar a atualização."
    elif cat == "desativada_por_uso":
        resumo = "A atualização automática foi desligada por falta de uso."
        acao = "Confirmar com o dono se o relatório ainda é usado. Se não for, aposentar."
    elif cat == "dado_atrasado":
        execucao = inc.get("execucao") or {}
        dag = (inc.get("dag") or {}).get("dag")
        if execucao.get("status") == "failed":
            falha = f" A DAG {dag} falhou na task {execucao.get('task_falha')}."
        elif execucao.get("data") and execucao["data"] < HOJE.isoformat():
            falha = f" A DAG {dag} não rodou hoje. A última execução foi em {data_br(execucao['data'])}."
        elif dag and not execucao:
            falha = f" Não há execução registrada da DAG {dag}."
        else:
            falha = ""
        resumo = f"A {causa} está sem dados novos desde {data_br(inc['data_max'])}.{falha}"
        proximo_dia = (dt.date.fromisoformat(inc["data_max"]) + dt.timedelta(days=1)).isoformat()
        acao = (
            f"Corrigir o {ref_pr} e reprocessar a DAG {dag} a partir de {data_br(proximo_dia)}."
            if pr
            else f"Ver por que a DAG {dag} não carregou e reprocessar a partir de {data_br(proximo_dia)}."
        )
    elif cat == "variacao_indicador":
        resumo = (
            f"O indicador {inc['coluna']} da {causa} foi de {inc['media_7_dias']:.1f} (média dos 7 dias anteriores) "
            f"para {inc['ultimo_valor']:.1f} em {data_br(inc['data_ultimo_valor'])}. O relatório atualizou sem erro."
        )
        acao = (
            f"Revisar o {ref_pr}, que mexeu no cálculo, e reprocessar a {causa}."
            if pr
            else f"Conferir o cálculo de {inc['coluna']} e as tabelas de origem."
        )
    elif cat == "alerta_dq":
        alerta = inc["alertas_dq"][0]
        resumo = f"O data quality acusou falha na {causa}: {alerta['checagem']} ({alerta['detalhe']})."
        acao = "Conferir a última carga da tabela e a checagem que falhou."
    elif cat == "excesso_nulos":
        resumo = f"A coluna {inc['coluna']} da {causa} veio com {inc['taxa_nulos']:.0%} de nulos."
        acao = "Conferir a origem da coluna e a última carga da tabela."
    else:
        resumo = f"Falha de atualização sem regra conhecida: {inc.get('erro', '')[:120]}"
        acao = "Investigar com o comando investigar."
    inc["resumo"], inc["acao_sugerida"] = resumo, acao
    return inc


def executar_varredura(agora=None):
    linhagem = Linhagem()
    linhagem.salvar()
    prs = fontes.prs_mesclados()
    incidentes = _falhas_de_atualizacao(linhagem, fontes.historico_atualizacao(), prs)
    dags = sorted({info["dag"] for info in linhagem.dags.values()})
    incidentes += _falhas_silenciosas(linhagem, fontes.frescor_tabelas(), fontes.execucoes_airflow(dags), prs)
    incidentes += _variacoes_de_indicador(linhagem, fontes.indicadores(), prs)
    incidentes = _anexar_data_quality(incidentes, fontes.alertas_data_quality(), linhagem)
    incidentes = [_resumo_e_acao(i) for i in incidentes]

    incidentes.sort(key=lambda i: (i["tipo"] == "uso", -len(i["relatorios"]), i["chave"]))

    ids = fontes.ler_json(ESTADO / "ids.json", {"proximo": 1, "por_chave": {}})
    for inc in incidentes:
        if inc["chave"] not in ids["por_chave"]:
            ids["por_chave"][inc["chave"]] = ids["proximo"]
            ids["proximo"] += 1
        inc["id"] = ids["por_chave"][inc["chave"]]
    fontes.salvar_json(ESTADO / "ids.json", ids)

    anterior = fontes.ler_json(ESTADO / "incidentes.json", {"incidentes": []})
    chaves_atuais = {i["chave"] for i in incidentes}
    normalizados = [i for i in anterior["incidentes"] if i["chave"] not in chaves_atuais]

    resultado = {
        "executada_em": (agora or dt.datetime.now()).isoformat(timespec="minutes"),
        "incidentes": incidentes,
    }
    fontes.salvar_json(ESTADO / "incidentes.json", resultado)
    return incidentes, normalizados


def incidentes_atuais():
    return fontes.ler_json(ESTADO / "incidentes.json", {"incidentes": []})["incidentes"]


def publicar_lista(incidentes):
    """Monta a mensagem do canal do time e guarda quais relatórios estão na lista."""
    por_relatorio = {}
    linhas = [f"*Holt* · lista de relatórios com problema ({CANAL_ALERTAS})"]
    if not incidentes:
        linhas.append("Nenhum problema encontrado. Todos os relatórios monitorados estão em dia.")
    for inc in incidentes:
        for nome in inc["relatorios"]:
            por_relatorio.setdefault(nome, inc["id"])
        relatorios = ", ".join(inc["relatorios"])
        linhas.append(f"{inc['id']}. [{ROTULOS[inc['tipo']]}] {relatorios}: {inc['resumo']}")
    if incidentes:
        linhas.append("Para o diagnóstico completo, use: investigar <número>")
    fontes.salvar_json(ESTADO / "lista_publicada.json", {"relatorios": por_relatorio})
    return "\n".join(linhas)


def relatorios_na_lista():
    return fontes.ler_json(ESTADO / "lista_publicada.json", {"relatorios": {}})["relatorios"]
