"""Funções compartilhadas pelas integrações: leitura dos dados fictícios e chamadas HTTP."""

import base64
import json
import urllib.request

from ..config import DADOS, ESTADO


def ler_json(caminho, padrao=None):
    if not caminho.exists():
        return padrao
    return json.loads(caminho.read_text(encoding="utf-8"))


def salvar_json(caminho, dados):
    caminho.parent.mkdir(parents=True, exist_ok=True)
    caminho.write_text(json.dumps(dados, ensure_ascii=False, indent=2), encoding="utf-8")


def dado_ficticio(*partes):
    return ler_json(DADOS.joinpath(*partes))


def correcoes(secao):
    """Só na demo: correções simuladas que sobrescrevem os dados fictícios."""
    return ler_json(ESTADO / "correcoes.json", {}).get(secao, {})


def basic_auth(usuario, senha):
    return "Basic " + base64.b64encode(f"{usuario}:{senha}".encode()).decode()


def http(metodo, url, cabecalhos=None, corpo=None, texto=False, timeout=60):
    """Chamada HTTP só com a biblioteca padrão. Devolve JSON, ou texto se texto=True."""
    dados = json.dumps(corpo).encode() if corpo is not None else None
    pedido = urllib.request.Request(
        url,
        data=dados,
        method=metodo,
        headers={
            "Content-Type": "application/json",
            "Accept": "text/plain" if texto else "application/json",
            **(cabecalhos or {}),
        },
    )
    with urllib.request.urlopen(pedido, timeout=timeout) as resposta:
        conteudo = resposta.read().decode("utf-8")
    if texto:
        return conteudo
    return json.loads(conteudo) if conteudo else {}
