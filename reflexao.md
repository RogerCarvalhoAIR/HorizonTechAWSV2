# Reflexão — Desafio 1: do dado ao assistente na nuvem

As três perguntas da seção 7 do enunciado.

---

## 1. Qual decisão técnica você mudaria se fizesse o desafio de novo? Por quê?

A decisão da idempotência.

Hoje ela funciona assim: cada arquivo processado ganha um marcador em
`raw/_processed/`, com o hash sha256 do conteúdo dentro. Quando o evento do S3 dispara
de novo, a função lê o marcador, compara o hash e, se for o mesmo, não faz nada.

Funciona, e o log prova isso. Mas cria um estado paralelo. O `raw/` deveria ter só o
dado original, e agora tem um livro-razão que eu escrevo à mão dentro dele. Se o
marcador e o destino divergirem, ninguém percebe sem uma conferência.

Se refizesse, tentaria derives a idempotência do próprio dado, sem marcador nenhum. A
ideia mais simples seria gravar cada chunk numa tabela de controle no Glue, ou usar uma
chave que já exista no destino. O ganho é concreto: a reconciliação da Parte 3 deixaria
de ser uma conferência à parte e passaria a ser consequência de como o dado foi gravado.

Mas o motivo que me faz mudar é outro, e é mais chato. Eu escrevi a função usando
`head_object` para checar o marcador, achando que o S3 responderia 404 quando o objeto
não existisse. Não responde. Sem `s3:ListBucket` na política, o S3 devolve **403**, e a
função ficou sem distinguir "ainda não existe" de "eu não tenho permissão". A primeira
execução quebrou com `AccessDenied` em todos os uploads.

O que me incomoda é o método. Eu não reduzi permissão porque tinha medido o quanto era
necessário. Reduzi porque "menos permissões" me parecia melhor. E só descobri o
problema porque o sistema quebrou, não porque eu tinha testado. Se refizesse, eu
testaria essa fronteira (403 contra 404) antes de escolher como checar o marcador, e
não depois.

A segunda coisa que eu mudaria é o timeout da Lambda. Deixei 10 segundos depois de
começar com 30, sem medir nada. A execução real gasta uns 300 ms por arquivo, então
10 s é folga de sobra. Mexer em número sem medir é justamente o que eu critiquei no
resto do projeto.

## 2. Em qual pergunta de perguntas_gabarito.csv a resposta gerada foi pior que a extrativa? O que explica a diferença?

A P07 — "Em quantos dias devo devolver o notebook após o desligamento?".

A extrativa devolve a seção inteira:

> O colaborador deve devolver notebook, monitor, cadeira e crachá em até 5 dias úteis após
> o último dia de trabalho. A devolução é agendada com o time de TI.

A gerada devolve:

> "O colaborador deve devolver notebook... em até 5 dias úteis após o último dia de trabalho."

O número que a pergunta pede está certo em ambas: 5 dias úteis. O gabarito também
conferir. O que a versão gerada perde é o inventário (monitor, cadeira, crachá) e o
procedimento (agendar com o time de TI).

A causa está no prompt. Ele pedia "uma frase curta", e o trecho da seção "Devolução de
equipamentos" é uma frase que carrega duas coisas ao mesmo tempo: uma lista de itens e
uma regra de prazo. Pedir uma frase curta ali significa cortar. Não é alucinação —
nenhuma das 10 respostas geradas inventou número, prazo ou regra que não estivesse no
trecho. É perda de cobertura por compressão.

Tem um detalhe que só apareceu porque eu li a resposta com calma: o modelo colocou
reticências ("notebook...") para marcar o corte. Ele tentou caber a lista em uma frase
curta e sinalizou o que ficou de fora. Nas perguntas em que o trecho tinha uma
informação só, o mesmo prompt deu a resposta completa — a P03 (vale-refeição) e a P09
(orçamento) saíram inteiras. Então o problema é o formato do trecho, não o prompt
inteiro.

A correção seria pedir ao modelo que preserve os itens enumerados quando eles
existirem no trecho, e não só encurtar. Se eu fizesse de novo, testaria isso na P07
antes de rodar as dez perguntas — em vez de rodar as dez, ver o problema e só então
ajustar.

## 3. Qual permissão você removeu ou reduziu durante o desafio? O que mudou?

Duas coisas: uma na direção esperada, outra contra.

Na direção esperada, comecei com quatro statements na política da Role:
`WriteLambdaLogs`, `ReadRawObjects`, `ListProcessedPrefix` (que era `s3:ListBucket` com
condição em `raw/_processed/*`) e `WriteProcessedMarker`. Achei que o `ListBucket`
servia só para checar o marcador, e troquei por uma leitura direta do marcador com
`GetObject` — o `head_object` devolveria 404 se ele não existisse. O resultado foram
três statements, e a função nunca listava o bucket.

**O que mudou: a redução não se pagou, e eu descobri isso por um erro de execução.**
Sem `s3:ListBucket`, o S3 devolve 403 em vez de 404 para um objeto inexistente. A
função não distinguia "ainda não processado" de "sem permissão" e quebrava em todo
upload — o log mostrou `AccessDenied` em 25 execuções seguidas.

A solução foi reverter parte da decisão. A política voltou a ter quatro statements, e o
`s3:ListBucket` voltou junto, com a condição `s3:prefix = raw/_processed/*`, que limita a
listagem ao prefixo dos marcadores. O `GetObject` no marcador continua lá, dentro do
bloco `ReadRawObjects`.

A lição, que é a resposta honesta para esta pergunta: eu não reduzi permissão porque
fui medindo o quanto era realmente necessário. Reduzi porque "menos permissões" me
parecia melhor, e só testei a fronteira quando o sistema quebrou. O teste de acesso
negado da Parte 0 teria mostrado antes, se eu o tivesse rodado com a versão final da
política em vez de com uma versão intermediária.

A versão que está no repositório hoje é melhor do que eu tinha planejado, porque tem a
condição do prefixo. Mas a sequência — reduzir, quebrar, reintroduzir — mostra que a
redução foi apressada.

A outra mudança foi no `s3:GetObject` da zona raw, e aqui foi um aumento: a função
passou a baixar o objeto inteiro para calcular o sha256, em vez de ler só o cabeçalho.
Foi deliberado. Sem o hash, um reprocessamento do mesmo nome com conteúdo diferente
passaria despercebido, e a idempotência seria só por nome de arquivo.

O ganho é a idempotência de verdade. A perda é que o `GetObject` agora traz o corpo
inteiro para dentro da função. Com arquivos de centenas de bytes isso é irrelevante;
com um arquivo grande, seria o custo dominante do Lambda.

---

## Uma nota sobre o processo

Escrevi esta reflexão depois de conferir cada afirmação contra a conta. Em três pontos o
que eu tinha escrito no `saidas.md` não batia com o que estava rodando: o nome do
database no catálogo (`horizontech`, não `default`), o número de linhas de idempotência
nos logs (14, não 13, por causa de um reenvio meu) e os bytes varridos pelo Athena
(medidos, não estimados).

O padrão é o mesmo: documento primeiro, executo depois, e o documento fica para trás.
Registrar a evidência depois de executar, e reler o documento contra a saída real, foi o
que revelou essas diferenças. Vale para a reflexão e vale para a entrega.
