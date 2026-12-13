{{ config(severity='warn') }}
-- Same player recorded under more than one name (ignoring accents and "Jr.").
SELECT period, rank, name, name_variants_in_tx FROM {{ ref('gold_signings') }} WHERE n_material_name_variants > 1
