# Integrações: demo e produção

Cada sistema tem um módulo em `holt/integracoes/` com duas classes de mesma interface:

- `Demo`: lê os arquivos de `dados_ficticios/`. É o que roda neste repositório.
- `API`: chama o sistema real. Foi escrita a partir da documentação oficial de cada API, mas **não foi testada contra os serviços reais**, porque o projeto não chegou a ser implantado. Antes de usar, valide cada chamada no seu ambiente.

A troca é feita por variável de ambiente: `HOLT_MODO=demo` (padrão) ou `HOLT_MODO=producao`. O resto do Holt só chama as funções de `holt/fontes.py` e não sabe qual versão está rodando.

| Sistema | Módulo | Na demo | Em produção |
|---|---|---|---|
| Power BI | `powerbi.py` | `powerbi/relatorios.json` e `historico_atualizacao.json` | APIs de admin de scanner (`admin/workspaces/getInfo`, `scanStatus`, `scanResult`) para as consultas de cada dataset. Para cada dataset, `groups/{grupo}/datasets/{dataset}/refreshes?$top=1` (status e erro em `serviceExceptionJson`) e `refreshSchedule` (atualização desligada) |
| Airflow | `airflow.py` | `airflow/execucoes.json` | API REST v1: última execução da DAG, tasks com falha e o log da task |
| Lake (Trino) | `lake.py` | `lake/frescor_tabelas.json` e `indicadores.json` | Consultas com usuário só de leitura: data máxima, linhas do último dia, taxa de nulos e histórico dos indicadores (pacote `trino`) |
| Data quality | `data_quality.py` | `data_quality/resultados.json` | Leitura da tabela de resultados das checagens no lake |
| GitHub | `github.py` | `github/prs.json` | API REST: PRs mesclados nos últimos dias e os arquivos alterados, com o diff |
| Jira | `jira.py` | `estado/jira.json` | API REST: criação de issue no projeto configurado |
| Slack (envio) | `slack.py` | `estado/slack.json` | `chat.postMessage` com o token do bot |
| Slack (recebimento) | `slack_app.py` | `chat.py`, pelo terminal | App com Bolt para Python em Socket Mode: mensagens diretas e menções |
| Claude | `investigador.py` | Diagnóstico por regras | API do Claude com o dossiê, ou Claude Code (`claude -p`) com os subagentes |
| Repositórios | `linhagem.py` | `dados_ficticios/consultas-lake` e `dags-lake` | Clones locais dos repositórios reais, atualizados com `git pull` |

## Configuração de produção

1. Copie `config_producao.exemplo.json` para `config_producao.json` e preencha: repositórios, workspaces, URL do Airflow, Trino, tabelas e indicadores monitorados, tabela do data quality e projeto do Jira.
2. Defina as credenciais como variáveis de ambiente, nunca no arquivo: `POWERBI_TOKEN`, `AIRFLOW_USUARIO`, `AIRFLOW_SENHA`, `TRINO_USUARIO`, `TRINO_SENHA`, `GITHUB_TOKEN`, `JIRA_EMAIL`, `JIRA_TOKEN`, `SLACK_BOT_TOKEN`, `SLACK_APP_TOKEN` e, para o modo de API, `ANTHROPIC_API_KEY`.
3. Instale os pacotes opcionais: `pip install trino slack_bolt anthropic`.
4. Coloque as duas DAGs de `orquestracao/dags_holt.py` no Airflow e suba o `slack_app.py` como serviço.

## Onde cada parte roda

| Parte | Onde |
|---|---|
| Varredura (de hora em hora) e lista (a cada 3 horas) | DAGs no Airflow da empresa |
| Bot | Serviço pequeno e sempre ligado, conectado ao Slack |
| Investigador | Máquina com o Claude Code e os repositórios clonados |

## Acessos (todos de leitura)

| Sistema | Acesso |
|---|---|
| GitHub | Token de leitura nos dois repositórios |
| Power BI | App no Azure com papel de leitor nos workspaces e APIs de admin habilitadas |
| Airflow | Usuário com papel de visualizador na API |
| Trino | Usuário só de leitura, com teto de dados por consulta |
| Jira | Permissão para criar cards num projeto |
| Slack | App instalado no workspace |
| Claude | Chave de API com limite mensal de gasto |
