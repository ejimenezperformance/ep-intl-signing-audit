"""What does 2024-style rounding cost a front office, in dollars?

Counterfactual: take the exact bonuses published for 2025-2026 (full precision),
re-report them the way the 2024 tracker did, and measure how far each team's
tracked Top 50 spend moves, in dollars and as a share of its bonus pool.

2024 reporting style, read off the 2024 page itself:
  >= $1M  -> millions with up to two decimals, i.e. nearest $50,000
             ("$1.85 million", "$2.7 million")
  <  $1M  -> nearest $1,000 ("$998K", "$648K")

Pools come from the tier tables on the 2025 and 2026 MLB.com pages.
"""
import re
from pathlib import Path

import numpy as np
import pandas as pd
from bs4 import BeautifulSoup

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "output"

ABBR = {
    "ARI": "Arizona Diamondbacks", "AZ": "Arizona Diamondbacks", "ATH": "Athletics",
    "ATL": "Atlanta Braves", "BAL": "Baltimore Orioles", "BOS": "Boston Red Sox",
    "CHC": "Chicago Cubs", "CWS": "Chicago White Sox", "CIN": "Cincinnati Reds",
    "CLE": "Cleveland Guardians", "COL": "Colorado Rockies", "DET": "Detroit Tigers",
    "HOU": "Houston Astros", "KC": "Kansas City Royals", "LAA": "Los Angeles Angels",
    "LAD": "Los Angeles Dodgers", "MIA": "Miami Marlins", "MIL": "Milwaukee Brewers",
    "MIN": "Minnesota Twins", "NYM": "New York Mets", "NYY": "New York Yankees",
    "PHI": "Philadelphia Phillies", "PIT": "Pittsburgh Pirates", "SD": "San Diego Padres",
    "SEA": "Seattle Mariners", "SF": "San Francisco Giants", "STL": "St. Louis Cardinals",
    "TB": "Tampa Bay Rays", "TEX": "Texas Rangers", "TOR": "Toronto Blue Jays",
    "WSH": "Washington Nationals",
}


def round_2024_style(x):
    return round(x / 50_000) * 50_000 if x >= 1_000_000 else round(x / 1_000) * 1_000


def pools(year):
    html = (ROOT / "data" / "raw" / "html" / f"signing_day_{year}.html").read_text(encoding="utf-8")
    txt = "\n".join(p.get_text("\n", strip=True) for p in
                    BeautifulSoup(html, "html.parser").select("div.story-part.markdown"))
    rows = []
    for m in re.finditer(r"\$(\d,\d{3},\d{3})\s+((?:[A-Z]{2,3}(?:,\s*)?)+)", txt):
        amount = int(m.group(1).replace(",", ""))
        for ab in re.findall(r"[A-Z]{2,3}", m.group(2)):
            if ab in ABBR:
                rows.append({"period": year, "team_full": ABBR[ab], "pool_usd": amount})
    df = pd.DataFrame(rows).drop_duplicates(["period", "team_full"])
    assert len(df) == 30, f"{year}: parsed {len(df)} pools, expected 30"
    return df


def run():
    g = pd.read_csv(OUT / "gold_signings.csv")
    exact = g[(g.period.isin([2025, 2026])) & (g.bonus_format == "full")].copy()
    exact = exact[exact.name != "Roki Sasaki"]  # pro from NPB; outside the amateur pool logic
    exact["bonus_2024_style"] = exact.bonus_usd.apply(round_2024_style)
    exact["abs_err"] = (exact.bonus_2024_style - exact.bonus_usd).abs()
    exact["ends_in_x7500"] = exact.bonus_usd.mod(10_000).eq(7_500)

    team = (exact.groupby(["period", "team_full"])
            .agg(n=("name", "size"), exact_total=("bonus_usd", "sum"),
                 rounded_total=("bonus_2024_style", "sum"))
            .reset_index())
    team["net_err"] = team.rounded_total - team.exact_total
    team = team.merge(pd.concat([pools(2025), pools(2026)]), on=["period", "team_full"])
    team["net_err_pct_pool"] = 100 * team.net_err / team.pool_usd

    summary = {
        "bonuses (2025-26, exact, excl. Sasaki)": len(exact),
        "share changed by 2024-style rounding": exact.abs_err.gt(0).mean(),
        "share ending in $7,500 (priced just under a round number)": exact.ends_in_x7500.mean(),
        "mean absolute error per bonus ($)": exact.abs_err.mean(),
        "max absolute error per bonus ($)": exact.abs_err.max(),
        "team-seasons": len(team),
        "median |team error| ($)": team.net_err.abs().median(),
        "max |team error| ($)": team.net_err.abs().max(),
        "max |team error| (% of pool)": team.net_err_pct_pool.abs().max(),
    }
    exact[["period", "rank", "name", "team_full", "bonus_usd", "bonus_2024_style", "abs_err",
           "ends_in_x7500"]].to_csv(OUT / "impact_bonus_level.csv", index=False)
    team.sort_values("net_err", key=np.abs, ascending=False).to_csv(
        OUT / "impact_team_level.csv", index=False)
    pd.Series(summary).to_csv(OUT / "impact_summary.csv", header=["value"])
    return exact, team, summary


if __name__ == "__main__":
    e, t, s = run()
    for k, v in s.items():
        print(f"{k:60s} {v:,.3f}" if isinstance(v, float) else f"{k:60s} {v}")
    print(t.sort_values("net_err", key=np.abs, ascending=False).head(8).to_string(index=False))
