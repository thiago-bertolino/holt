# Decisões de projeto

**1. Detecção sem IA, investigação com IA.**
A varredura, o agrupamento e o atendimento ao usuário são regras e scripts comuns: rodam toda hora, saem sempre iguais e não custam nada. A IA entra só onde o caminho não é conhecido de antemão: investigar a causa raiz quando o analista pede.

**2. Agrupar pela causa raiz.**
Quando uma tabela da gold quebra, dezenas de relatórios falham juntos. Investigar um por um multiplicaria o custo e encheria o canal de mensagens. Um incidente por causa, com a lista de relatórios afetados.

**3. Mapa de linhagem calculado antes.**
O agente não redescobre a linhagem a cada investigação: consulta um mapa montado por script a partir dos repositórios. Isso deixa a investigação mais rápida e mais barata, e o mapa tem valor sozinho ("se esta tabela parar, quais relatórios quebram?").

**4. Núcleo permanente e adaptador de BI substituível.**
Só uma parte pequena conhece o Power BI. Se a empresa trocar de ferramenta, o resto continua igual.

**5. Somente leitura em tudo.**
O Holt não reexecuta DAG, não dispara atualização e não reverte PR. Ele diagnostica e sugere. A decisão é do analista. Isso reduz o risco e facilita a liberação dos acessos.

**6. Usuário final sem IA e sem prazo.**
Perguntas fora do escopo recebem resposta padrão. O bot confirma que o problema é conhecido, mas não promete prazo, porque não é ele quem corrige.

**7. Claude Code com subagentes para investigar.**
A investigação precisa ler os dois repositórios, seguir a linhagem e cruzar com logs e PRs. O Claude Code já traz o loop e as ferramentas de leitura. Os subagentes separam as tarefas (mapear a linhagem, investigar) e limitam as ferramentas a leitura.
