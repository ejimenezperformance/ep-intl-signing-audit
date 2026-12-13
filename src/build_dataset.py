"""Build the cross-source international signings table (Bronze -> Silver).

Bronze: raw Pipeline list (A), cached Stats API JSON (B), Chadwick register (C).
Silver: one row per Pipeline entry, with parsed fields from A, the matched
        player record from B, and the ID crosswalk flag from C.

Matching never uses the fields being audited (team, country, position, bonus):
only name similarity, age window and the existence of a signing transaction
in the period year. Otherwise the audit would be circular.
"""
import difflib
import json
import re
from datetime import date
from pathlib import Path

import pandas as pd

from pull_data import CACHE, RAW, ascii_name, slug

ROOT = Path(__file__).resolve().parents[1]
PROC = ROOT / "data" / "processed"
PROC.mkdir(parents=True, exist_ok=True)

TEAM_MAP = {
    "Angels": "Los Angeles Angels", "Astros": "Houston Astros",
    "Athletics": "Athletics", "A's": "Athletics", "Blue Jays": "Toronto Blue Jays",
    "Braves": "Atlanta Braves", "Brewers": "Milwaukee Brewers",
    "Cardinals": "St. Louis Cardinals", "Cubs": "Chicago Cubs",
    "D-backs": "Arizona Diamondbacks", "Dodgers": "Los Angeles Dodgers",
    "Giants": "San Francisco Giants", "Guardians": "Cleveland Guardians",
    "Mariners": "Seattle Mariners", "Marlins": "Miami Marlins",
    "Mets": "New York Mets", "Nationals": "Washington Nationals",
    "Orioles": "Baltimore Orioles", "Padres": "San Diego Padres",
    "Phillies": "Philadelphia Phillies", "Pirates": "Pittsburgh Pirates",
    "Rangers": "Texas Rangers", "Rays": "Tampa Bay Rays", "Red Sox": "Boston Red Sox",
    "Reds": "Cincinnati Reds", "Rockies": "Colorado Rockies",
    "Royals": "Kansas City Royals", "Tigers": "Detroit Tigers",
    "Twins": "Minnesota Twins", "White Sox": "Chicago White Sox",
    "Yankees": "New York Yankees",
}
# The A's appear as "Oakland Athletics" in older transactions.
TEAM_ALIASES = {"Oakland Athletics": "Athletics"}

COUNTRY_MAP = {
    "D.R.": "Dominican Republic", "DOM": "Dominican Republic",
    "Ven.": "Venezuela", "VEN": "Venezuela", "Bah.": "Bahamas",
    "Cur.": "Curacao", "Curaçao": "Curacao", "CUB": "Cuba",
    "S. Korea": "South Korea", "Mex.": "Mexico", "Venezeula": "Venezuela",
    "Republic of Korea": "Republic of Korea",
}

POS_GROUP = {"C": "C", "1B": "IF", "2B": "IF", "3B": "IF", "SS": "IF", "INF": "IF",
             "IF": "IF", "OF": "OF", "LF": "OF", "CF": "OF", "RF": "OF",
             "P": "P", "RHP": "P", "LHP": "P", "TWP": "P", "DH": "DH", "O": "OF"}


# ---------------------------------------------------------------- Source A
def parse_bonus(raw):
    """Return (usd, format_label). Format labels are audited, not hidden."""
    if raw is None or (isinstance(raw, float) and pd.isna(raw)) or str(raw).strip() == "":
        return None, "missing"
    s = str(raw).strip()
    m = re.fullmatch(r"\$(\d+(?:\.\d+)?) million", s)
    if m:
        return round(float(m.group(1)) * 1_000_000), "abbrev_million"
    m = re.fullmatch(r"\$(\d+)K", s)
    if m:
        return int(m.group(1)) * 1_000, "abbrev_K"
    if re.fullmatch(r"\$\d{1,3}(,\d{3})+", s):
        return int(s[1:].replace(",", "")), "full"
    if re.fullmatch(r"\d{1,3}(,\d{3})+", s):
        return int(s.replace(",", "")), "missing_dollar_sign"
    # e.g. "$1,100.000" -> separator typo; best guess kept but flagged
    digits = re.sub(r"[^\d]", "", s)
    return (int(digits) if digits else None), "malformed"


