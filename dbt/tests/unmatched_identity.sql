{{ config(severity='warn') }}
-- Pipeline entry that could not be tied to one Stats API person.
SELECT period, rank, name, team, match_status FROM {{ ref('gold_signings') }} WHERE match_status <> 'matched'
