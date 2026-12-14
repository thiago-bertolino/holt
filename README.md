# Holt

**Agente de investigação de falhas em dados.** O Holt monitora o caminho do dado, do banco de origem até o Power BI, encontra a causa raiz de cada relatório quebrado e conversa com o time e com os usuários pelo Slack, antes de alguém precisar reclamar.

## O problema

Numa empresa de turismo online, o time de dados cuidava de centenas de relatórios de Power BI. Cada um dependia de um lake em camadas (bronze, silver e gold) e de dezenas de DAGs do Airflow, que carregavam as tabelas a partir das queries de dois repositórios no GitHub.

**Relatórios quebravam todos os dias, e quem descobria quase sempre era o usuário.** O Power BI registra quando uma atualização automática falha, mas ninguém acompanhava esse log, porque eram centenas de relatórios. Na prática, em quase todos os casos o time só ficava sabendo do problema quando alguém da área de negócio reclamava que o relatório estava sem dados, com erro ou com um número estranho.

### Os dois tipos de falha

**1. Falha de atualização.** A atualização agendada do relatório dá erro, e o Power BI registra o motivo num log. Os motivos mais comuns:

- **Uma coluna mudou de tipo.** Um PR transforma um número em texto numa query da silver, e o Power BI não consegue mais converter o valor.
- **O schema mudou.** Uma coluna é renomeada ou removida numa query, e o relatório continua procurando o nome antigo.
- **A credencial deixou de valer.** O dataset estava conectado com o usuário de alguém que saiu da empresa, e a conta foi desativada.
- **O gateway caiu.** O relatório não consegue chegar até a fonte de dados.
- **A atualização foi desligada por falta de uso.** O próprio Power BI desliga a atualização automática de relatórios que ninguém abre há meses.

O log diz qual foi o erro, mas não diz de onde ele veio nem quais outros relatórios foram afetados.

**2. Falha silenciosa.** O relatório atualiza normalmente, o Power BI mostra que está tudo certo, mas o dado está errado. Nenhum log registra nada. Os casos mais comuns:

- **Uma DAG falhou ou nem rodou.** A tabela fica sem os dados de hoje, e o relatório atualiza com os dados de ontem ou de anteontem.
- **A carga veio incompleta.** Uma coluna chega cheia de nulos e os campos aparecem em branco.
- **Um cálculo foi alterado sem querer num PR.** O indicador passa a mostrar um valor sem sentido, como uma taxa de cancelamento que cai de 3% para zero de um dia para o outro.

Essas falhas só aparecem quando alguém olha o número e estranha.

### Investigar à mão é lento

Para descobrir a causa de um relatório quebrado, o analista precisava:

1. abrir o log de atualização no Power BI;
2. descobrir quais tabelas a query do relatório usa;
3. abrir a query de cada tabela no repositório e descer camada por camada, da gold até a bronze, porque o erro quase sempre vem de uma camada anterior;
4. achar a DAG que carrega cada camada no outro repositório;
5. abrir o log da DAG no Airflow;
6. procurar no GitHub o PR que mudou alguma coisa;
7. depois de corrigir, descobrir quais outros relatórios dependiam da mesma tabela e avisar cada usuário.

E quando uma tabela da gold quebra, dezenas de relatórios falham ao mesmo tempo, e cada reclamação parece um problema separado.

## A solução: o Holt

O Holt faz esse trabalho sozinho. Ele vigia o caminho do dado de hora em hora, percebe as duas falhas antes do usuário, agrupa os relatórios quebrados pela causa raiz e entrega a investigação pronta para o analista. Para o usuário final, responde no Slack se o problema já é conhecido e avisa quando o relatório volta ao normal.

![Holt investigando uma falha no canal do time](docs/img/slack-analista.png)

## Uma ideia minha

O Holt é um projeto meu, do começo ao fim. Eu vivia esse problema no dia a dia como Analista de Dados. **Identifiquei o problema, desenhei a solução, escrevi a proposta e apresentei ao time.** A proposta foi aprovada, mas não chegou a ser implantada por causa de uma reestruturação na empresa.

