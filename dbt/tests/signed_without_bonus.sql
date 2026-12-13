{{ config(severity='warn') }}
-- Team reported but bonus missing.
SELECT period, rank, name, team FROM {{ ref('gold_signings') }}
WHERE team IS NOT NULL AND bonus_usd IS NULL
