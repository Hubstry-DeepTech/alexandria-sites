-- Quantas afirmações confirmadas de cada campo têm ao menos uma fonte primária
SELECT a.alvo, a.estado, COUNT(DISTINCT CONCAT(a.item_id, '/', CAST(a.ordem AS STRING))) AS afirmacoes,
  COUNT(DISTINCT CASE WHEN f.tipo_fonte = 'primaria' THEN CONCAT(a.item_id, '/', CAST(a.ordem AS STRING)) END) AS com_fonte_primaria
FROM afirmacao AS a
LEFT JOIN evidencia AS e ON e.item_id = a.item_id AND e.afirmacao = a.ordem
LEFT JOIN fonte AS f ON f.fonte_id = e.fonte_id
GROUP BY a.alvo, a.estado
ORDER BY a.alvo, a.estado
