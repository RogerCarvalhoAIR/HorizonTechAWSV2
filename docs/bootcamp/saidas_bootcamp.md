# SAIDAS DO DESAFIO BOOTCAMP SEP26

## Parte 0, Setup e leitura do corpus

Nessa seção, foi realizada a verificação da presença dos arquivos e suas respectivas leituras, levando à elaboração da evidência P0
Evidência P0
 doc_id   status  numero_palavras
POL-001  vigente              164
POL-002  vigente              136
POL-003  vigente              128
POL-004 revogada               90
POL-005  vigente              119
POL-006  vigente              117
POL-007  vigente              114
POL-008  vigente              119
POL-009  vigente              142
POL-010  vigente               92
POL-011  vigente              102
FAQ-001  vigente              145

## Parte 1, Chunking por seção
Total de chunks gerados: 46
Divisão de chunks por documento
doc_id
FAQ-001    6
POL-001    3
POL-002    4
POL-003    4
POL-004    3
POL-005    3
POL-006    4
POL-007    4
POL-008    4
POL-009    4
POL-010    3
POL-011    4

exemplo de um chunk gerado:
{'doc_id': 'POL-001',
 'titulo': 'Política de Onboarding',
 'nome_secao': 'Objetivo',
 'status': 'vigente',
 'texto_secao': 'Esta política define as etapas dos primeiros 30 dias de um novo colaborador na Horizonte Tech.'}
 
## Parte 2, Indexação com TF-IDF

forma da matriz TF-IDF gerada:
(46, 348)

### Frase justificativa: 
Deixei os chunks em letras minúsculas como dependência obrigatória do projeto,
optei por remover os acentos para facilitar a busca, para permitir que a palavra e o sentido possam
ser encontrados apesar de algum erro de digitação por ausência de acento. 
Mantive as stopwords para preservar as estruturas gramaticais das respostas.

## Parte 3, Recuperação top-k com regra de vigência
----------------------------------------
 *P01 Pergunta: Com quantos dias de antecedência devo solicitar minhas férias?
1º -> POL-002 | Seção: Como solicitar | Status: vigente | Score: 0.41
2º -> POL-002 | Seção: Venda de dias | Status: vigente | Score: 0.41
3º -> POL-002 | Seção: Direito a férias | Status: vigente | Score: 0.25
----------------------------------------
 *P02 Pergunta: Quantos dias por semana posso trabalhar de forma remota?
1º -> POL-005 | Seção: Regra de trabalho remoto | Status: vigente | Score: 0.53
2º -> FAQ-001 | Seção: Posso trabalhar remoto todos os dias? | Status: vigente | Score: 0.20
3º -> POL-008 | Seção: Entrevista de saída | Status: vigente | Score: 0.17
----------------------------------------
 *P10 Pergunta: Qual é a política de estacionamento da empresa?
1º -> POL-003 | Seção: Auxílio para trabalho remoto | Status: vigente | Score: 0.27
2º -> POL-008 | Seção: Aviso | Status: vigente | Score: 0.21
3º -> POL-001 | Seção: Objetivo | Status: vigente | Score: 0.18

## Parte 4, Resposta extrativa e regra de não encontrado
Menor score entre perguntas COM resposta: 0.31 (P04)
Maior score entre perguntas SEM resposta: 0.27 (P10)
Portanto, defini o threshold = 0.29 calculando a médias entre os dois valores.

### SAIDAS P02 E P10
--- P02 ---
PERGUNTA: Quantos dias por semana posso trabalhar de forma remota?
RESPOSTA: O colaborador pode trabalhar de forma remota em até 3 dias por semana. Os dias presenciais obrigatórios são terça-feira e quinta-feira.
FONTE: POL-005 | Política de Trabalho Híbrido (versão 2) | Seção: Regra de trabalho remoto
SCORE: 0.53
STATUS: encontrado

--- P10 ---
PERGUNTA: Qual é a política de estacionamento da empresa?
RESPOSTA: Não encontrei essa informação nas políticas vigentes. Procure a área de Pessoas e Cultura.
FONTE: nenhuma
SCORE: 0.27
STATUS: nao_encontrado
## Parte 5, Avaliação com gabarito

### Tabela com pergunta_id, doc_esperado, doc_retornado_1, score, STATUS e acerto (sim ou não)
| Pergunta | Documento esperado | Documento retornado | Score | Status         | Acerto |
| -------- | ------------------ | ------------------- | ----: | -------------- | ------ |
| P01      | POL-002            | POL-002             |  0,41 | encontrado     | sim    |
| P02      | POL-005            | POL-005             |  0,53 | encontrado     | sim    |
| P03      | POL-003            | POL-003             |  0,56 | encontrado     | sim    |
| P04      | POL-006            | POL-006             |  0,31 | encontrado     | sim    |
| P05      | POL-009            | POL-009             |  0,33 | encontrado     | sim    |
| P06      | POL-007            | POL-007             |  0,50 | encontrado     | sim    |
| P07      | POL-008            | POL-008             |  0,39 | encontrado     | sim    |
| P08      | POL-009            | POL-009             |  0,47 | encontrado     | sim    |
| P09      | POL-010            | POL-010             |  0,32 | encontrado     | sim    |
| P10      | nao_encontrado     | POL-003             |  0,27 | nao_encontrado | sim    |
### HITS E STATUS
Hit@1 médio (9 perguntas com resposta): 1.00
Hit@3 médio (9 perguntas com resposta): 1.00
P10: STATUS devolvido = nao_encontrado -> acerto