def norm_country(c):
    if pd.isna(c) or c is None:
        return None
    c = str(c).strip()
    return COUNTRY_MAP.get(c, c)


def pos_group(p):
    if p is None or pd.isna(p):
        return None
    first = str(p).split("/")[0].strip().upper()
    return POS_GROUP.get(first, first)


def load_pipeline():
    df = pd.read_csv(RAW / "pipeline_top50_from_html.psv", sep="|", dtype=str,
                     keep_default_na=False).replace({"": None})
    df["period"] = df["period"].astype(int)
    df["rank"] = df["rank"].astype(int)
    parsed = df["bonus_raw"].apply(parse_bonus)
    df["bonus_usd"] = parsed.str[0]
    df["bonus_format"] = parsed.str[1]
    df["country_raw"] = df["country"]
    df["country_norm"] = df["country"].apply(norm_country)
    df["country_code_style"] = df["country"].apply(
        lambda c: None if c is None else ("typo" if c == "Venezeula" else
                                          "abbrev" if c in COUNTRY_MAP else
                                          ("multi" if "/" in c else "full")))
    df["team_full"] = df["team"].map(TEAM_MAP)
    df["pos_group_a"] = df["position"].apply(pos_group)
    df["official"] = df["official_marker"].eq("+")
    df["bold_official"] = df["bold_official"].eq("True")
    df["html_mlbam_id"] = pd.to_numeric(df["html_mlbam_id"])
    return df


# ---------------------------------------------------------------- Source B
def _load(name):
    p = CACHE / name
    return json.loads(p.read_text(encoding="utf-8")) if p.exists() else {}


def name_sim(a, b):
    a, b = ascii_name(a).lower(), ascii_name(b).lower()
    return difflib.SequenceMatcher(None, a, b).ratio()


def first_signing(pid, period):
    tx = _load(f"tx_{pid}.json").get("transactions", [])
    # Amateur signing = the player's FIRST-ever SFA transaction, and it must
    # fall in the period year (veterans re-signing as free agents are excluded).
    sfa = sorted((t for t in tx if t.get("typeCode") == "SFA"), key=lambda t: t["date"])
    if sfa and str(sfa[0]["date"])[:4] == str(period):
        return sfa[0]
    return None


def match_player(name, period):
    """Return dict with the matched Stats API record and how it was matched."""
    hits = _load(f"search_{slug(name)}.json").get("people", [])
    method = "exact_search"
    if not hits:
        hits = _load(f"search_last_{slug(name)}.json").get("people", [])
        method = "surname_fallback"
    cands = []
    for h in hits:
        by = int(str(h.get("birthDate") or "1900")[:4])
        if not (period - 26 <= by <= period - 15):
            continue
        # name variants (e.g. "Josuar De Jesus Gonzalez") -> compare against
        # every name the API stores for the person
        names = {h.get("fullName", ""), h.get("fullFMLName", ""),
                 h.get("fullLFMName", ""), h.get("nameFirstLast", "")}
        person = _load(f"person_{h['id']}.json").get("people", [{}])[0]
        names |= {person.get("fullFMLName", ""), person.get("nameFirstLast", "")}
        sim = max(name_sim(name, n) for n in names if n)
        # first token must agree for surname fallback (avoid "Angel" -> "Abdiel")
        if method == "surname_fallback":
            f1 = ascii_name(name).lower().split()[0]
            f2 = ascii_name(h.get("fullName", "")).lower().split()[0]
            if difflib.SequenceMatcher(None, f1, f2).ratio() < 0.75:
                continue
        cands.append((sim, h["id"], first_signing(h["id"], period)))
    cands = [c for c in cands if c[0] >= 0.70]
    if not cands:
        return {"match_status": "unmatched", "match_method": method}
    signed = [c for c in cands if c[2] is not None]
    pool = signed if signed else cands
    pool.sort(key=lambda c: -c[0])
    if len(pool) > 1 and pool[0][0] - pool[1][0] < 0.05:
        return {"match_status": "ambiguous", "match_method": method,
                "n_candidates": len(pool)}
    sim, pid, sfa = pool[0]
    person = _load(f"person_{pid}.json").get("people", [{}])[0]
    return {
        "match_status": "matched", "match_method": method, "name_similarity": round(sim, 3),
        "n_candidates": len(pool), "mlbam_id": pid,
        "api_name": person.get("fullName"),
        "birth_date": person.get("birthDate"),
        "birth_country_raw": person.get("birthCountry"),
        "api_pos": (person.get("primaryPosition") or {}).get("abbreviation"),
        "mlb_debut": person.get("mlbDebutDate"),
        "sfa_date": sfa["date"] if sfa else None,
        "sfa_team": TEAM_ALIASES.get(sfa["toTeam"]["name"], sfa["toTeam"]["name"]) if sfa else None,
        "first_sfa_any_date": (first_sfa_any(pid) or {}).get("date"),
        "first_sfa_any_team": TEAM_ALIASES.get(((first_sfa_any(pid) or {}).get("toTeam") or {}).get("name"),
                                               ((first_sfa_any(pid) or {}).get("toTeam") or {}).get("name")),
        "n_name_variants_in_tx": len(tx_name_variants(pid)),
        "name_variants_in_tx": "; ".join(sorted(tx_name_variants(pid))),
        "n_material_name_variants": n_material_variants(pid),
    }


