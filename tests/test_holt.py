"""Testes do Holt com o cenário fictício. Rode com: py -m unittest"""

import unittest

from holt import diagnostico, simulacao, varredura
from holt.bot import RESPOSTA_FORA_DO_ESCOPO, HoltBot
from holt.linhagem import Linhagem


class TestLinhagem(unittest.TestCase):
    def setUp(self):
        self.linhagem = Linhagem()

    def test_incremental_pertence_a_mesma_tabela(self):
        self.assertIn(
            "silver/incremental_dts_pagamentos.sql", self.linhagem.arquivos_da_tabela("dts_pagamentos")
        )
        self.assertNotIn("incremental_dts_pagamentos", self.linhagem.queries)

    def test_linhagem_completa_ate_a_bronze(self):
        self.assertEqual(
            self.linhagem.ascendentes("dtg_kpis_comercial"),
            {"dtg_vendas_diarias", "dts_pedidos", "dts_pagamentos", "dtb_pedidos", "dtb_pagamentos"},
        )

    def test_relatorios_afetados_por_uma_tabela(self):
        self.assertEqual(
            self.linhagem.relatorios_afetados("dts_pagamentos"),
            ["Funil de Pagamentos", "Metas Regionais", "Painel Executivo", "Vendas Diárias"],
        )

    def test_linhagem_de_coluna_ate_a_bronze(self):
        linhas = self.linhagem.linhagem_da_coluna("dtg_reservas_hotel", "valor_diaria")
        self.assertIn("CAST(r.valor_diaria AS VARCHAR)", linhas[1])
        self.assertTrue(linhas[2].strip().startswith("└─ dtb_reservas_hotel.valor_diaria"))

    def test_dag_e_origem(self):
        self.assertEqual(self.linhagem.dags["dts_pagamentos"]["dag"], "BI-VENDAS")
        self.assertEqual(self.linhagem.dags["dtb_pagamentos"]["origem"], "rds-vendas.pagamentos")


class TestDiagnostico(unittest.TestCase):
    def test_variacao_fora_do_padrao(self):
        normal = {"valores": [10, 11, 9, 10, 10, 11, 9, 10.5]}
        fora = {"valores": [10, 11, 9, 10, 10, 11, 9, 0]}
        self.assertIsNone(diagnostico.variacao_fora_do_padrao(normal))
        self.assertIsNotNone(diagnostico.variacao_fora_do_padrao(fora))

    def test_classifica_erros_do_power_bi(self):
        casos = {
            "DataFormat.Error": (
                "We couldn't convert to Number. Column: valor_diaria",
                "tipo_coluna",
                "valor_diaria",
            ),
            "DM_GWPipeline_Gateway_InvalidConnectionCredentials": (
                "The credentials provided are invalid",
                "credencial",
                None,
            ),
            "RefreshDisabledDueToInactivity": ("hasn't been used for 2 months", "desativada_por_uso", None),
        }
        for codigo, (descricao, categoria, coluna) in casos.items():
            self.assertEqual(
                diagnostico.classificar_erro({"codigo": codigo, "descricao": descricao}), (categoria, coluna)
            )

    def test_termo_do_log(self):
        self.assertEqual(diagnostico.termo_do_log("KeyError: 'run_sinse'"), "run_sinse")


