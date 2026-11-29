-- Return only discrepancies between raw-arm aggregates and experiment projections.
WITH arm_totals AS (
    SELECT partition,
           COUNT(DISTINCT test_id) AS experiments,
           COUNT(*) AS arms,
           SUM(impressions) AS impressions,
           SUM(clicks) AS clicks
    FROM archive_arms
    GROUP BY partition
), test_totals AS (
    SELECT partition,
           COUNT(*) AS experiments,
           SUM(arm_count) AS arms,
           SUM(impressions) AS impressions,
           SUM(clicks) AS clicks
    FROM archive_tests
    GROUP BY partition
)
SELECT a.partition, a.experiments, a.arms, a.impressions, a.clicks
FROM arm_totals AS a
LEFT JOIN test_totals AS t ON t.partition = a.partition
WHERE t.partition IS NULL
   OR a.experiments <> t.experiments
   OR a.arms <> t.arms
   OR a.impressions <> t.impressions
   OR a.clicks <> t.clicks
UNION ALL
SELECT t.partition, t.experiments, t.arms, t.impressions, t.clicks
FROM test_totals AS t
LEFT JOIN arm_totals AS a ON a.partition = t.partition
WHERE a.partition IS NULL;
