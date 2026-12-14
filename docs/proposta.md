# A proposta original

Antes de qualquer código, apresentei o Holt como proposta de projeto ao time. Este documento resume o plano que foi aprovado, adaptado para o cenário fictício deste repositório.

## Plano em duas fases

A Fase 1 não usa IA e já entrega valor sozinha. A Fase 2 só começa se a Fase 1 mostrar resultado.

| Fase | O que entrega | Prazo estimado |
|---|---|---|
| 1. Enxergar as falhas (sem IA) | Mapa de linhagem dos dois repositórios e dos relatórios. Varredura das falhas de atualização, das DAGs com erro e dos alertas do data quality, agrupadas pela causa. Lista de relatórios quebrados no Slack. Linha de base: falhas por mês, relatórios afetados e tempo até perceber | cerca de 3 semanas |
| Decisão | Os números da Fase 1 justificam ou não a Fase 2 | |
| 2. Explicar as falhas (com IA) | Investigador com o roteiro do time escrito como instrução. Conferência de frescor, nulos e variação dos indicadores, que pega a falha silenciosa. Atendimento sob demanda. Ajuste com casos reais até o diagnóstico ficar confiável | 3 a 4 semanas |

Prazos considerando meio período dedicado. A liberação dos acessos corre em paralelo e é o que mais pode atrasar.

## Custo de operação

| Item | Como | Custo por mês |
|---|---|---|
| Varredura e lista | DAG no Airflow que já existe | R$ 0 |
| Leitura dos repositórios | Token do GitHub | R$ 0 |
| Atendimento ao usuário final | Regras fixas, sem IA | R$ 0 |
| Investigação | Claude, só quando o analista pede, uma vez por causa raiz | R$ 25 a 130 |

A estimativa supõe cerca de 8 investigações por mês, a uns US$ 0,50 cada, com câmbio de US$ 1 = R$ 5,10. Uma investigação difícil pode custar duas ou três vezes isso. Travas desde o primeiro dia: limite mensal de gasto na API e teto de dados lidos por consulta no lake.

O maior custo é o tempo de desenvolvimento, não a ferramenta.

## Como saber se deu certo

| Indicador | Meta sugerida |
|---|---|
| Quem percebe a falha primeiro | O time, pelo Slack, antes de qualquer reclamação |
| Tempo até o diagnóstico | De horas para minutos |
| Diagnósticos corretos | Pelo menos 7 em cada 10, avaliados pelo time no primeiro mês |
| Mensagens úteis | Um incidente por causa, não uma mensagem por relatório |

## Segurança e LGPD

- **Somente leitura em tudo.** Nenhuma credencial do Holt permite alterar dados, DAGs, relatórios ou código.
- **Sem dados de clientes nas mensagens.** O Holt trabalha com metadados: nomes de tabelas, datas, contagens, erros e diffs.
- **Credenciais fora do código**, em variáveis de ambiente ou nas Connections do Airflow.
- **Rastreável.** Cada varredura e investigação fica registrada.
- **Termos do fornecedor de IA** revisados com segurança e jurídico antes da Fase 2.

## Riscos

| Risco | Como tratar |
|---|---|
| A liberação dos acessos demora | Começar pelo mais simples (GitHub, Airflow, Slack). Sem as APIs de admin do Power BI, o mapa dos relatórios mais críticos sai dos arquivos .pbit exportados |
| O agente erra o diagnóstico | Toda resposta traz as evidências e o grau de confiança. Quem decide é o analista |
| O mapa fica desatualizado | É recalculado a cada varredura, a partir dos repositórios |
| O custo de IA sobe | Limite mensal na API, IA só no comando investigar e uma investigação por causa |
| A ferramenta de BI é trocada | Só o adaptador de BI muda |
| Excesso de mensagens | Agrupamento por causa e nenhuma mensagem nos dias sem falha |

## Além do Holt

O mapa de linhagem, o acesso de leitura controlado ao lake e as regras de negócio escritas para o agente são as mesmas peças de que um futuro self-service de dados com IA precisa. O Holt deixa essa base pronta e testada com um público interno que sabe avaliar as respostas.
