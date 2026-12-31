# Reflexão

### Por que citar a FONTE? 

É importante citar a fonte para que o colaborador possa conferir no documento original e regra e tenha a consciência de onde ela veio. Em um ambiente empresarial, um assistente que responde sem citar pode implicar que as pessoas a confiem às cegas. Se, por acaso, alguma regra estiver desatualizada, como os 2 dias remotos da POL-004 revogada em vez dos 3 da POL-005, ninguém consegue perceber o erro. Isso pode gerar decisões erradas, conflitos com o gestor e até problemas trabalhistas.

###  Decisão mais difícil Foi o threshold
 Os scores das perguntas com resposta e da P10 (sem resposta) ficaram muito próximos: o menor score com resposta foi 0,31 (P04) e o maior sem resposta foi 0,27 (P10). Escolhi 0,29, a média dos dois, mas a folga é de apenas 0,02 sobre a P04 e 0,02 sobre a P10. Também testei o efeito das stopwords: mantê-las não alterou Hit@1 nem Hit@3, então optei por não removê-las, para não perder termos como "até" e "acima", que carregam regra. Reconheço que o valor foi calibrado nas mesmas 10 perguntas do gabarito e pode não se sustentar com perguntas novas.

### Com um LLM na Parte 4 
com uma LLM, poderia ser utilizado para reformular a resposta com base nos chunks recuperados, assim, podendo ser reescrita de forma mais natural e combinando mais de uma seção. Outro possível risco adicional seria a alucinação: o modelo pode reescrever a regra com um número ou uma condição levemente diferente, ou inventar uma resposta para a P10, e a resposta pareceria confiável mesmo assim. Por isso eu manteria a citação da FONTE, restringiria o prompt aos chunks recuperados e manteria a regra de "não encontrado".