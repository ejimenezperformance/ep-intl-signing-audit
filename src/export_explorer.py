"""Build docs/index.html: a self-serve explorer for scouts and coordinators.

Reads the Gold table and the field-reliability results, turns every audit flag
into a plain-language issue key, and embeds the data in one HTML file
(no server, no install: open it or publish it with GitHub Pages).
"""
import json
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "output"
DOCS = ROOT / "docs"
DOCS.mkdir(exist_ok=True)


def issues(r):
    out = []
    if r.match_status != "matched":
        out.append("not_found")
    if r.team_check in ("stale_signed_same_period", "signed_later_period"):
        out.append("stale")
    if r.bonus_format == "missing":
        out.append("no_bonus")
    elif r.bonus_format in ("abbrev_million", "abbrev_K"):
        out.append("rounded")
    elif r.bonus_format in ("malformed", "missing_dollar_sign"):
        out.append("bonus_typo")
    if r.country_check in ("conflict", "born_in_usa_represents_other", "naming_convention"):
        out.append("country")
    if pd.notna(r.n_material_name_variants) and r.n_material_name_variants > 1:
        out.append("names")
    if r.match_status == "matched" and pd.notna(r.pos_group_b) and r.pos_group_a != r.pos_group_b:
        out.append("position")
    return out


def first(*vals):
    """First value that is not None/NaN (pandas NaN is truthy, so `a or b` is wrong)."""
    for v in vals:
        if v is not None and not (isinstance(v, float) and pd.isna(v)):
            return v
    return None


def clean(v):
    if v is None or (isinstance(v, float) and pd.isna(v)):
        return None
    return v


def build():
    g = pd.read_csv(OUT / "gold_signings.csv")
    rel = pd.read_csv(OUT / "field_reliability.csv")
    rows = []
    for r in g.itertuples():
        team = r.team_full if pd.notna(r.team_full) else (
            r.first_sfa_any_team if r.team_check in ("stale_signed_same_period", "signed_later_period") else None)
        age = r.age_at_signing
        rows.append({k: clean(v) for k, v in {
            "y": int(r.period), "rk": int(r.rank), "n": r.name, "pos": r.position,
            "pg": r.pos_group_a, "pg_now": r.pos_group_b, "api_pos": None,
            "ctry": r.country_norm, "ctry_raw": r.country_raw, "birth": r.birth_country_norm,
            "team": team, "team_pipe": r.team_full, "team_api": first(r.sfa_team, r.first_sfa_any_team),
            "sfa": first(r.sfa_date, r.first_sfa_any_date),
            "bonus": None if pd.isna(r.bonus_usd) else int(r.bonus_usd),
            "bonus_raw": r.bonus_raw, "bfmt": r.bonus_format,
            "age": None if pd.isna(age) else round(float(age), 1),
            "id": None if pd.isna(r.mlbam_id) else int(r.mlbam_id),
            "api_name": r.api_name, "variants": r.name_variants_in_tx,
            "iss": issues(r),
        }.items()})
    data = {"rows": rows,
            "rel": rel[["field", "n", "pass_rate", "ci_low", "ci_high", "verdict"]].to_dict("records")}
    tpl = (ROOT / "src" / "explorer_template.html").read_text(encoding="utf-8")
    payload = json.dumps(data, ensure_ascii=False, separators=(",", ":")).replace("</", "<\\/")
    html = tpl.replace("/*__DATA__*/null", payload)
    (DOCS / "index.html").write_text(html, encoding="utf-8")
    print(DOCS / "index.html", f"{len(html)/1024:.0f} KB", len(rows), "rows")


if __name__ == "__main__":
    build()
