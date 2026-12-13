"""Run the dbt project (Silver -> Gold + data tests) and score field reliability.

Decision rule (set before looking at results):
  RELIABLE            point estimate >= 95% AND bootstrap 95% CI lower bound >= 90%
  NEEDS SECOND SOURCE point estimate >= 80% (and not RELIABLE)
  NOT RELIABLE        point estimate < 80%
"""
import json
import os
import subprocess
from pathlib import Path

import duckdb
import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "output"
OUT.mkdir(exist_ok=True)

SEVERITY = {  # error = data is wrong/unusable; warn = needs a human look
    "unique_period_rank": "error", "unique_player_id": "error",
    "bonus_parseable": "error", "bonus_range": "error", "team_conflict": "error",
    "age_eligibility": "warn", "signed_without_bonus": "warn", "stale_status": "warn",
    "country_conflict": "warn", "unmatched_identity": "warn", "name_variants": "warn",
    "fangraphs_crosswalk": "warn", "matcher_vs_page_id": "error",
    "source_line_format": "warn",
}


def bootstrap_ci(x, n_boot=10_000, seed=7):
    x = np.asarray(x, dtype=float)
    if len(x) == 0:
        return np.nan, np.nan, np.nan
    rng = np.random.default_rng(seed)
    boots = rng.choice(x, size=(n_boot, len(x)), replace=True).mean(axis=1)
    return x.mean(), np.percentile(boots, 2.5), np.percentile(boots, 97.5)


def verdict(p, lo):
    if p >= 0.95 and lo >= 0.90:
        return "RELIABLE"
    if p >= 0.80:
        return "NEEDS SECOND SOURCE"
    return "NOT RELIABLE"


def field_reliability(g: pd.DataFrame) -> pd.DataFrame:
    m = g[g.match_status == "matched"]
    checks = {
        # field: (boolean series of "passes", what the denominator is)
        "identity (Pipeline name -> one MLBAM id)":
            (g.match_status.eq("matched"), "all entries"),
        "team (vs. first signing transaction)":
            (g.team_check[g.team_check.isin(["agree", "conflict"])].eq("agree"),
             "both sources have a team"),
        "signing status is current (not stale)":
            (~g.team_check.isin(["stale_signed_same_period", "signed_later_period"]),
             "all entries"),
        "bonus present, full precision":
            (g.bonus_format.eq("full"), "all entries"),
        "country (vs. birth country)":
            (m.country_check[m.country_check != "not_comparable"].eq("agree"),
             "matched entries"),
        "position group (vs. current primary position)":
            (m.pos_group_a.eq(m.pos_group_b), "matched entries"),
        "one name per player in transactions":
            (m.n_material_name_variants.le(1), "matched entries"),
        "FanGraphs ID in public crosswalk":
            (m.has_fangraphs_id.astype(bool), "matched entries"),
    }
    rows = []
    for field, (s, denom) in checks.items():
        p, lo, hi = bootstrap_ci(s.astype(int).values)
        rows.append({"field": field, "n": len(s), "denominator": denom,
                     "pass_rate": round(p, 3), "ci_low": round(lo, 3),
                     "ci_high": round(hi, 3), "verdict": verdict(p, lo)})
    return pd.DataFrame(rows)


DBT = ROOT / "dbt"


class PipelineBlocked(RuntimeError):
    """An error-severity test upstream failed, so dbt skipped downstream models."""

    def __init__(self, failed_tests):
        super().__init__(f"dbt blocked the build; failing tests: {failed_tests}")
        self.failed_tests = failed_tests


def run_dbt(silver_csv, db_path, target_path):
    """dbt build (models + 26 data tests) against a given Silver CSV."""
    env = {**os.environ, "EP_DUCKDB_PATH": str(db_path), "DO_NOT_TRACK": "1"}
    cmd = ["dbt", "build", "--profiles-dir", str(DBT), "--project-dir", str(DBT),
           "--target-path", str(target_path), "--quiet",
           "--vars", json.dumps({"silver_path": str(Path(silver_csv).resolve())})]
    proc = subprocess.run(cmd, env=env, capture_output=True, text=True)
    results = json.loads((Path(target_path) / "run_results.json").read_text())["results"]
    models_ok = all(r["status"] == "success" for r in results
                    if r["unique_id"].startswith("model."))
    if not models_ok:
        failed = [r["unique_id"].split(".")[2] for r in results
                  if r["unique_id"].startswith("test.") and r["status"] in ("fail", "error")]
        if failed:
            raise PipelineBlocked(failed)
        raise RuntimeError(proc.stdout + proc.stderr)
    return results


def run(silver_csv=ROOT / "data" / "processed" / "signings_silver.csv", write=True,
        workdir=None):
    workdir = Path(workdir) if workdir else DBT
    db_path = workdir / "ep_intl.duckdb"
    target = workdir / "target"
    results = run_dbt(silver_csv, db_path, target)

    con = duckdb.connect(str(db_path), read_only=True)
    gold = con.execute("SELECT * FROM gold_signings ORDER BY period, rank").df()

    tests, failures = [], []
    for r in results:
        if not r["unique_id"].startswith("test."):
            continue
        name = r["unique_id"].split(".")[2]
        status = {"pass": "PASS", "warn": "WARN", "fail": "FAIL", "error": "ERROR"}[r["status"]]
        tests.append({"test": name, "severity": SEVERITY.get(name, "error"),
                      "failing_rows": int(r.get("failures") or 0), "status": status})
        if name in SEVERITY and r.get("failures"):
            sql = (target / "compiled" / "ep_intl_signing_audit" / "tests" / f"{name}.sql").read_text()
            df = con.execute(sql).df()
            df.insert(0, "test", name)
            failures.append(df)
    con.close()
    tests = pd.DataFrame(tests).sort_values(["severity", "test"]).reset_index(drop=True)
    rel = field_reliability(gold)
    if write:
        gold.to_csv(OUT / "gold_signings.csv", index=False)
        tests.to_csv(OUT / "dq_test_results.csv", index=False)
        rel.to_csv(OUT / "field_reliability.csv", index=False)
        with open(OUT / "dq_failing_rows.md", "w", encoding="utf-8") as fh:
            for df in failures:
                fh.write(f"### {df.test.iloc[0]}\n\n")
                fh.write(df.drop(columns="test").to_markdown(index=False))
                fh.write("\n\n")
    return gold, tests, rel


if __name__ == "__main__":
    _, t, r = run()
    print(t.to_string(index=False))
    print()
    print(r.to_string(index=False))
