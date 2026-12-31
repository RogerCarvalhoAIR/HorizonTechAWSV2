
-- 1. Documentos vigentes.
--    Uso: entender o escopo do corpus antes de qualquer consulta.
--    Dados varridos medidos: 730 bytes.
SELECT
    doc_id,
    titulo,
    status
FROM horizontech.documentos
WHERE status = 'vigente'
ORDER BY doc_id;


-- 2. Junta as duas tabelas: quantas seções cada documento vigente tem.
--    Uso: cobertura de cada política.
--    Dados varridos medidos: 958 bytes.
SELECT
    d.doc_id,
    d.titulo,
    COUNT(c.doc_id) AS total_secoes
FROM horizontech.documentos d
JOIN horizontech.chunks c
    ON d.doc_id = c.doc_id
WHERE d.status = 'vigente'
GROUP BY d.doc_id, d.titulo
ORDER BY total_secoes DESC;


-- 3. Contagem de chunks por status (reconciliação com a origem).
--    Uso: comparar com as 46 seções do corpus.
--    Dados varridos medidos: 0 bytes (resolvido pelo metadado das partições).
SELECT
    status,
    COUNT(*) AS total_chunks
FROM horizontech.chunks
GROUP BY status
ORDER BY status;


-- 4. Mesma consulta COM filtro de partição.
--    Uso: medir o efeito da partição sobre os dados varridos.
--    Dados varridos medidos: 4.057 bytes.
SELECT
    COUNT(texto)
FROM horizontech.chunks
WHERE status = 'vigente';


-- 5. Mesma consulta SEM filtro de partição.
--    Dados varridos medidos: 4.652 bytes.
SELECT
    COUNT(texto)
FROM horizontech.chunks;
