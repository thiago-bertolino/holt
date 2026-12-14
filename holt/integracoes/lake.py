"""Lake (Trino): frescor, nulos e histórico dos indicadores das tabelas monitoradas."""

import os

from ._comum import correcoes, dado_ficticio


class Demo:
    def frescor(self):
        frescor = {
            k: v for k, v in dado_ficticio("lake", "frescor_tabelas.json").items() if not k.startswith("_")
        }
        frescor.update(correcoes("frescor"))
        return frescor

    def indicadores(self):
        indicadores = {
            k: v for k, v in dado_ficticio("lake", "indicadores.json").items() if not k.startswith("_")
        }
        indicadores.update(correcoes("indicadores"))
        return indicadores


class API:
    """Consultas no Trino com um usuário só de leitura (pacote opcional: pip install trino)."""

    def __init__(self, cfg):
        import trino

        lake = cfg["trino"]
        self.tabelas = cfg["tabelas_monitoradas"]
        self.indicadores_cfg = cfg["indicadores_monitorados"]
        self.conexao = trino.dbapi.connect(
            host=lake["host"],
            port=lake.get("porta", 443),
            user=os.environ["TRINO_USUARIO"],
            catalog=lake["catalogo"],
            http_scheme="https",
            auth=trino.auth.BasicAuthentication(os.environ["TRINO_USUARIO"], os.environ["TRINO_SENHA"]),
        )

    def _consultar(self, sql):
        cursor = self.conexao.cursor()
        cursor.execute(sql)
        return cursor.fetchall()

    def frescor(self):
        resultado = {}
        for item in self.tabelas:
            tabela, coluna = f"{item['schema']}.{item['tabela']}", item["coluna_data"]
            data_max = self._consultar(f"SELECT max({coluna}) FROM {tabela}")[0][0]
            taxas = {}
            linhas = 0
            if data_max is not None:
                nulos = ", ".join(
                    f"avg(CASE WHEN {c} IS NULL THEN 1.0 ELSE 0 END)" for c in item.get("colunas_nulos", [])
                )
                linha = self._consultar(
                    f"SELECT count(*){', ' + nulos if nulos else ''} FROM {tabela} WHERE {coluna} = DATE '{data_max}'"
                )[0]
                linhas = linha[0]
                taxas = {c: float(v or 0) for c, v in zip(item.get("colunas_nulos", []), linha[1:])}
            resultado[item["tabela"]] = {
                "data_max": str(data_max or "1900-01-01"),
                "linhas_ultimo_dia": linhas,
                "taxa_nulos": taxas,
            }
        return resultado

    def indicadores(self):
        resultado = {}
        for item in self.indicadores_cfg:
            linhas = self._consultar(item["sql_ultimos_8_dias"])
            resultado[item["nome"]] = {
                "datas": [str(d) for d, _ in linhas],
                "valores": [float(v or 0) for _, v in linhas],
            }
        return resultado
