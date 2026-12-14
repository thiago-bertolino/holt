"""Jira: cards de investigação abertos pelo bot."""

import datetime as dt
import json
import os
import re
import urllib.parse

from ..config import ESTADO
from ._comum import basic_auth, http, ler_json, salvar_json

ARQUIVO_DEMO = ESTADO / "jira.json"


class Demo:
    def abrir_card(self, relatorio, descricao, usuario, contexto):
        cards = ler_json(ARQUIVO_DEMO, [])
        chave = f"HOLT-{101 + len(cards)}"
        cards.append(
            {
                "chave": chave,
                "titulo": f"Investigar relatório {relatorio}",
                "relatorio": relatorio,
                "descricao_usuario": descricao,
                "aberto_por": usuario,
                "aberto_em": dt.datetime.now().isoformat(timespec="minutes"),
                "contexto": contexto,
                "status": "A fazer",
            }
        )
        salvar_json(ARQUIVO_DEMO, cards)
        return chave

    def cards(self):
        return ler_json(ARQUIVO_DEMO, [])

    def cards_concluidos(self):
        """Cards abertos pelo Holt que o time já concluiu: (chave, relatório, quem abriu)."""
        return [
            (c["chave"], c["relatorio"], c["aberto_por"]) for c in self.cards() if c["status"] == "Concluído"
        ]

    def concluir(self, chave):
        cards = self.cards()
        for card in cards:
            if card["chave"] == chave:
                card["status"] = "Concluído"
        salvar_json(ARQUIVO_DEMO, cards)


class API:
    """API REST do Jira. E-mail e token de API em JIRA_EMAIL e JIRA_TOKEN."""

    def __init__(self, cfg):
        self.url = cfg["jira"]["url"].rstrip("/")
        self.projeto = cfg["jira"]["projeto"]
        self.cabecalhos = {"Authorization": basic_auth(os.environ["JIRA_EMAIL"], os.environ["JIRA_TOKEN"])}

    def abrir_card(self, relatorio, descricao, usuario, contexto):
        corpo = {
            "fields": {
                "project": {"key": self.projeto},
                "issuetype": {"name": "Task"},
                "summary": f"[Holt] Investigar relatório {relatorio}",
                "description": f"Relatado por {usuario} no Slack:\n{descricao}\n\nContexto do Holt:\n{json.dumps(contexto, ensure_ascii=False, indent=2)}",
                "labels": ["holt"],
            }
        }
        return http("POST", f"{self.url}/rest/api/2/issue", self.cabecalhos, corpo)["key"]

    def cards_concluidos(self):
        jql = f"project = {self.projeto} AND labels = holt AND statusCategory = Done AND updated >= -1d"
        busca = http(
            "GET",
            f"{self.url}/rest/api/2/search?jql={urllib.parse.quote(jql)}&fields=summary,description",
            self.cabecalhos,
        )
        concluidos = []
        for issue in busca.get("issues", []):
            resumo = issue["fields"]["summary"]
            autor = re.match(r"Relatado por (\S+) no Slack", issue["fields"].get("description") or "")
            relatorio = resumo.replace("[Holt] Investigar relatório ", "")
            if autor:
                concluidos.append((issue["key"], relatorio, autor.group(1)))
        return concluidos
