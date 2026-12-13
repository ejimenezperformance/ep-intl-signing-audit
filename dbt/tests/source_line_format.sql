{{ config(severity='warn') }}
-- Source line with broken punctuation or a misspelled country (parsed by fallback / map).
SELECT period, rank, name, line_format, country_raw FROM {{ ref('gold_signings') }}
WHERE line_format <> 'standard' OR country_code_style = 'typo'
