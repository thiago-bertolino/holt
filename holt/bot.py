"""O bot do Slack. Atende o usuário final e o analista.

Para o usuário final, as respostas são regras fixas, sem IA: o bot não gasta créditos
com perguntas que não são sobre falha de relatório.
Para o analista, o comando "investigar <número>" aciona o agente com o Claude.
"""

import difflib
import re
import unicodedata

from . import fontes, investigador, varredura
from .config import ANALISTAS, ESTADO
from .linhagem import Linhagem

CONVERSAS = ESTADO / "conversas.json"
CARDS_AVISADOS = ESTADO / "cards_avisados.json"
INSCRITOS = ESTADO / "inscritos.json"

PERGUNTAS_FORA_DO_ESCOPO = [
    r"(esta|ta) (correto|certo)",
    r"dado (correto|certo)",
    r"numero (correto|certo)",
    r"por ?que o (valor|numero)",
    r"me explica",
    r"qual (foi|e) o valor",
    r"quanto (vendemos|vendeu)",
    r"confere (pra|para) mim",
    r"regra de negocio",
    r"como (e|eh) calculad",
]

RESPOSTA_FORA_DO_ESCOPO = (
    "Eu acompanho só falhas de atualização e de carga dos relatórios, então não consigo validar "
    "números nem explicar regras de negócio. Para isso, abra uma solicitação para o time de dados. "
    "Se algum relatório estiver sem dados ou com erro, me manda o nome dele."
)

AJUDA_USUARIO = (
    "Oi! Eu sou o Holt e acompanho a saúde dos relatórios. "
    "Me manda o nome do relatório que está com problema que eu verifico pra você."
)

AJUDA_ANALISTA = (
    "Comandos: lista (relatórios com problema), investigar <número> (diagnóstico completo), "
    "ou o nome de um relatório."
)


def normalizar(texto):
    sem_acento = unicodedata.normalize("NFKD", texto).encode("ascii", "ignore").decode()
    return re.sub(r"\s+", " ", sem_acento.lower()).strip()


class HoltBot:
    def __init__(self):
        self.linhagem = Linhagem()
        self.nomes = {normalizar(n): n for n in self.linhagem.relatorios}

    # ---------- estado ----------
    def _conversas(self):
        return fontes.ler_json(CONVERSAS, {})

    def _inscrever(self, usuario, relatorio):
        inscritos = fontes.ler_json(INSCRITOS, {})
        if usuario not in inscritos.setdefault(relatorio, []):
            inscritos[relatorio].append(usuario)
        fontes.salvar_json(INSCRITOS, inscritos)

    # ---------- entrada ----------
    def responder(self, usuario, texto):
        msg = normalizar(texto)
        conversas = self._conversas()

        if usuario in conversas:
            if msg == "cancelar":
                conversas.pop(usuario)
                fontes.salvar_json(CONVERSAS, conversas)
                return "Tudo bem, não abri nenhum card."
            return self._abrir_card(usuario, conversas, texto)

        if usuario in ANALISTAS:
            comando = re.match(r"investigar (\d+)", msg)
            if comando:
                return investigador.investigar(int(comando.group(1)))
            if msg in ("lista", "status"):
                return varredura.publicar_lista(varredura.incidentes_atuais())

        if any(re.search(p, msg) for p in PERGUNTAS_FORA_DO_ESCOPO):
            return RESPOSTA_FORA_DO_ESCOPO

        relatorio = self._achar_relatorio(msg)
        if relatorio:
            return self._sobre_relatorio(usuario, relatorio, conversas)

        return AJUDA_ANALISTA if usuario in ANALISTAS else AJUDA_USUARIO

    def _achar_relatorio(self, msg):
        for nome_normalizado, nome in self.nomes.items():
            if nome_normalizado in msg:
                return nome
        parecido = difflib.get_close_matches(msg, self.nomes, n=1, cutoff=0.75)
        return self.nomes[parecido[0]] if parecido else None

    def _sobre_relatorio(self, usuario, relatorio, conversas):
        if relatorio in varredura.relatorios_na_lista():
            self._inscrever(usuario, relatorio)
            return (
                f"O relatório {relatorio} já está na lista de problemas identificados, "
                "e o time de dados já está cuidando disso. Assim que normalizar, te aviso por aqui."
            )
        conversas[usuario] = {"relatorio": relatorio}
        fontes.salvar_json(CONVERSAS, conversas)
        return (
            f"Não tenho nenhuma falha registrada no {relatorio}. Me conta o que você está vendo, "
            "por exemplo: dados de hoje em branco, um valor que mudou de repente ou erro ao abrir. "
            "Se puder, mande também um exemplo, como a data ou o pedido afetado. "
            "Com isso eu abro um card de investigação para o time de dados (ou responda cancelar)."
        )

    def _abrir_card(self, usuario, conversas, descricao):
        relatorio = conversas.pop(usuario)["relatorio"]
        fontes.salvar_json(CONVERSAS, conversas)
        tabelas = sorted(self.linhagem.tabelas_do_relatorio(relatorio))
        contexto = {
            "tabelas": tabelas,
            "dags": sorted({self.linhagem.dags[t]["dag"] for t in tabelas if t in self.linhagem.dags}),
            "linhagem": [
                linha
                for t in self.linhagem.relatorios[relatorio]["tabelas"]
                for linha in self.linhagem.arvore(t)
            ],
        }
        chave = fontes.abrir_card(relatorio, descricao, usuario, contexto)
        self._inscrever(usuario, relatorio)
        return (
            f"Abri o card {chave} para o time de dados investigar o {relatorio}, "
            "já com as tabelas e as DAGs envolvidas. Te aviso por aqui quando houver retorno."
        )

    # ---------- saída proativa ----------
    def avisos_de_normalizacao(self, normalizados):
        """Depois de uma varredura, avisa quem perguntou sobre relatórios que voltaram ao normal."""
        inscritos = fontes.ler_json(INSCRITOS, {})
        avisos = []
        for inc in normalizados:
            for relatorio in inc["relatorios"]:
                for usuario in inscritos.pop(relatorio, []):
                    avisos.append(
                        (usuario, f"O relatório {relatorio} foi normalizado e já está com os dados em dia.")
                    )
        fontes.salvar_json(INSCRITOS, inscritos)
        return avisos

    def avisos_de_cards(self):
        """Avisa quem relatou um problema quando o card de investigação é concluído."""
        avisados = fontes.ler_json(CARDS_AVISADOS, [])
        avisos = []
        for chave, relatorio, usuario in fontes.cards_concluidos():
            if chave in avisados:
                continue
            avisados.append(chave)
            avisos.append(
                (
                    usuario,
                    f"O time de dados concluiu o card {chave} sobre o {relatorio}. Se ainda notar algo, me avise.",
                )
            )
        fontes.salvar_json(CARDS_AVISADOS, avisados)
        return avisos