### Todas as saídas
--- P01 ---
PERGUNTA: Com quantos dias de antecedência devo solicitar minhas férias?
RESPOSTA: A solicitação é feita no portal de Pessoas e Cultura com antecedência mínima de 30 dias em relação ao início das férias. O gestor direto aprova ou recusa em até 5 dias úteis.
FONTE: POL-002 | Política de Férias | Seção: Como solicitar
SCORE: 0.41
STATUS: encontrado

--- P02 ---
PERGUNTA: Quantos dias por semana posso trabalhar de forma remota?
RESPOSTA: O colaborador pode trabalhar de forma remota em até 3 dias por semana. Os dias presenciais obrigatórios são terça-feira e quinta-feira.
FONTE: POL-005 | Política de Trabalho Híbrido (versão 2) | Seção: Regra de trabalho remoto
SCORE: 0.53
STATUS: encontrado

--- P03 ---
PERGUNTA: Qual é o valor do vale-refeição por dia?
RESPOSTA: O valor do vale-refeição é de 40 reais por dia útil trabalhado. O crédito é feito no primeiro dia útil de cada mês.
FONTE: POL-003 | Política de Benefícios | Seção: Vale-refeição
SCORE: 0.56
STATUS: encontrado

--- P04 ---
PERGUNTA: Qual é o prazo para enviar uma nota fiscal de reembolso?
RESPOSTA: A nota fiscal deve ser enviada no portal Financeiro em até 15 dias corridos após a data da despesa. Notas enviadas fora do prazo não são reembolsadas.
FONTE: POL-006 | Política de Reembolso de Despesas | Seção: Prazo para envio
SCORE: 0.31
STATUS: encontrado

--- P05 ---
PERGUNTA: Qual é o tamanho mínimo da senha corporativa?
RESPOSTA: As senhas devem ter no mínimo 12 caracteres, com letras, números e símbolos. A troca de senha é obrigatória a cada 180 dias.
FONTE: POL-009 | Política de Segurança da Informação | Seção: Senhas
SCORE: 0.33
STATUS: encontrado

--- P06 ---
PERGUNTA: Em quais meses acontece a avaliação de desempenho?
RESPOSTA: A avaliação de desempenho ocorre duas vezes por ano, nos meses de junho e dezembro.
FONTE: POL-007 | Política de Avaliação de Desempenho | Seção: Ciclo
SCORE: 0.50
STATUS: encontrado

--- P07 ---
PERGUNTA: Em quantos dias devo devolver o notebook após o desligamento?
RESPOSTA: O colaborador deve devolver notebook, monitor, cadeira e crachá em até 5 dias úteis após o último dia de trabalho. A devolução é agendada com o time de TI.
FONTE: POL-008 | Política de Desligamento | Seção: Devolução de equipamentos
SCORE: 0.39
STATUS: encontrado

--- P08 ---
PERGUNTA: Posso colocar dados de clientes em uma ferramenta de inteligência artificial externa?
RESPOSTA: É proibido inserir dados de clientes, dados pessoais ou código-fonte proprietário em ferramentas de inteligência artificial externas sem aprovação prévia da área de Segurança da Informação. O pedido de aprovação é feito por chamado no portal de TI.
FONTE: POL-009 | Política de Segurança da Informação | Seção: Uso de ferramentas de inteligência artificial externas
SCORE: 0.47
STATUS: encontrado

--- P09 ---
PERGUNTA: Qual é o orçamento anual de treinamento por colaborador?
RESPOSTA: Cada colaborador tem um orçamento anual de 2000 reais para treinamentos. O saldo não utilizado não é transferido para o ano seguinte.
FONTE: POL-010 | Política de Treinamento e Desenvolvimento | Seção: Orçamento
SCORE: 0.32
STATUS: encontrado

--- P10 ---
PERGUNTA: Qual é a política de estacionamento da empresa?
RESPOSTA: Não encontrei essa informação nas políticas vigentes. Procure a área de Pessoas e Cultura.
FONTE: nenhuma
SCORE: 0.27
STATUS: nao_encontrado

### Análise de erro

Escolhi a P04, que ficou mais perto do threshold: o score foi aproximadamente 0,31 contra 0,29, uma folga de só 0,02, e um threshold um pouco maior a classificaria como nao_encontrado.
Provavelmente a causa é que o TF-IDF compara palavras exatas: a pergunta usa "enviar" e "reembolso", e o chunk traz "enviada" e "reembolsadas", então só coincidem "prazo", "nota" e "fiscal".
Para corrigir, testaria TfidfVectorizer(analyzer="char_wb", ngram_range=(3,5)), que compara pedaços de palavras e deve aproximar as formas "enviar" e "enviada".
Como essa mudança altera os scores de todas as perguntas, seria preciso recalcular o menor score com resposta e o da P10 e definir um novo threshold antes de adotá-la.