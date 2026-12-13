{{ config(severity='error') }}
-- 2026 pages embed the MLBAM id in each prospect link: the name matcher must agree with it.
SELECT period, rank, name, html_mlbam_id, mlbam_id FROM {{ ref('gold_signings') }}
WHERE html_mlbam_id IS NOT NULL AND (mlbam_id IS NULL OR CAST(mlbam_id AS BIGINT) <> CAST(html_mlbam_id AS BIGINT))
