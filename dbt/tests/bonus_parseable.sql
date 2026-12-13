{{ config(severity='error') }}
-- Bonus present but not in a clean full-precision format.
SELECT period, rank, name, bonus_raw, bonus_format FROM {{ ref('gold_signings') }}
WHERE bonus_format IN ('malformed', 'missing_dollar_sign')
