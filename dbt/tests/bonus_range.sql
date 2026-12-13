{{ config(severity='error') }}
-- Implausible bonus values for a Top 50 amateur (below $10K or above $10M).
SELECT period, rank, name, bonus_usd FROM {{ ref('gold_signings') }}
WHERE bonus_usd IS NOT NULL AND (bonus_usd < 10000 OR bonus_usd > 10000000)
