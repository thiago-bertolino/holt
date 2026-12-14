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
    "Me manda o nome do relatório que está com problema que eu verifico pra você. "
    "Para ver os relatórios que eu acompanho, mande: relatorios"
)

SAUDACOES = {"oi", "ola", "bom dia", "boa tarde", "boa noite", "e ai", "opa", "holt", "ajuda"}

PADRAO_NOME_CITADO = re.compile(
    r"\b(?:bi|relat[oó]rio|dashboard|dash|painel|report)\s+(?:d[oae]\s+)?(.+?)"
    r"(?:\s+(?:est[aá]|t[aá]|com|sem|n[aã]o|deu|parou|quebrou|veio|sumiu|travou|ficou|hoje|ontem|zerad[oa])\b|[,.!?;]|$)",
    re.IGNORECASE,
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

        pedido_de_lista = re.match(r"(?:lista de |quais )?relatorios\s*(.*)$", msg)
        if pedido_de_lista:
            return self._listar_relatorios(pedido_de_lista.group(1))

        citado = self._nome_citado(texto)
        relatorio = self._achar_relatorio(msg, citado)
        if relatorio:
            return self._sobre_relatorio(usuario, relatorio, conversas)

        if citado and normalizar(citado) not in SAUDACOES:
            return self._relatorio_nao_encontrado(citado)

        return AJUDA_ANALISTA if usuario in ANALISTAS else AJUDA_USUARIO

    def _nome_citado(self, texto):
        """O nome de relatório que a pessoa digitou, mesmo que ele não exista."""
        sem_chamado = re.sub(r"^\s*@?holt[\s,:!]*", "", texto, flags=re.IGNORECASE).strip()
        achado = PADRAO_NOME_CITADO.search(sem_chamado)
        if achado:
            return achado.group(1).strip(" \"'")
        curto = sem_chamado.strip(" .!?\"'")
        if curto and len(curto.split()) <= 4 and "?" not in sem_chamado:
            return curto
        return None

    def _achar_relatorio(self, msg, citado=None):
        for nome_normalizado, nome in self.nomes.items():
            if nome_normalizado in msg:
                return nome
        if citado:
            parecido = difflib.get_close_matches(normalizar(citado), self.nomes, n=1, cutoff=0.85)
            if parecido:
                return self.nomes[parecido[0]]
        return None

    def _parecidos(self, citado):
        alvo = normalizar(citado)
        parecidos = difflib.get_close_matches(alvo, self.nomes, n=3, cutoff=0.55)
        palavras = {p for p in alvo.split() if len(p) >= 4}
        for normalizado in self.nomes:
            if palavras & set(normalizado.split()) and normalizado not in parecidos:
                parecidos.append(normalizado)
        return [self.nomes[p] for p in parecidos[:5]]

    def _relatorio_nao_encontrado(self, citado):
        parecidos = self._parecidos(citado)
        if len(parecidos) == 1:
            return (
                f'Não encontrei nenhum relatório chamado "{citado}". Você quis dizer {parecidos[0]}? '
                "Se for, me manda o nome certinho."
            )
        if parecidos:
            return (
                f'Não encontrei nenhum relatório chamado "{citado}". Você quis dizer um destes: '
                f"{', '.join(parecidos)}? Se for um deles, me manda o nome certinho."
            )
        return (
            f'Não encontrei nenhum relatório chamado "{citado}" entre os que eu acompanho. '
            "Confere se a grafia está igual à do Power BI? Para ver a lista, mande: relatorios"
        )

    def _listar_relatorios(self, filtro=""):
        por_workspace = {}
        for nome, rel in sorted(self.linhagem.relatorios.items()):
            por_workspace.setdefault(rel["workspace"], []).append(nome)
        if filtro:
            por_workspace = {ws: n for ws, n in por_workspace.items() if normalizar(ws) == filtro}
            if not por_workspace:
                return f'Não achei o workspace "{filtro}". Mande só "relatorios" para ver todos.'
        linhas = ["Relatórios que eu acompanho, por workspace:"]
        for workspace, nomes in sorted(por_workspace.items()):
            linhas.append(f"*{workspace}:* {', '.join(nomes)}")
        if not filtro:
            linhas.append("Para ver um workspace só, mande: relatorios <workspace>")
        return "\n".join(linhas)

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
