-- Descriptive package composition; no causal conclusion is implied.
WITH composition AS (
    SELECT test_id,
           COUNT(DISTINCT headline) AS headlines,
           COUNT(DISTINCT image_id) AS images,
           SUM(image_id = '') AS missing_image_ids
    FROM archive_arms
    GROUP BY test_id
)
SELECT CASE
           WHEN missing_image_ids > 0 THEN 'missing image identity'
           WHEN headlines = 1 AND images > 1 THEN 'same headline, multiple image IDs'
           WHEN headlines > 1 AND images = 1 THEN 'multiple headlines, same image ID'
           WHEN headlines > 1 AND images > 1 THEN 'headlines and image IDs both vary'
           ELSE 'same headline and image ID'
       END AS package_composition,
       COUNT(*) AS experiments
FROM composition
GROUP BY package_composition
ORDER BY experiments DESC;
