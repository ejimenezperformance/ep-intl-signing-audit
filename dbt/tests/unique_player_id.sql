{{ config(severity='error') }}
-- One MLBAM id must not be matched to two different Pipeline entries.
SELECT mlbam_id, count(*) AS n, string_agg(name, ' | ') AS names
FROM {{ ref('gold_signings') }} WHERE mlbam_id IS NOT NULL GROUP BY 1 HAVING count(*) > 1
