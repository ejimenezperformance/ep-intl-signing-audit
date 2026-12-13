-- Gold: one row per Pipeline entry with audit flags.
select
    s.*,
    -- country: separate naming conventions and definitions from real conflicts
    case
        when country_norm is null or birth_country_norm is null then 'not_comparable'
        when country_norm = birth_country_norm then 'agree'
        when country_norm = 'South Korea' and birth_country_norm = 'Republic of Korea' then 'naming_convention'
        when birth_country_norm = 'USA' then 'born_in_usa_represents_other'
        else 'conflict'
    end as country_check,
    case
        when team_full is null and first_sfa_any_date is not null
             and year(first_sfa_any_date) = period then 'stale_signed_same_period'
        when team_full is null and first_sfa_any_date is not null then 'signed_later_period'
        when team_full is null then 'no_signing_found'
        when sfa_team is null then 'not_comparable'
        when team_full = sfa_team then 'agree'
        else 'conflict'
    end as team_check
from {{ ref('stg_signings') }} as s
