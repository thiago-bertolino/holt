"""Slack: mensagens que o Holt envia por conta própria (lista no canal e avisos de normalização).

As mensagens que o Holt recebe chegam pelo app do Slack (ver slack_app.py na raiz).
"""

import datetime as dt
import os

from ..config import ESTADO
from ._comum import http, ler_json, salvar_json

ARQUIVO_DEMO = ESTADO / "slack.json"


class Demo:
    def postar(self, destino, texto):
        enviadas = ler_json(ARQUIVO_DEMO, [])
        enviadas.append(
            {"destino": destino, "texto": texto, "em": dt.datetime.now().isoformat(timespec="minutes")}
        )
        salvar_json(ARQUIVO_DEMO, enviadas)


class API:
    """Token do bot (xoxb-...) em SLACK_BOT_TOKEN."""

    def __init__(self, cfg):
        self.cabecalhos = {"Authorization": f"Bearer {os.environ['SLACK_BOT_TOKEN']}"}

    def postar(self, destino, texto):
        resposta = http(
            "POST",
            "https://slack.com/api/chat.postMessage",
            self.cabecalhos,
            {"channel": destino, "text": texto},
        )
        if not resposta.get("ok"):
            raise RuntimeError(f"Slack recusou a mensagem: {resposta.get('error')}")
