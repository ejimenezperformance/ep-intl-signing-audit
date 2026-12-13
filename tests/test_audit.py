"""Known-answer tests in both directions: planted errors must be caught,
clean data must pass. Run: python -m pytest tests -q"""
import sys
from pathlib import Path

import pandas as pd
import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from audit import PipelineBlocked, run  # noqa: E402
from build_dataset import parse_bonus  # noqa: E402

SILVER = ROOT / "data" / "processed" / "signings_silver.csv"


@pytest.fixture()
def clean(tmp_path):
    """Rows that already pass every check in the real data."""
    s = pd.read_csv(SILVER)
    ok = s[(s.match_status == "matched") & (s.bonus_format == "full")
           & (s.team_full == s.sfa_team) & (s.country_norm == s.birth_country_norm)
           & (s.n_material_name_variants <= 1) & (s.pos_group_a == s.pos_group_b)].head(12).copy()
    ok["has_fangraphs_id"] = True
    ok["age_at_signing"] = ok["age_at_signing"].clip(16.5, 18)
    return ok, tmp_path


def _run(df, tmp_path):
    p = tmp_path / "silver.csv"
    df.to_csv(p, index=False)
    return run(silver_csv=p, write=False, workdir=tmp_path)


def status(tests, name):
    return tests.set_index("test").loc[name, "failing_rows"]


def test_clean_data_passes_everything(clean):
    df, tmp = clean
    _, tests, rel = _run(df, tmp)
    assert (tests.failing_rows == 0).all(), tests
    assert len(tests) > 20  # the dbt generic tests ran too
    assert (rel.verdict == "RELIABLE").all(), rel


def test_planted_errors_are_caught(clean):
    df, tmp = clean
    df = df.copy()
    df.iloc[0, df.columns.get_loc("team_full")] = "New York Yankees"   # wrong team
    df.iloc[0, df.columns.get_loc("sfa_team")] = "Boston Red Sox"
    df.iloc[1, df.columns.get_loc("bonus_format")] = "malformed"       # bad bonus
    df.iloc[4, df.columns.get_loc("mlbam_id")] = df.iloc[5]["mlbam_id"]  # same id twice
    df.iloc[6, df.columns.get_loc("team_full")] = None                  # stale status
    df.iloc[6, df.columns.get_loc("first_sfa_any_date")] = f"{df.iloc[6]['period']}-01-15"
    df.iloc[7, df.columns.get_loc("born_after_cutoff")] = True          # too young
    df.iloc[8, df.columns.get_loc("birth_country_norm")] = "Panama"     # country conflict
    _, tests, _ = _run(df, tmp)
    assert status(tests, "team_conflict") == 1
    assert status(tests, "bonus_parseable") == 1
    assert status(tests, "unique_player_id") == 1
    assert status(tests, "stale_status") == 1
    assert status(tests, "age_eligibility") == 1
    assert status(tests, "country_conflict") == 1


def test_duplicate_entry_blocks_the_pipeline(clean):
    """A duplicated period-rank must stop dbt before the Gold table is built."""
    df, tmp = clean
    df = df.copy()
    df.iloc[2, df.columns.get_loc("rank")] = df.iloc[3]["rank"]
    df.iloc[2, df.columns.get_loc("period")] = df.iloc[3]["period"]
    with pytest.raises(PipelineBlocked) as exc:
        _run(df, tmp)
    assert "unique_stg_signings_entry_id" in exc.value.failed_tests


@pytest.mark.parametrize("raw,usd,fmt", [
    ("$1,500,000", 1_500_000, "full"),
    ("$1.9 million", 1_900_000, "abbrev_million"),
    ("$950K", 950_000, "abbrev_K"),
    ("3,000,000", 3_000_000, "missing_dollar_sign"),
    ("$1,100.000", 1_100_000, "malformed"),
    ("", None, "missing"),
])
def test_bonus_parser(raw, usd, fmt):
    assert parse_bonus(raw) == (usd, fmt)


def test_rounding_2024_style():
    from impact import round_2024_style
    assert round_2024_style(1_372_500) == 1_350_000   # nearest $50K over $1M
    assert round_2024_style(4_997_500) == 5_000_000
    assert round_2024_style(647_500) == 648_000       # nearest $1K under $1M (2024: "$648K")


def test_parse_line_both_layouts():
    from parse_html import parse_line
    assert parse_line("Ethan Salas, C, Ven.: Padres+ ($5,600,000)") == \
        ("Ethan Salas", "C", "Ven.", "Padres", "$5,600,000", True)
    assert parse_line("Wandy Asigen, SS, D.R., Mets: $3,900,000") == \
        ("Wandy Asigen", "SS", "D.R.", "Mets", "$3,900,000", False)
