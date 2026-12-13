{{ config(severity='warn') }}
-- Matched player has no FanGraphs ID in the Chadwick register.
SELECT period, rank, name, mlbam_id FROM {{ ref('gold_signings') }}
WHERE match_status = 'matched' AND NOT has_fangraphs_id
