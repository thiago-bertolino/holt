"""Airflow: última execução de cada DAG e o log da task que falhou."""

import os
import urllib.parse

from ._comum import basic_auth, correcoes, dado_ficticio, http


class Demo:
    def execucoes(self, dags=None):
        ultimas = {}
        for execucao in dado_ficticio("airflow", "execucoes.json"):
            atual = ultimas.get(execucao["dag_id"])
            if atual is None or execucao["inicio"] > atual["inicio"]:
                ultimas[execucao["dag_id"]] = execucao
        ultimas.update(correcoes("execucoes"))
        return ultimas


class API:
    """API REST do Airflow 2 (/api/v1). No Airflow 3, o caminho muda para /api/v2.
    Usuário com papel de visualizador em AIRFLOW_USUARIO e AIRFLOW_SENHA."""

    def __init__(self, cfg):
        self.base = cfg["airflow"]["url"].rstrip("/") + "/api/v1"
        self.cabecalhos = {
            "Authorization": basic_auth(os.environ["AIRFLOW_USUARIO"], os.environ["AIRFLOW_SENHA"])
        }

    def execucoes(self, dags=None):
        ultimas = {}
        for dag in dags or []:
            runs = http(
                "GET", f"{self.base}/dags/{dag}/dagRuns?order_by=-execution_date&limit=1", self.cabecalhos
            )
            if not runs.get("dag_runs"):
                continue
            run = runs["dag_runs"][0]
            registro = {
                "dag_id": dag,
                "status": run["state"],
                "inicio": run.get("start_date"),
                "data": run.get("logical_date"),
            }
            if run["state"] == "failed":
                run_id = urllib.parse.quote(run["dag_run_id"], safe="")
                tasks = http("GET", f"{self.base}/dags/{dag}/dagRuns/{run_id}/taskInstances", self.cabecalhos)
                falhas = [t for t in tasks.get("task_instances", []) if t["state"] == "failed"]
                if falhas:
                    task = falhas[0]
                    registro["task_falha"] = task["task_id"]
                    registro["log"] = http(
                        "GET",
                        f"{self.base}/dags/{dag}/dagRuns/{run_id}/taskInstances/{task['task_id']}/logs/{task['try_number']}",
                        self.cabecalhos,
                        texto=True,
                    )[-4000:]
            ultimas[dag] = registro
        return ultimas
