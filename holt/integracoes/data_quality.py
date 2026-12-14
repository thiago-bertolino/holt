"""Data quality: resultados das checagens que o time já roda. Entram como primeira pista."""

from ._comum import correcoes, dado_ficticio


class Demo:
    def alertas(self):
        corrigidas = correcoes("data_quality")
        return [
            r
            for r in dado_ficticio("data_quality", "resultados.json")
            if r["status"] != "ok" and corrigidas.get(f"{r['tabela']}:{r['checagem']}") != "ok"
        ]


class API:
    """Lê a tabela de resultados do data quality pelo mesmo usuário só de leitura do Trino."""

    def __init__(self, cfg):
        from .lake import API as Lake

        self.lake = Lake(cfg)
        self.tabela = cfg["data_quality"]["tabela_resultados"]

    def alertas(self):
        linhas = self.lake._consultar(
            f"SELECT tabela, checagem, status, detalhe, executada_em FROM {self.tabela} "
            "WHERE status <> 'ok' AND executada_em >= current_timestamp - INTERVAL '1' DAY"
        )
        return [
            dict(zip(("tabela", "checagem", "status", "detalhe", "executada_em"), (*l[:4], str(l[4]))))
            for l in linhas
        ]
