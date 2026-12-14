"""Linhagem de colunas: de onde vem cada campo de uma tabela.

Lê o SELECT da query principal de cada tabela e anota, para cada coluna de saída,
a expressão que a calcula e as colunas de origem. Funciona para SELECTs simples,
como os do repositório de queries. Subqueries e CTEs ficariam para uma próxima versão.
"""

import re

PALAVRAS_SQL = {
    "select",
    "distinct",
    "as",
    "case",
    "when",
    "then",
    "else",
    "end",
    "and",
    "or",
    "not",
    "null",
    "is",
    "in",
    "like",
    "between",
    "date",
    "interval",
    "varchar",
    "decimal",
    "integer",
    "bigint",
    "double",
    "true",
    "false",
    "from",
    "where",
    "over",
    "partition",
    "by",
    "order",
}


def _separar_por_virgula(texto):
    """Separa o SELECT nas vírgulas de fora dos parênteses."""
    partes, atual, nivel = [], "", 0
    for letra in texto:
        if letra == "(":
            nivel += 1
        elif letra == ")":
            nivel -= 1
        if letra == "," and nivel == 0:
            partes.append(atual.strip())
            atual = ""
        else:
            atual += letra
    if atual.strip():
        partes.append(atual.strip())
    return partes


def _apelidos(sql):
    """Apelido de cada tabela no FROM e nos JOINs. Ex.: 'p' -> 'dts_pedidos'."""
    apelidos = {}
    padrao = r'(?:FROM|JOIN)\s+(?:[\w"\-]+\.)?"?(dt[bsg]_\w+)"?(?:\s+(?:AS\s+)?(\w+))?'
    for tabela, apelido in re.findall(padrao, sql, re.IGNORECASE):
        apelidos[tabela] = tabela
        if apelido and apelido.lower() not in ("on", "where", "group", "join", "left", "inner", "right"):
            apelidos[apelido] = tabela
    return apelidos


def _colunas_da_expressao(expressao, apelidos):
    """Colunas de origem citadas numa expressão, como (tabela, coluna)."""
    sem_textos = re.sub(r"'[^']*'", "", expressao)
    origens = []
    for apelido, coluna in re.findall(r"\b(\w+)\.(\w+)\b", sem_textos):
        if apelido in apelidos:
            origens.append((apelidos[apelido], coluna))
    tabelas = sorted(set(apelidos.values()))
    if not origens and len(tabelas) == 1:
        for palavra in re.findall(r"\b([a-z_][a-z0-9_]*)\b(?!\s*\()", sem_textos, re.IGNORECASE):
            if palavra.lower() not in PALAVRAS_SQL:
                origens.append((tabelas[0], palavra))
    return sorted(set(origens))


def mapear_colunas(sql):
    """Para cada coluna de saída da query: a expressão e as colunas de origem."""
    sem_comentarios = re.sub(r"--[^\n]*", "", sql)
    achado = re.search(r"\bSELECT\b(.*?)\bFROM\b", sem_comentarios, re.IGNORECASE | re.DOTALL)
    if not achado:
        return {}
    apelidos = _apelidos(sem_comentarios)
    colunas = {}
    for item in _separar_por_virgula(achado.group(1)):
        com_apelido = re.match(r"(.*)\s+AS\s+(\w+)\s*$", item, re.IGNORECASE | re.DOTALL)
        if com_apelido:
            expressao, nome = com_apelido.group(1).strip(), com_apelido.group(2)
        else:
            expressao, nome = item, item.split(".")[-1]
        colunas[nome] = {
            "expressao": " ".join(expressao.split()),
            "origens": _colunas_da_expressao(expressao, apelidos),
        }
    return colunas
