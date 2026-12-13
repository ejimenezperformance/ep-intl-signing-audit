{{ config(severity='error') }}
-- Pipeline team differs from the team on the first signing transaction.
SELECT period, rank, name, team_full, sfa_team FROM {{ ref('gold_signings') }} WHERE team_check = 'conflict'
