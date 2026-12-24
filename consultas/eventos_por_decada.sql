-- Quantos fatos datados há por década e por tipo de fato
SELECT CAST(FLOOR(EXTRACT(YEAR FROM data) / 10) * 10 AS INT64) AS decada, tipo_evento, COUNT(*) AS eventos
FROM evento
GROUP BY decada, tipo_evento
ORDER BY decada, tipo_evento
