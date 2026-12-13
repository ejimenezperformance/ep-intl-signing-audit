{{ config(severity='warn') }}
-- Pipeline shows no team, but the Stats API has a signing transaction.
SELECT period, rank, name, first_sfa_any_date, first_sfa_any_team, team_check
FROM {{ ref('gold_signings') }} WHERE team_check IN ('stale_signed_same_period', 'signed_later_period')
