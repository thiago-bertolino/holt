# Arquitetura

## Visão geral

```mermaid
flowchart LR
    subgraph Fontes["Fontes (somente leitura)"]
        PBI["Power BI<br/>relatórios e log de atualização"]
        AF["Airflow<br/>execuções e logs das DAGs"]
        LAKE["Lake / Trino<br/>frescor, nulos e indicadores"]
        DQ["Data quality<br/>checagens que falharam"]
        GHQ["GitHub<br/>repositório de queries"]
        GHD["GitHub<br/>repositório de DAGs"]
    end

    subgraph Holt
        LIN["Mapa de linhagem<br/>BI → tabela → query → DAG → origem"]
        VAR["Varredura<br/>a cada hora, sem IA"]
        BOT["Bot do Slack<br/>regras fixas para usuários"]
        INV["Investigador<br/>Claude Code + subagentes"]
    end

    GHQ --> LIN
    GHD --> LIN
    PBI --> LIN
    PBI --> VAR
    AF --> VAR
    LAKE --> VAR
    DQ --> VAR
    GHQ --> VAR
    LIN --> VAR
    VAR --> BOT
    BOT -->|"investigar N"| INV
    LIN --> INV
    BOT --> SLACK["Slack<br/>canal do time e usuários"]
    BOT --> JIRA["Jira<br/>cards de investigação"]
```

## Componentes

| Componente | O que faz | Usa IA? | Na demo |
|---|---|---|---|
| Mapa de linhagem | Liga cada relatório às tabelas que ele usa, cada tabela à query e às tabelas de origem, e cada query à DAG que a executa, até a origem no banco transacional. Também mostra de onde vem cada coluna | Não | `holt/linhagem.py`, `holt/colunas.py` |
| Varredura | Roda a cada hora. Classifica as falhas de atualização do Power BI, procura falhas silenciosas e agrupa tudo pela causa raiz | Não | `holt/varredura.py`, `holt/diagnostico.py` |
| Lista de BIs quebrados | Publicada no canal do time a cada 3 horas | Não | `varredura.publicar_lista` |
| Bot | Atende o usuário final e o analista no Slack | Não, só no comando `investigar` | `holt/bot.py` |
| Investigador | Faz o diagnóstico completo de um incidente e sugere a correção | Sim | `holt/investigador.py` |
| Cards | Abre card de investigação quando o usuário relata um problema que o Holt ainda não conhece | Não | `holt/integracoes/jira.py` |
| Integrações | Uma versão de demonstração e uma de produção para cada sistema, com a mesma interface | Não | `holt/integracoes/` |

## Núcleo e adaptador de BI

O Holt foi desenhado para sobreviver à troca da ferramenta de BI.

- **Núcleo (permanente):** linhagem das tabelas, Airflow, lake, data quality e GitHub. Não depende do Power BI.
- **Adaptador de BI (substituível):** a única parte que conhece o Power BI. Lê o log de atualização e informa quais tabelas cada relatório usa. Se os relatórios forem para outra ferramenta, só o adaptador muda.

No código, o adaptador é `holt/integracoes/powerbi.py`.

## Dois tipos de falha

```mermaid
flowchart TB
    A["Relatório com problema"] --> B{"O Power BI<br/>registrou erro?"}
    B -->|Sim| C["Falha de atualização<br/>o log traz o motivo"]
    B -->|Não| D["Falha silenciosa<br/>o relatório atualizou com dado errado ou velho"]
    C --> C1["Coluna mudou de tipo<br/>Coluna sumiu<br/>Credencial expirada<br/>Gateway fora<br/>Atualização desligada por falta de uso"]
    D --> D1["Tabela sem dado novo<br/>(DAG falhou ou não rodou)<br/>Excesso de nulos<br/>Indicador fora do padrão<br/>Alerta do data quality"]
    C1 --> E["Linhagem + PRs recentes<br/>= causa raiz"]
    D1 --> E
```

## Como a causa raiz é encontrada

1. **Falha silenciosa:** entre todas as tabelas atrasadas, a causa raiz é a que não depende de nenhuma outra tabela atrasada. É ali que o problema começou. Todos os relatórios abaixo dela entram no mesmo incidente.
2. **Falha de atualização por coluna:** o erro do Power BI cita a coluna. O Holt procura, na linhagem do relatório, os PRs recentes que mexeram nessa coluna.
3. **Indicador fora do padrão:** o último valor é comparado com a média dos 7 dias anteriores. Se a variação passa do limite, os PRs recentes que mexeram no cálculo daquela linhagem viram suspeitos. É o caso do cálculo alterado sem querer, que não gera erro em lugar nenhum.
4. **Data quality:** as checagens que falharam entram como evidência no incidente da mesma tabela. Se nenhum incidente cobre a tabela, o alerta vira um incidente próprio.
5. **PR suspeito:** PRs mesclados nos últimos 3 dias nos arquivos da linhagem. O que cita o termo do erro no diff (a coluna, ou o placeholder do log da DAG) vem primeiro.

## Versão de produção do investigador

Na demo, o comando `investigar` monta um dossiê e faz um diagnóstico por regras, ou manda o dossiê para a API do Claude. Na produção, o bot chama o **Claude Code em modo não interativo** (`claude -p`) numa máquina com os dois repositórios clonados. Ele usa os subagentes de `dados_ficticios/.claude/agents/`:

- `investigador-falha`: conduz a investigação e escreve o diagnóstico (modelo mais forte);
- `mapeador-linhagem`: mapeia a linhagem da tabela (só leitura).

Todos os acessos do investigador são de leitura. Ele sugere a correção, e a decisão continua com o analista.
