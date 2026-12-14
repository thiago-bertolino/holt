# Lake fictício do Holt

Esta pasta simula o ambiente de dados que o Holt monitora. Tudo aqui é fictício.

## Repositórios
- consultas-lake/: queries que geram as tabelas. silver/ e gold/. O arquivo tem o nome da tabela que gera.
  Arquivos incremental_<tabela>.sql são auxiliares da mesma tabela.
- dags-lake/: DAGs do Airflow. O arquivo da DAG (dags/) importa o config (configs/), e o config cita
  o SQL pelo campo path_query e a tabela pelo athena_table_name. Tabelas dtb_ vêm da DAG DI-RDS-1,
  com a origem no campo origem.

## Convenções
- Prefixos: dtb_ bronze, dts_ silver, dtg_ gold.
- Placeholders entre chaves ({run_since}) são preenchidos pela DAG. Um nome errado quebra a carga.

## Outras fontes (JSON que simulam as APIs)
- powerbi/: relatórios, consultas de cada dataset e histórico de atualização.
- airflow/execucoes.json: última execução de cada DAG, com o log da falha.
- lake/frescor_tabelas.json: data mais recente e nulos de cada tabela (simula consultas no Trino).
- github/prs.json: PRs mesclados recentemente, com o diff.

## Regras
- Só leia. Nunca altere arquivos desta pasta.