class TestVarreduraEBot(unittest.TestCase):
    def setUp(self):
        simulacao.zerar_estado()
        self.incidentes, _ = varredura.executar_varredura()
        varredura.publicar_lista(self.incidentes)
        self.bot = HoltBot()

    def test_quatro_incidentes_agrupados_pela_causa(self):
        chaves = {i["chave"] for i in self.incidentes}
        self.assertEqual(
            chaves,
            {
                "dado_atrasado:dts_pagamentos",
                "tipo_coluna:dts_reservas_hotel",
                "credencial:ds_reembolsos",
                "desativada_por_uso:Cupons Campanha 2024",
                "variacao_indicador:dtg_cancelamentos.taxa_cancelamento",
            },
        )

    def test_variacao_de_indicador_aponta_o_pr_do_calculo(self):
        inc = next(i for i in self.incidentes if i["categoria"] == "variacao_indicador")
        self.assertEqual(inc["relatorios"], ["Cancelamentos"])
        self.assertEqual(inc["suspeitos"][0]["numero"], 485)

    def test_alertas_de_data_quality_viram_evidencia(self):
        inc = next(i for i in self.incidentes if i["chave"] == "dado_atrasado:dts_pagamentos")
        self.assertEqual(inc["alertas_dq"][0]["checagem"], "contagem silver x bronze")

    def test_suspeitos_corretos(self):
        por_chave = {i["chave"]: i for i in self.incidentes}
        self.assertEqual(por_chave["dado_atrasado:dts_pagamentos"]["suspeitos"][0]["numero"], 479)
        self.assertEqual(por_chave["tipo_coluna:dts_reservas_hotel"]["suspeitos"][0]["numero"], 482)

    def test_bot_reconhece_relatorio_da_lista(self):
        resposta = self.bot.responder("carla", "o vendas diarias ta sem dado")
        self.assertIn("já está na lista", resposta)

    def test_relatorio_que_nao_existe(self):
        resposta = self.bot.responder("carla", "holt, o BI PEX Aéreo está sem nenhum dado de hoje")
        self.assertIn('Não encontrei nenhum relatório chamado "PEX Aéreo"', resposta)

    def test_sugere_relatorio_parecido(self):
        self.assertIn("Você quis dizer Parceiros Hotel?", self.bot.responder("carla", "Reservas Hotel"))

    def test_aceita_erro_pequeno_de_digitacao(self):
        self.assertIn("já está na lista", self.bot.responder("carla", "o relatório Vendas Diaria ta zerado"))

    def test_lista_relatorios_por_workspace(self):
        resposta = self.bot.responder("carla", "relatorios financeiro")
        self.assertIn("Funil de Pagamentos, Reembolsos", resposta)
        self.assertNotIn("Vendas Diárias", resposta)

    def test_bot_recusa_pergunta_fora_do_escopo(self):
        self.assertEqual(self.bot.responder("carla", "esse numero esta correto?"), RESPOSTA_FORA_DO_ESCOPO)

    def test_bot_abre_card_para_relatorio_fora_da_lista(self):
        self.bot.responder("bruno", "Pedidos por Canal está estranho")
        self.assertIn("HOLT-101", self.bot.responder("bruno", "sumiu o canal app"))

    def test_card_concluido_avisa_quem_relatou(self):
        self.bot.responder("bruno", "Pedidos por Canal está estranho")
        self.bot.responder("bruno", "sumiu o canal app")
        simulacao.concluir_card("HOLT-101")
        self.assertEqual([u for u, _ in self.bot.avisos_de_cards()], ["bruno"])
        self.assertEqual(self.bot.avisos_de_cards(), [])

    def test_usuario_comum_nao_investiga(self):
        self.assertNotIn("Investigação", self.bot.responder("carla", "investigar 1"))

    def test_normalizacao_avisa_quem_perguntou(self):
        self.bot.responder("carla", "Vendas Diárias sem dados")
        simulacao.corrigir_pagamentos_e_credencial()
        _, normalizados = varredura.executar_varredura()
        avisos = self.bot.avisos_de_normalizacao(normalizados)
        self.assertEqual([u for u, _ in avisos], ["carla"])


class TestDagQueNaoRodou(unittest.TestCase):
    def test_resumo_quando_a_dag_nao_rodou_hoje(self):
        inc = {
            "categoria": "dado_atrasado",
            "causa_raiz": "dtg_reembolsos",
            "data_max": "2026-12-12",
            "suspeitos": [],
            "dag": {"dag": "BI-FINANCEIRO"},
            "execucao": {"status": "success", "data": "2026-12-12"},
        }
        self.assertIn("não rodou hoje", varredura._resumo_e_acao(inc)["resumo"])


class TestIntegracoes(unittest.TestCase):
    def test_demo_usa_as_versoes_ficticias(self):
        from holt.integracoes import obter

        for sistema in ("powerbi", "airflow", "lake", "data_quality", "github", "jira", "slack"):
            self.assertEqual(type(obter(sistema)).__name__, "Demo")

    def test_versoes_de_producao_existem(self):
        from holt.integracoes import airflow, data_quality, github, jira, lake, powerbi, slack

        for modulo in (powerbi, airflow, lake, data_quality, github, jira, slack):
            self.assertTrue(hasattr(modulo, "API"))


if __name__ == "__main__":
    unittest.main()
