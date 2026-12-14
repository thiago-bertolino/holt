# Fluxos

## Como é hoje

```mermaid
flowchart TB
    A["Relatório quebra ou<br/>atualiza com dado errado"] --> B{"Quem percebe?"}
    B -->|"Falha silenciosa"| C["O usuário, que reclama<br/>no Slack ou por chamado"]
    B -->|"Falha de atualização"| D["O analista, quando vê<br/>o erro no Power BI"]
    C --> D
    D --> E["Abre o log de atualização<br/>do Power BI"]
    E --> F["Descobre as tabelas<br/>usadas pelo relatório"]
    F --> G["Abre a query de cada tabela<br/>no repositório de queries"]
    G --> H["Desce camada por camada:<br/>gold, silver, bronze"]
    H --> I["Acha a DAG que carrega<br/>cada camada"]
    I --> J["Abre o log da DAG<br/>no Airflow"]
    J --> K["Procura no GitHub<br/>o PR que mudou algo"]
    K --> L["Corrige e reprocessa"]
    L --> M["Descobre quais outros<br/>relatórios foram afetados"]
    M --> N["Avisa os usuários<br/>um por um"]
```

## Como fica com o Holt

```mermaid
flowchart TB
    A["Varredura a cada hora<br/>(sem IA)"] --> B["Detecta falhas de atualização<br/>e falhas silenciosas"]
    B --> C["Agrupa pela causa raiz,<br/>lista os relatórios afetados<br/>e aponta o PR suspeito"]
    C --> D["Lista no canal do time<br/>a cada 3 horas"]
    D --> E["Analista: investigar N"]
    E --> F["Agente devolve causa,<br/>evidências, correção e confiança"]
    F --> G["Analista corrige<br/>e reprocessa"]
    G --> H["Próxima varredura<br/>vê que normalizou"]
    H --> I["Holt avisa quem<br/>tinha perguntado"]
    U["Usuário pergunta<br/>pelo relatório"] --> V{"Está na lista?"}
    V -->|"Sim"| W["Problema já identificado,<br/>sem prazo"]
    V -->|"Não"| X["Holt coleta detalhes<br/>e abre card no Jira"]
    W -.->|"fica inscrito"| I
    X -.->|"fica inscrito"| I
```

| | Hoje | Com o Holt |
|---|---|---|
| Quem percebe a falha silenciosa | O usuário | O Holt, na varredura da hora seguinte |
| Caminho até a causa | Manual: Power BI, queries, DAGs, Airflow e GitHub, um de cada vez | O agente percorre o mesmo caminho e entrega as evidências |
| Relatórios afetados por uma tabela | Descobertos aos poucos | Listados pela linhagem, num incidente só |
| Atendimento ao usuário | O analista responde cada mensagem | O Holt responde, sem IA e sem prometer prazo |
| Aviso de que normalizou | Manual, quando alguém lembra | Automático, para quem perguntou |

## Atendimento ao usuário final

```mermaid
flowchart TB
    U["Usuário manda mensagem"] --> P{"É pergunta sobre<br/>número ou regra de negócio?"}
    P -->|Sim| R1["Resposta padrão<br/>(sem IA, sem custo)"]
    P -->|Não| N{"Citou um relatório?"}
    N -->|Não| R2["Mensagem de ajuda"]
    N -->|"Citou um nome que não existe"| R5["Avisa que não encontrou,<br/>sugere os parecidos<br/>ou mostra a lista"]
    N -->|Sim| L{"Está na lista<br/>de BIs quebrados?"}
    L -->|Sim| R3["Problema já identificado,<br/>o time está cuidando.<br/>Sem prazo."]
    L -->|Não| R4["Pede detalhes e um exemplo"]
    R4 --> J["Abre card no Jira<br/>com tabelas e DAGs do relatório"]
    R3 --> I["Inscreve o usuário"]
    J --> I
    I --> V["Próxima varredura:<br/>se normalizou, avisa o usuário"]
```

Regras importantes:

- **Nome errado não fica sem resposta.** Se o relatório citado não existe, o Holt avisa, sugere os parecidos e mostra a lista com o comando `relatorios`.
- **Sem prazo.** O bot nunca promete quando o problema será resolvido.
- **Sem IA para o usuário final.** Perguntas como "esse dado está correto?" recebem uma resposta padrão. Assim o bot não gasta créditos de IA com o que não é falha de relatório.
- **Aviso automático.** Quem perguntou sobre um relatório recebe uma mensagem quando ele normaliza. Quem relatou um problema novo recebe uma mensagem quando o time conclui o card.

## Atendimento ao analista

| Comando | O que o Holt responde |
|---|---|
| `lista` | Os incidentes abertos, com os relatórios afetados e o resumo |
| `investigar <número>` | O diagnóstico completo: o que aconteceu, o caminho do dado do relatório até a origem com o ponto onde o problema começa, o log da DAG, o PR suspeito, como corrigir e a confiança |
| nome de um relatório | O mesmo fluxo do usuário final |

O canal do time recebe só o nome dos relatórios afetados e um resumo. O detalhe vem quando o analista pede.

## Agenda

| Quando | O quê |
|---|---|
| A cada hora | Varredura: falhas de atualização, falhas silenciosas, agrupamento, detecção do que normalizou e aviso aos inscritos |
| A cada 3 horas | Lista de BIs quebrados publicada no canal do time |
| Sob demanda | Atendimento no Slack e comando `investigar` |
