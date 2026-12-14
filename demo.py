"""Demo do Holt com dados fictícios. Rode com: py demo.py

Mostra um dia de trabalho do bot: varredura, lista no canal do time, atendimento a usuários,
abertura de card, investigação pelo analista e aviso de normalização.
"""

import sys
import textwrap

from holt import fontes, simulacao, varredura
from holt.config import CANAL_ALERTAS
from holt.bot import HoltBot

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8")


def titulo(texto):
    print("\n" + "=" * 78 + f"\n{texto}\n" + "=" * 78)


def conversa(bot, usuario, mensagem):
    print(f"\n[{usuario}] {mensagem}")
    resposta = bot.responder(usuario, mensagem)
    print(textwrap.indent(f"[Holt] {resposta}", "  "))


def main():
    simulacao.zerar_estado()

    titulo("08:00 · Varredura de hora em hora (sem IA)")
    incidentes, _ = varredura.executar_varredura()
    afetados = sum(len(i["relatorios"]) for i in incidentes)
    print(f"{len(incidentes)} incidentes encontrados, {afetados} relatórios afetados.")
    print("Mapa de linhagem salvo em estado/mapa_linhagem.json")

    titulo("09:00 · Publicação da lista no canal do time (a cada 3 horas)")
    lista = varredura.publicar_lista(incidentes)
    fontes.postar_slack(CANAL_ALERTAS, lista)
    print(lista)

    bot = HoltBot()

    titulo("09:20 · Usuária do comercial pergunta sobre um relatório que já está na lista")
    conversa(bot, "carla.comercial", "oi, o Vendas Diárias está sem os dados de ontem")

    titulo("09:21 · Nome de relatório que não existe: o Holt avisa e mostra a lista")
    conversa(bot, "carla.comercial", "holt, o BI PEX Aéreo está sem nenhum dado de hoje")
    conversa(bot, "carla.comercial", "relatorios comercial")

    titulo("09:22 · Pergunta fora do escopo: resposta padrão, sem gastar IA")
    conversa(bot, "carla.comercial", "e o GMV de ontem está correto?")

    titulo("10:05 · Relatório fora da lista: o Holt coleta detalhes e abre um card")
    conversa(bot, "bruno.operacoes", "o Pedidos por Canal está estranho hoje")
    conversa(
        bot,
        "bruno.operacoes",
        "o canal app sumiu desde ontem, exemplo: pedido 88123 foi pelo app e não aparece",
    )

    titulo("10:10 · O analista pede o diagnóstico completo do incidente 1")
    conversa(bot, "thiago", "investigar 1")

    titulo("11:00 · O time corrige: PR do placeholder, DAG reprocessada, credencial trocada e card concluído")
    simulacao.corrigir_pagamentos_e_credencial()
    simulacao.concluir_card("HOLT-101")
    print("Correções aplicadas no cenário fictício. O card HOLT-101 também foi concluído.")

    titulo("11:00 · Nova varredura: o Holt percebe o que normalizou e avisa quem perguntou")
    incidentes, normalizados = varredura.executar_varredura()
    for inc in normalizados:
        print(f"Normalizado: incidente {inc['id']} ({', '.join(inc['relatorios'])})")
    for usuario, aviso in bot.avisos_de_normalizacao(normalizados) + bot.avisos_de_cards():
        fontes.postar_slack(usuario, aviso)
        print(f"\n[Holt → {usuario}] {aviso}")

    titulo("12:00 · Lista atualizada no canal")
    lista = varredura.publicar_lista(incidentes)
    fontes.postar_slack(CANAL_ALERTAS, lista)
    print(lista)

    titulo("Registros da demo")
    print("Mensagens enviadas ao Slack: estado/slack.json")
    print("Cards abertos no Jira: estado/jira.json")
    print("Incidentes da última varredura: estado/incidentes.json")


if __name__ == "__main__":
    main()
