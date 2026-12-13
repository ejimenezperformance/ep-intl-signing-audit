{{ config(severity='error') }}
-- Each (period, rank) appears once.
SELECT period, rank, count(*) AS n FROM {{ ref('gold_signings') }} GROUP BY 1, 2 HAVING count(*) > 1
