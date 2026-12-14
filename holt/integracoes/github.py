"""GitHub: PRs mesclados recentemente nos repositórios de queries e de DAGs, com o diff."""

import datetime as dt
import os

from ..config import DIAS_PR_SUSPEITO, HOJE
from ._comum import dado_ficticio, http

BASE = "https://api.github.com"


class Demo:
    def prs_mesclados(self):
        return dado_ficticio("github", "prs.json")


class API:
    """Token de leitura nos dois repositórios em GITHUB_TOKEN."""

    def __init__(self, cfg):
        self.repos = {nome: r["github"] for nome, r in cfg["repositorios"].items()}
        self.cabecalhos = {
            "Authorization": f"Bearer {os.environ['GITHUB_TOKEN']}",
            "Accept": "application/vnd.github+json",
        }

    def prs_mesclados(self):
        limite = (HOJE - dt.timedelta(days=DIAS_PR_SUSPEITO)).isoformat()
        prs = []
        for nome, completo in self.repos.items():
            lista = http(
                "GET",
                f"{BASE}/repos/{completo}/pulls?state=closed&sort=updated&direction=desc&per_page=50",
                self.cabecalhos,
            )
            for pr in lista:
                if not pr.get("merged_at") or pr["merged_at"][:10] < limite:
                    continue
                arquivos = http(
                    "GET", f"{BASE}/repos/{completo}/pulls/{pr['number']}/files?per_page=100", self.cabecalhos
                )
                prs.append(
                    {
                        "numero": pr["number"],
                        "repo": nome,
                        "titulo": pr["title"],
                        "autor": pr["user"]["login"],
                        "mesclado_em": pr["merged_at"].rstrip("Z"),
                        "arquivos": [a["filename"] for a in arquivos],
                        "diff": "\n".join(a.get("patch", "") for a in arquivos)[:6000],
                    }
                )
        return prs
