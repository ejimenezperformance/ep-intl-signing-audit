"""Pull Source B (MLB Stats API) and Source C (Chadwick Bureau register).

Also downloads Source A, the original MLB.com HTML of the Pipeline Top 50
signing trackers (parsed by parse_html.py).

Usage:  python src/pull_data.py
All API responses are cached in data/raw/statsapi/ so reruns are offline.
"""
import json
import time
import unicodedata
import urllib.parse
import urllib.request
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
RAW = ROOT / "data" / "raw"
CACHE = RAW / "statsapi"
CACHE.mkdir(parents=True, exist_ok=True)
API = "https://statsapi.mlb.com/api/v1"
# MLB, AAA, AA, High-A, Single-A, Rookie (incl. DSL/ACL)
SPORT_IDS = "1,11,12,13,14,16"


def get_json(url: str, cache_name: str):
    path = CACHE / cache_name
    if path.exists():
        return json.loads(path.read_text(encoding="utf-8"))
    for attempt in range(3):
        try:
            with urllib.request.urlopen(url, timeout=30) as r:
                data = json.loads(r.read().decode("utf-8"))
            path.write_text(json.dumps(data), encoding="utf-8")
            time.sleep(0.15)
            return data
        except Exception as exc:  # noqa: BLE001
            if attempt == 2:
                raise
            time.sleep(1.5 * (attempt + 1))
    return None


def ascii_name(s: str) -> str:
    s = unicodedata.normalize("NFKD", s).encode("ascii", "ignore").decode()
    return s.replace(" Jr.", "").replace(".", "").strip()


def slug(s: str) -> str:
    return ascii_name(s).lower().replace(" ", "_").replace("'", "")


def pull_statsapi(pipeline: pd.DataFrame) -> None:
    people_ids = set()
    for name in sorted(set(pipeline["name"])):
        q = urllib.parse.quote(ascii_name(name))
        data = get_json(f"{API}/people/search?names={q}&sportIds={SPORT_IDS}",
                        f"search_{slug(name)}.json")
        found = data.get("people", [])
        if not found:
            # Fallback: surname-only search (catches name variants such as
            # "Josuar De Jesus Gonzalez" vs "Josuar Gonzalez"). Matching rules
            # are applied later in build_dataset.py, not here.
            last = ascii_name(name).split()[-1]
            data = get_json(f"{API}/people/search?names={last}&sportIds={SPORT_IDS}",
                            f"search_last_{slug(name)}.json")
            found = data.get("people", [])
        for p in found:
            people_ids.add(p["id"])
    print(f"candidate people: {len(people_ids)}")
    for pid in sorted(people_ids):
        get_json(f"{API}/people/{pid}", f"person_{pid}.json")
        get_json(f"{API}/transactions?playerId={pid}", f"tx_{pid}.json")


def pull_pipeline_html() -> None:
    """Source A: the original MLB.com signing-day articles, saved untouched."""
    out_dir = RAW / "html"
    out_dir.mkdir(exist_ok=True)
    for year in (2023, 2024, 2025, 2026):
        out = out_dir / f"signing_day_{year}.html"
        if out.exists():
            continue
        url = f"https://www.mlb.com/news/mlb-international-prospects-signing-day-{year}"
        req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
        with urllib.request.urlopen(req, timeout=40) as r:
            out.write_bytes(r.read())


def pull_chadwick() -> None:
    """Chadwick register: crosswalk of player IDs (MLBAM, FanGraphs, B-Ref)."""
    out = RAW / "chadwick_people.csv"
    if out.exists():
        return
    cols = ["key_mlbam", "key_fangraphs", "key_bbref", "key_bbref_minors",
            "name_first", "name_last", "birth_year", "birth_month", "birth_day"]
    frames = []
    for suffix in "0123456789abcdef":
        url = ("https://raw.githubusercontent.com/chadwickbureau/register/"
               f"master/data/people-{suffix}.csv")
        df = pd.read_csv(url, usecols=cols, dtype=str, low_memory=False)
        frames.append(df[df["birth_year"].fillna("0").astype(int) >= 1995])
    pd.concat(frames).to_csv(out, index=False)


if __name__ == "__main__":
    pull_pipeline_html()
    import parse_html
    parse_html.main()
    pipe = pd.read_csv(RAW / "pipeline_top50_from_html.psv", sep="|", dtype=str)
    pull_statsapi(pipe)
    pull_chadwick()
    print("done")
