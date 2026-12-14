"""Converse com o Holt pelo terminal. Rode com: py chat.py

Comandos:
  /usuario <nome>   troca quem está falando (analistas: thiago, dani)
  /varredura        roda a varredura e publica a lista
  /corrigir         simula o time corrigindo pagamentos e a credencial
  /zerar            volta o cenário ao início
  /sair             encerra
"""

import sys

from holt import simulacao, varredura
from holt.bot import HoltBot
from holt.config import ESTADO

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8")


def main():
    if not (ESTADO / "incidentes.json").exists():
        simulacao.zerar_estado()
        varredura.publicar_lista(varredura.executar_varredura()[0])
    bot = HoltBot()
    usuario = "carla.comercial"
    print(__doc__)
    print(f"Falando como {usuario}.")
    while True:
        try:
            texto = input(f"\n[{usuario}] ").strip()
        except (EOFError, KeyboardInterrupt):
            break
        if not texto:
            continue
        if texto == "/sair":
            break
        if texto.startswith("/usuario "):
            usuario = texto.split(maxsplit=1)[1]
            print(f"Agora falando como {usuario}.")
        elif texto == "/varredura":
            incidentes, normalizados = varredura.executar_varredura()
            for destino, aviso in bot.avisos_de_normalizacao(normalizados) + bot.avisos_de_cards():
                print(f"[Holt → {destino}] {aviso}")
            print(varredura.publicar_lista(incidentes))
        elif texto == "/corrigir":
            simulacao.corrigir_pagamentos_e_credencial()
            print("Correções aplicadas. Rode /varredura para o Holt perceber.")
        elif texto == "/zerar":
            simulacao.zerar_estado()
            varredura.publicar_lista(varredura.executar_varredura()[0])
            bot = HoltBot()
            print("Cenário reiniciado.")
        else:
            print(f"[Holt] {bot.responder(usuario, texto)}")


if __name__ == "__main__":
    main()
