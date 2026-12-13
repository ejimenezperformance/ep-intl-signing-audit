{{ config(severity='warn') }}
-- Born after the minimum-age cutoff (Aug 31 of period - 16), or very old for an amateur.
SELECT period, rank, name, birth_date, sfa_date, age_at_signing FROM {{ ref('gold_signings') }}
WHERE born_after_cutoff OR age_at_signing < 16 OR age_at_signing > 22
