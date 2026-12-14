"""App do Slack do Holt em produção (não roda na demo).

Recebe mensagens diretas e menções e responde com o HoltBot.
Requer: pip install slack_bolt, e as variáveis SLACK_BOT_TOKEN e SLACK_APP_TOKEN (Socket Mode).
"""

import os

from slack_bolt import App
from slack_bolt.adapter.socket_mode import SocketModeHandler

from holt.bot import HoltBot

app = App(token=os.environ["SLACK_BOT_TOKEN"])
bot = HoltBot()


def _usuario(client, user_id):
    perfil = client.users_info(user=user_id)["user"]
    return perfil.get("name", user_id)


@app.event("message")
def mensagem_direta(event, say, client):
    if event.get("channel_type") == "im" and not event.get("bot_id"):
        say(bot.responder(_usuario(client, event["user"]), event.get("text", "")))


@app.event("app_mention")
def mencao(event, say, client):
    texto = event.get("text", "").split(">", 1)[-1].strip()
    say(text=bot.responder(_usuario(client, event["user"]), texto), thread_ts=event.get("ts"))


if __name__ == "__main__":
    SocketModeHandler(app, os.environ["SLACK_APP_TOKEN"]).start()
