"""How faithful was the first, tool-transcribed version of Source A?
Compares data/raw/pipeline_top50_signings.psv (transcription) with the
values parsed from the original HTML."""
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
RAW = ROOT / "data" / "raw"
FIELDS = ["name", "position", "country", "team", "bonus_raw", "official_marker"]

if __name__ == "__main__":
    kw = dict(sep="|", dtype=str, keep_default_na=False)
    h = pd.read_csv(RAW / "pipeline_top50_from_html.psv", **kw)
    t = pd.read_csv(RAW / "pipeline_top50_signings.psv", **kw)
    m = h.merge(t, on=["period", "rank"], suffixes=("_html", "_transcribed"))
    rows = []
    for f in FIELDS:
        d = m[m[f + "_html"] != m[f + "_transcribed"]]
        for r in d.itertuples():
            rows.append({"period": r.period, "rank": r.rank, "field": f,
                         "html": getattr(r, f + "_html"),
                         "transcribed": getattr(r, f + "_transcribed")})
    out = pd.DataFrame(rows)
    out.to_csv(ROOT / "output" / "transcription_vs_html.csv", index=False)
    print(len(m), "entries compared")
    print(out.groupby("field").size() if len(out) else "no differences")
    print(out[out.html == "Venezeula"])