def first_sfa_any(pid):
    tx = _load(f"tx_{pid}.json").get("transactions", [])
    sfa = sorted((t for t in tx if t.get("typeCode") == "SFA"), key=lambda t: t["date"])
    return sfa[0] if sfa else None


NAME_PATTERNS = [re.compile(r"signed free agent [A-Z0-9]+ (.+?) to a"),
                 re.compile(r"^[A-Z0-9]+ (.+?) assigned to")]


def material(n):
    """Accent/case/suffix-insensitive form: 'José Rodríguez' == 'Jose Rodriguez'."""
    return ascii_name(n).lower().replace(" jr", "").strip()


def tx_name_variants(pid):
    """Distinct spellings of the player's name inside his own transaction text."""
    out = set()
    for t in _load(f"tx_{pid}.json").get("transactions", []):
        for pat in NAME_PATTERNS:
            m = pat.search(t.get("description", ""))
            if m and " and " not in m.group(1):  # skip multi-player transactions
                out.add(m.group(1).strip())
    return out


def n_material_variants(pid):
    return len({material(n) for n in tx_name_variants(pid)})


def build():
    a = load_pipeline()
    b = pd.DataFrame([match_player(r.name, r.period) for r in a.itertuples()])
    df = pd.concat([a.reset_index(drop=True), b], axis=1)
    df["birth_country_norm"] = df["birth_country_raw"].apply(norm_country)
    df["pos_group_b"] = df["api_pos"].apply(pos_group)

    # Age at signing and minimum-age eligibility. MLB.com: for the 2025 period,
    # players born Sept 1, 2007 - Aug 31, 2008 became eligible, i.e. a player
    # must be born on or before Aug 31 of (period - 16).
    def age_at(r):
        if pd.isna(r.birth_date) or pd.isna(r.sfa_date):
            return None
        bd, sd = date.fromisoformat(r.birth_date), date.fromisoformat(r.sfa_date)
        return round((sd - bd).days / 365.25, 2)
    df["age_at_signing"] = df.apply(age_at, axis=1)
    df["born_after_cutoff"] = df.apply(
        lambda r: None if pd.isna(r.birth_date) else
        date.fromisoformat(r.birth_date) > date(r.period - 16, 8, 31), axis=1)

    # Source C: ID crosswalk coverage
    chad = pd.read_csv(RAW / "chadwick_people.csv", dtype=str)
    chad_ids = set(chad["key_mlbam"].dropna().astype(float).astype(int))
    fg = set(chad.loc[chad["key_fangraphs"].notna(), "key_mlbam"].dropna().astype(float).astype(int))
    df["in_chadwick"] = df["mlbam_id"].apply(lambda x: None if pd.isna(x) else int(x) in chad_ids)
    df["has_fangraphs_id"] = df["mlbam_id"].apply(lambda x: None if pd.isna(x) else int(x) in fg)

    df.to_csv(PROC / "signings_silver.csv", index=False)
    return df


if __name__ == "__main__":
    out = build()
    print(out["match_status"].value_counts())
    print(out[out.match_status != "matched"][["period", "rank", "name", "team", "match_status", "match_method"]])
