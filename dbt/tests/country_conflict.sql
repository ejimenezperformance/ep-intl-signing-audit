{{ config(severity='warn') }}
-- Country listed by Pipeline differs from birth country in the Stats API.
SELECT period, rank, name, country_raw, birth_country_raw, country_check
FROM {{ ref('gold_signings') }} WHERE country_check IN ('conflict', 'born_in_usa_represents_other', 'naming_convention')
