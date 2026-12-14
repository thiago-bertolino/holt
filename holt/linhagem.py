"""Mapa de linhagem: relatório -> tabelas -> query -> tabelas de origem -> DAG -> origem no RDS.

Tudo é montado lendo os dois repositórios e as consultas dos relatórios do Power BI.
É um script comum, sem IA: roda rápido, sai sempre igual e não custa nada.
"""

import ast
import re

from . import fontes
from .colunas import mapear_colunas
from .config import ESTADO, REPO_DAGS, REPO_QUERIES

PADRAO_TABELA = re.compile(r'(?:FROM|JOIN)\s+(?:[\w"\-]+\.)?"?(dt[bsg]_\w+)', re.IGNORECASE)
PADRAO_IMPORT = re.compile(r"from\s+configs\.(\w+)\s+import\s+TASK_CONFIGS")


def tabelas_citadas(sql):
    return sorted(set(PADRAO_TABELA.findall(sql)))


def camada(tabela):
    return {"dtb": "bronze", "dts": "silver", "dtg": "gold"}.get(tabela[:3], "?")


def _ler_task_configs(arquivo):
    arvore = ast.parse(arquivo.read_text(encoding="utf-8"))
    for no in arvore.body:
        if isinstance(no, ast.Assign) and any(
            getattr(alvo, "id", "") == "TASK_CONFIGS" for alvo in no.targets
        ):
            return ast.literal_eval(no.value)
    return []


class Linhagem:
    def __init__(self):
        self.queries = {}
        self.colunas = {}
        self.dags = {}
        self.relatorios = {}
        self._mapear_queries()
        self._mapear_dags()
        self._mapear_relatorios()

    def _mapear_queries(self):
        for arquivo in sorted(REPO_QUERIES.rglob("*.sql")):
            nome = arquivo.stem
            tabela = nome[len("incremental_") :] if nome.startswith("incremental_") else nome
            caminho = arquivo.relative_to(REPO_QUERIES).as_posix()
            item = self.queries.setdefault(tabela, {"arquivos": [], "fontes": set()})
            item["arquivos"].append(caminho)
            sql = arquivo.read_text(encoding="utf-8")
            item["fontes"].update(t for t in tabelas_citadas(sql) if t != tabela)
            if nome == tabela:
                self.colunas[tabela] = mapear_colunas(sql)

    def _mapear_dags(self):
        for arquivo_dag in sorted((REPO_DAGS / "dags").glob("*.py")):
            achado = PADRAO_IMPORT.search(arquivo_dag.read_text(encoding="utf-8"))
            if not achado:
                continue
            arquivo_config = REPO_DAGS / "configs" / f"{achado.group(1)}.py"
            for task in _ler_task_configs(arquivo_config):
                self.dags[task["athena_table_name"]] = {
                    "dag": arquivo_dag.stem,
                    "task": task["task_id"],
                    "carga": task.get("carga", "?"),
                    "config": arquivo_config.relative_to(REPO_DAGS).as_posix(),
                    "origem": task.get("origem"),
                }

    def _mapear_relatorios(self):
        for relatorio in fontes.relatorios():
            tabelas = set()
            for sql in relatorio["consultas"]:
                tabelas.update(tabelas_citadas(sql))
            self.relatorios[relatorio["nome"]] = {**relatorio, "tabelas": sorted(tabelas)}

    def fontes_diretas(self, tabela):
        return sorted(self.queries.get(tabela, {}).get("fontes", set()))

    def ascendentes(self, tabela):
        """Todas as tabelas de que esta depende, direta ou indiretamente."""
        vistos, pilha = set(), list(self.fontes_diretas(tabela))
        while pilha:
            atual = pilha.pop()
            if atual not in vistos:
                vistos.add(atual)
                pilha.extend(self.fontes_diretas(atual))
        return vistos

    def tabelas_do_relatorio(self, nome_relatorio):
        """Tabelas usadas pelo relatório e toda a linhagem delas."""
        diretas = set(self.relatorios[nome_relatorio]["tabelas"])
        todas = set(diretas)
        for tabela in diretas:
            todas |= self.ascendentes(tabela)
        return todas

    def relatorios_afetados(self, tabela):
        """Relatórios que quebram se esta tabela parar."""
        return sorted(nome for nome in self.relatorios if tabela in self.tabelas_do_relatorio(nome))

    def arquivos_da_tabela(self, tabela):
        return self.queries.get(tabela, {}).get("arquivos", [])

    def sql_da_tabela(self, tabela):
        return "\n".join(
            (REPO_QUERIES / a).read_text(encoding="utf-8") for a in self.arquivos_da_tabela(tabela)
        )

    def arvore(self, tabela, nivel=0):
        """Linhagem em texto, da tabela pedida até a origem."""
        info = self.dags.get(tabela, {})
        recuo = "    " * nivel + ("└─ " if nivel else "")
        partes = [f"{recuo}{tabela} ({camada(tabela)})"]
        if self.arquivos_da_tabela(tabela):
            partes.append("query: " + ", ".join(self.arquivos_da_tabela(tabela)))
        if info:
            partes.append(f"DAG {info['dag']}, carga {info['carga']}")
        if info.get("origem"):
            partes.append(f"origem {info['origem']}")
        linhas = [" | ".join(partes)]
        for fonte in self.fontes_diretas(tabela):
            linhas.extend(self.arvore(fonte, nivel + 1))
        return linhas

    def linhagem_da_coluna(self, tabela, coluna, nivel=0):
        """De onde vem uma coluna, camada por camada, até a bronze."""
        recuo = "    " * nivel + ("└─ " if nivel else "")
        info = self.colunas.get(tabela, {}).get(coluna)
        if info is None:
            return [f"{recuo}{tabela}.{coluna} ({camada(tabela)})"]
        linhas = [f"{recuo}{tabela}.{coluna} ({camada(tabela)}) = {info['expressao']}"]
        for tabela_origem, coluna_origem in info["origens"]:
            linhas.extend(self.linhagem_da_coluna(tabela_origem, coluna_origem, nivel + 1))
        return linhas

    def salvar(self):
        mapa = {
            "relatorios": {nome: r["tabelas"] for nome, r in self.relatorios.items()},
            "tabelas": {
                tabela: {
                    "camada": camada(tabela),
                    "arquivos": self.arquivos_da_tabela(tabela),
                    "fontes": self.fontes_diretas(tabela),
                    "dag": self.dags.get(tabela),
                    "relatorios_afetados": self.relatorios_afetados(tabela),
                    "colunas": {
                        nome: {
                            "expressao": c["expressao"],
                            "origens": [f"{t}.{col}" for t, col in c["origens"]],
                        }
                        for nome, c in self.colunas.get(tabela, {}).items()
                    },
                }
                for tabela in sorted(set(self.queries) | set(self.dags))
            },
        }
        fontes.salvar_json(ESTADO / "mapa_linhagem.json", mapa)
        return mapa
