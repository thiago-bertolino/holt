"""Power BI: relatórios, consultas dos datasets e histórico de atualização.

É o adaptador de BI: a única parte do Holt que conhece o Power BI.
"""

import json
import os
import time

from ._comum import correcoes, dado_ficticio, http

BASE = "https://api.powerbi.com/v1.0/myorg"


class Demo:
    def relatorios(self):
        return dado_ficticio("powerbi", "relatorios.json")

    def historico_atualizacao(self):
        historico = {h["relatorio_id"]: h for h in dado_ficticio("powerbi", "historico_atualizacao.json")}
        historico.update(correcoes("historico_atualizacao"))
        return historico


class API:
    """Requer um token do Azure (app com acesso de leitura) em POWERBI_TOKEN."""

    def __init__(self, cfg):
        self.workspaces = cfg["powerbi"]["workspaces"]
        self.cabecalhos = {"Authorization": f"Bearer {os.environ['POWERBI_TOKEN']}"}
        self._relatorios = None

    def relatorios(self):
        """Usa as APIs de admin de scanner, que devolvem as consultas de cada dataset de até 100 workspaces por vez."""
        if self._relatorios is not None:
            return self._relatorios
        scan = http(
            "POST",
            f"{BASE}/admin/workspaces/getInfo?lineage=True&datasourceDetails=True&datasetExpressions=True",
            self.cabecalhos,
            {"workspaces": self.workspaces[:100]},
        )
        while (
            http("GET", f"{BASE}/admin/workspaces/scanStatus/{scan['id']}", self.cabecalhos).get("status")
            != "Succeeded"
        ):
            time.sleep(5)
        resultado = http("GET", f"{BASE}/admin/workspaces/scanResult/{scan['id']}", self.cabecalhos)
        relatorios = []
        for ws in resultado.get("workspaces", []):
            datasets = {d["id"]: d for d in ws.get("datasets", [])}
            for rel in ws.get("reports", []):
                ds = datasets.get(rel.get("datasetId"), {})
                consultas = [
                    fonte.get("expression", "")
                    for tabela in ds.get("tables", [])
                    for fonte in tabela.get("source", [])
                ]
                relatorios.append(
                    {
                        "id": rel["id"],
                        "nome": rel["name"],
                        "workspace": ws.get("name"),
                        "grupo": ws["id"],
                        "dataset": ds.get("id"),
                        "consultas": consultas,
                    }
                )
        self._relatorios = relatorios
        return relatorios

    def historico_atualizacao(self):
        historico = {}
        for rel in self.relatorios():
            if not rel["dataset"]:
                continue
            url = f"{BASE}/groups/{rel['grupo']}/datasets/{rel['dataset']}"
            agenda = http("GET", f"{url}/refreshSchedule", self.cabecalhos)
            if agenda.get("enabled") is False:
                historico[rel["id"]] = {
                    "relatorio_id": rel["id"],
                    "status": "Disabled",
                    "erro": {"codigo": "AgendamentoDesligado", "descricao": "Atualização agendada desligada"},
                }
                continue
            ultimas = http("GET", f"{url}/refreshes?$top=1", self.cabecalhos).get("value", [])
            if not ultimas:
                continue
            ultima = ultimas[0]
            registro = {
                "relatorio_id": rel["id"],
                "inicio": ultima.get("startTime"),
                "status": ultima.get("status"),
            }
            if ultima.get("serviceExceptionJson"):
                excecao = json.loads(ultima["serviceExceptionJson"])
                registro["erro"] = {
                    "codigo": excecao.get("errorCode", ""),
                    "descricao": ultima["serviceExceptionJson"],
                }
            historico[rel["id"]] = registro
        return historico