Este repositório reconstrói o Holt com **dados, repositórios e relatórios fictícios**. A lógica do Holt está implementada e roda no seu computador só com Python. As integrações com os sistemas reais estão escritas, mas não foram testadas contra os serviços reais (veja [O que é real e o que é simulado](#o-que-é-real-e-o-que-é-simulado)).

O nome vem do capitão Raymond Holt, de *Brooklyn Nine-Nine*: metódico, apaixonado por regras e incapaz de deixar um detalhe passar.

## Como é hoje e como fica com o Holt

**Hoje**, a investigação é manual e começa, muitas vezes, pela reclamação do usuário:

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

**Com o Holt**, a detecção é automática, a investigação vem pronta e o usuário é atendido sem ocupar o time:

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

## Como o Holt é organizado

| Camada | O que faz | Como |
|---|---|---|
| **Monitoramento** | Vigia relatórios, DAGs, tabelas, indicadores e PRs, e agrupa as falhas pela causa raiz | Regras e scripts, a cada hora, sem IA e sem custo |
| **Investigação** | Descobre o que aconteceu, prova com evidências e sugere a correção | Agente: Claude Code com subagentes, só leitura |
| **Conversa** | Avisa o time, atende os usuários e abre cards | Slack e Jira |

O Slack é só a porta de entrada. Por trás dele, o Holt é um agente que segue o mesmo roteiro que um analista seguiria para investigar uma falha.

## O que o Holt faz

- **Mapeia a linhagem** de cada relatório: das tabelas que ele usa, passando pela query de cada camada e pela DAG que a carrega, até a tabela de origem no banco transacional. Também mapeia **de onde vem cada coluna** e com qual expressão ela é calculada em cada camada.
- **Varre tudo a cada hora**, sem IA. Lê o log de atualização do Power BI e classifica o erro. Procura tabelas atrasadas, colunas com nulos demais e indicadores fora do padrão. Cruza com os alertas do data quality e **agrupa as falhas pela causa raiz**.
- **Aponta o PR suspeito**: o PR recente que mexeu nos arquivos daquela linhagem e cita o termo do problema (a coluna, o placeholder ou o indicador).
- **Publica a lista de relatórios quebrados** no canal do time a cada 3 horas, só com o nome e um resumo.
- **Atende o usuário final no Slack**, sem gastar IA. Se o relatório já está na lista, avisa que o problema é conhecido, sem prometer prazo. Se não está, coleta detalhes e abre um card no Jira. Perguntas como "esse número está correto?" recebem resposta padrão. Quando o relatório normaliza, ou quando o time conclui o card, avisa quem perguntou.
- **Investiga a fundo quando o analista pede** (`investigar 1`): o Claude Code, com subagentes, segue a linhagem, lê o log e o diff do PR e devolve a causa, as evidências, a correção e o grau de confiança.

### O usuário final

O usuário pergunta pelo relatório. O Holt já sabe do problema, responde sem gastar IA e avisa quando normaliza:

![Usuária perguntando ao Holt sobre um relatório](docs/img/slack-usuario.png)

Se o nome não bate com nenhum relatório, o Holt avisa, sugere os parecidos e mostra a lista:

![Usuária citando um relatório que não existe](docs/img/slack-usuario-nao-encontrado.png)

Se o problema ainda não é conhecido, o Holt pede detalhes e abre um card para o time:

![Usuário relatando um problema novo e o Holt abrindo um card](docs/img/slack-usuario-card.png)

### O analista

O analista recebe a lista no canal e pede o diagnóstico completo com `investigar <número>`, como na imagem do topo.

## Arquitetura

```mermaid
flowchart LR
    F["Power BI · Airflow · Lake<br/>Data quality · GitHub"] --> L["Mapa de linhagem"]
    F --> V["Varredura<br/>a cada hora, sem IA"]
    L --> V
    V --> B["Bot do Slack"]
    B -->|"usuário"| R["Resposta por regras<br/>ou card no Jira"]
    B -->|"investigar N"| I["Claude Code<br/>+ subagentes"]
```

- [docs/arquitetura.md](docs/arquitetura.md): componentes, como a causa raiz é encontrada, núcleo e adaptador de BI.
- [docs/fluxos.md](docs/fluxos.md): o atendimento ao usuário e ao analista, e a agenda.
- [docs/decisoes.md](docs/decisoes.md): as decisões de projeto e o porquê de cada uma.
- [docs/proposta.md](docs/proposta.md): a proposta original, com fases, custos, indicadores, riscos e segurança.
- [docs/integracoes-reais.md](docs/integracoes-reais.md): como cada sistema real entra no lugar dos dados fictícios.

## Rode a demo

Precisa só do Python 3.8 ou superior, sem nenhuma biblioteca extra.

```powershell
git clone https://github.com/thiago-bertolino/holt.git
cd holt
py demo.py          # um dia de trabalho do Holt, do início ao fim
py chat.py          # converse com o bot pelo terminal
py -m unittest      # testes
```

No Linux ou no Mac, troque `py` por `python3`.

A demo simula um dia com cinco problemas plantados no cenário fictício:

1. Um PR digitou errado um placeholder da carga incremental (`{run_sinse}`). A DAG falhou e quatro relatórios ficaram com dado de anteontem, **sem nenhum erro no Power BI**. O data quality também acusou a tabela vazia.
2. Um PR transformou `valor_diaria` em texto, e dois relatórios pararam de atualizar.
3. A credencial de um dataset era de uma pessoa que saiu da empresa.
4. Um PR trocou `'cancelado'` por `'cancelada'` no cálculo da taxa de cancelamento. O relatório atualizou sem erro, mas a taxa foi de 3,1% para zero.
5. Um relatório antigo teve a atualização desligada por falta de uso.

Depois, a demo simula a correção de dois deles e a conclusão do card aberto por um usuário, e mostra o Holt percebendo e avisando quem tinha perguntado. Tudo o que seria enviado para o Slack e para o Jira fica registrado em `estado/`.

### Investigação com o Claude (opcional)

Por padrão, o comando `investigar` faz um diagnóstico por regras, sem IA. Há dois outros modos:

```powershell
# Com a API do Claude
py -m pip install anthropic
$env:ANTHROPIC_API_KEY = "sua-chave"
py demo.py

# Com o Claude Code e os subagentes de dados_ficticios/.claude/agents/
$env:HOLT_INVESTIGADOR = "claude-code"
py demo.py
```

## O que é real e o que é simulado

| Parte | Na demo | Em produção |
|---|---|---|
| Linhagem, varredura, agrupamento, regras de diagnóstico, bot e investigador | **Código real, testado** | O mesmo código |
| Power BI, Airflow, lake, data quality, GitHub | Arquivos JSON em `dados_ficticios/` | Clientes de API em `holt/integracoes/`, escritos a partir da documentação oficial e **não testados** contra os serviços reais |
| Jira e envio ao Slack | Registro em `estado/jira.json` e `estado/slack.json` | Clientes de API em `holt/integracoes/` |
| Recebimento de mensagens no Slack | Terminal (`chat.py`) | `slack_app.py` com Bolt para Python |
| Agenda (de hora em hora e a cada 3 horas) | `demo.py` | DAGs de exemplo em `orquestracao/dags_holt.py` |
| Claude | Opcional, pela API ou pelo Claude Code | Claude Code com subagentes |
| Repositórios de queries e DAGs | Pastas em `dados_ficticios/` | Clones dos repositórios reais |

A troca entre demo e produção é feita pela variável `HOLT_MODO`. Detalhes em [docs/integracoes-reais.md](docs/integracoes-reais.md).

## Estrutura

```
holt/
├── demo.py, chat.py              # cenário completo e conversa pelo terminal
├── slack_app.py                  # app do Slack para produção
├── config_producao.exemplo.json  # configuração de produção (sem credenciais)
├── orquestracao/dags_holt.py     # DAGs de exemplo para rodar o Holt no Airflow
├── holt/
│   ├── linhagem.py               # mapa relatório → tabela → query → DAG → origem
│   ├── colunas.py                # de onde vem cada coluna, camada por camada
│   ├── caminho.py                # caminho do dado do relatório até a origem, marcando onde o problema começa
│   ├── diagnostico.py            # regras de erro, atraso, nulos e variação de indicador
│   ├── varredura.py              # varredura, agrupamento pela causa raiz e lista do canal
│   ├── bot.py                    # atendimento ao usuário e ao analista
│   ├── investigador.py           # comando investigar (regras, API do Claude ou Claude Code)
│   ├── fontes.py                 # ponto único de acesso às fontes
│   ├── integracoes/              # Power BI, Airflow, lake, data quality, GitHub, Jira, Slack
│   └── simulacao.py              # correções simuladas para a demo
├── dados_ficticios/              # o lake fictício que o Holt monitora
│   ├── consultas-lake/           # queries silver e gold
│   ├── dags-lake/                # DAGs e configs
│   ├── powerbi/, airflow/, lake/, data_quality/, github/
│   ├── CLAUDE.md                 # contexto para o Claude Code
│   └── .claude/agents/           # subagentes mapeador-linhagem e investigador-falha
├── docs/                         # arquitetura, fluxos, decisões, proposta e integrações
└── tests/
```

## Decisões principais

- **Detecção sem IA, investigação com IA.** O que roda toda hora são regras: rápido, previsível e sem custo. A IA entra só quando o analista pede o diagnóstico completo.
- **Um incidente por causa raiz**, não um por relatório.
- **Somente leitura.** O Holt diagnostica e sugere, mas quem corrige é o analista.
- **Núcleo independente do Power BI.** Só um adaptador pequeno conhece a ferramenta de BI.

## Tecnologias

Python (só a biblioteca padrão na demo), Claude Code com subagentes, API do Claude, e integração com Power BI, Airflow, Trino, GitHub, Jira e Slack.

## Autor

**Thiago Bertolino**, engenheiro de computação e analista de dados. Ideia, desenho, proposta e implementação deste protótipo.
