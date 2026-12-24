-- Quantos itens há de cada natureza e domínio
SELECT natureza, dominio, COUNT(*) AS itens
FROM item
GROUP BY natureza, dominio
ORDER BY natureza, dominio
