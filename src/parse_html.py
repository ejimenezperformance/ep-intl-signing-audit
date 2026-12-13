"""Source A, rebuilt from the original MLB.com HTML (replaces the transcription).

Reads data/raw/html/signing_day_<year>.html (downloaded by pull_data.py) and
writes data/raw/pipeline_top50_from_html.psv with the page's own text, plus
two fields that only the HTML keeps:
  - bold_official : entry wrapped in <strong> (2025-26 mark official deals in bold)
  - html_mlbam_id : MLBAM id embedded in the prospect link, when present
"""
import re
from pathlib import Path

import pandas as pd
from bs4 import BeautifulSoup

ROOT = Path(__file__).resolve().parents[1]
HTML = ROOT / "data" / "raw" / "html"
OUT = ROOT / "data" / "raw" / "pipeline_top50_from_html.psv"

ENTRY = re.compile(r"^\s*(\d{1,2})\.\s*(.+?)\s*(?:More\s*»)?\s*$", re.S)
MONEY = re.compile(r"\$?\d[\d,\.]*(?:\s*million|K)?")
VALID_POS = re.compile(r"(?:C|SS|OF|IF|INF|1B|2B|3B|RHP|LHP|P|UT)(?:/(?:C|SS|OF|IF|INF|1B|2B|3B|RHP|LHP|P))*")
ID_IN_LINK = re.compile(r"/international/[a-z0-9\-]+-(\d{6})")


def fragments(soup):
    """Yield (html_fragment) for every <li> and every <br>-separated line of <p>."""
    body = soup.select("div.story-part.markdown")
    for part in body:
        for li in part.find_all("li"):
            yield str(li)
        for p in part.find_all("p"):
            for frag in re.split(r"<br\s*/?>", p.decode_contents()):
                yield frag


def parse_line(text):
    """'Name, POS, Country: Team+ ($X)' (2023-25) or 'Name, POS, Country, Team: $X' (2026)."""
    text = re.sub(r"\s+", " ", text).strip()
    text = re.sub(r"\s+([.,:])", r"\1", text)   # "Jr ." -> "Jr." (tag-boundary spaces)
    bonus_raw, team, official = None, None, False
    if ":" in text:
        left, right = text.split(":", 1)
    else:
        left, right = text, ""
    right = right.strip()
    m = re.search(r"\(([^)]*)\)", right)
    if m:                                   # 2023-25: Team+ ($X)
        bonus_raw = m.group(1).strip() or None
        team = right[: m.start()].strip().rstrip(":").strip()
    elif MONEY.fullmatch(right.replace(" ", "")) or right.startswith("$"):
        bonus_raw = right                   # 2026: ..., Team: $X
    else:
        team = right or None
    parts = [p.strip() for p in left.split(",")]
    if bonus_raw is not None and team is None and len(parts) >= 4:
        team = parts[-1]                    # 2026 puts the team before the colon
        parts = parts[:-1]
    if team and team.endswith("+"):
        official, team = True, team[:-1].strip()
    name, pos = parts[0], parts[1] if len(parts) > 1 else None
    country = ", ".join(parts[2:]) if len(parts) > 2 else None
    return name, pos, country, team or None, bonus_raw, official


def parse_year(year):
    soup = BeautifulSoup((HTML / f"signing_day_{year}.html").read_text(encoding="utf-8"),
                         "html.parser")
    rows, seen = [], set()
    li_rank = 0
    for frag in fragments(soup):
        fs = BeautifulSoup(frag, "html.parser")
        text = fs.get_text(" ", strip=True)
        is_li = frag.lstrip().startswith("<li")
        if is_li:                           # <ol> items carry no number in the text
            li_rank += 1
            text = f"{li_rank}. {text}"
        m = ENTRY.match(text)
        if not m:
            continue
        rank = int(m.group(1))
        if not 1 <= rank <= 50 or rank in seen:
            continue
        name, pos, country, team, bonus, plus = parse_line(m.group(2))
        line_format = "standard"
        if not pos or not VALID_POS.fullmatch(pos):
            # Fallback for broken punctuation, e.g. "Jose Ramos OF, Ven., Athletics+ ($1.2 million)"
            fb = re.match(r"^(.+?)\s+(" + VALID_POS.pattern + r"),\s*(.+?),\s*(.+?)(\+?)\s*\((.*)\)",
                          re.sub(r"\s+", " ", m.group(2)))
            if not fb:
                continue                    # e.g. a headline like "1. Rangers land ..."
            name, pos, country, team, plus_s, bonus = fb.groups()
            plus, line_format = plus_s == "+", "malformed_punctuation"
        link = fs.find("a", href=ID_IN_LINK)
        seen.add(rank)
        rows.append({
            "period": year, "rank": rank, "name": name, "position": pos,
            "country": country, "team": team, "bonus_raw": bonus,
            "official_marker": "+" if plus else None,
            "line_format": line_format,
            "bold_official": fs.find("strong") is not None or fs.find("b") is not None,
            "html_mlbam_id": ID_IN_LINK.search(link["href"]).group(1) if link else None,
        })
    return sorted(rows, key=lambda r: r["rank"])


def main():
    allrows = []
    for y in (2023, 2024, 2025, 2026):
        r = parse_year(y)
        print(y, len(r), "entries")
        allrows += r
    pd.DataFrame(allrows).to_csv(OUT, sep="|", index=False)


if __name__ == "__main__":
    main()
