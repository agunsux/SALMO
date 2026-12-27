from datetime import datetime, timedelta, timezone
from pathlib import Path

import pytest

from pipelines.quant.score_matrix import dixon_coles_matrix
from pipelines.scanner import fair_price_telemetry as telemetry


NOW = datetime(2026, 12, 27, 1, 0, tzinfo=timezone.utc)
ROOT = Path(__file__).resolve().parents[3]
MIGRATION = ROOT / "db/migrations/ledger/20261227000026_add_shadow_telemetry_sharp_bookmaker.sql"
NEW_COLS = ("sharp_source", "best_bookmaker", "lam_home", "lam_away")


def _build(boards, *, grid=None, metadata=None, provider="the_odds_api", code="E0"):
    return telemetry.build_observations(
        boards,
        grid,
        metadata or {},
        fixture_key=f"{provider}:p11g",
        code=code,
        home="Home FC",
        away="Away FC",
        kickoff=NOW + timedelta(hours=36),
        observed_at=NOW,
        provider=provider,
    )


def test_sharp_source_distinguishes_pinnacle_vs_pinnacle_plus_30_only():
    obs_pin, _ = _build({("ML", None): {"pinnacle": [2.0, 3.4, 4.0], "bet365": [2.1, 3.2, 4.1]}})
    assert obs_pin and {r["sharp_source"] for r in obs_pin} == {"pinnacle"}

    obs_p30, _ = _build({("ML", None): {"pinnacle+30": [2.0, 3.4, 4.0], "bet365": [2.1, 3.2, 4.1]}}, provider="oddspapi")
    assert obs_p30 and {r["sharp_source"] for r in obs_p30} == {"pinnacle+30"}

    # Non-Pinnacle sharp books must still be skipped completely.
    obs_other, snaps_other = _build({("ML", None): {"singbet": [2.0, 3.4, 4.0], "sbobet": [2.0, 3.4, 4.0], "bet365": [2.1, 3.2, 4.1]}})
    assert obs_other == [] and snaps_other == []


def test_best_bookmaker_excludes_sharp_exchanges_and_ties_alphabetically():
    boards = {
        ("AH", -0.5): {
            "pinnacle": [1.90, 2.00],
            "betfair-ex": [99.0, 99.0],
            "singbet": [99.0, 99.0],
            "unibet": [2.05, 1.90],
            "betano": [2.05, 1.95],
            "22bet": [2.00, 1.95],
        }
    }
    obs, _ = _build(boards, provider="oddspapi")
    by_sel = {r["selection"]: r for r in obs}
    # HOME tie at 2.05 -> 'betano' < 'unibet'
    assert by_sel["HOME"]["best_soft_odds"] == 2.05
    assert by_sel["HOME"]["best_bookmaker"] == "betano"
    # AWAY tie at 1.95 -> '22bet' < 'betano'
    assert by_sel["AWAY"]["best_soft_odds"] == 1.95
    assert by_sel["AWAY"]["best_bookmaker"] == "22bet"


def test_lambdas_from_archive_elo_explicit_or_null():
    grid = dixon_coles_matrix(1.5, 1.1)
    mu, home_elo, away_elo = 2.65, 1580.0, 1495.0
    share = min(0.75, max(0.25, 1.0 / (1.0 + 10.0 ** ((away_elo - home_elo - 65.0) / 700.0))))
    obs_elo, _ = _build(
        {("ML", None): {"pinnacle": [2.0, 3.4, 4.0], "bet365": [2.05, 3.3, 4.0]}},
        grid=grid,
        metadata={"model_source": "archive_elo", "mu": mu, "home_elo": home_elo, "away_elo": away_elo},
    )
    assert obs_elo[0]["lam_home"] == pytest.approx(round(mu * share, 5))
    assert obs_elo[0]["lam_away"] == pytest.approx(round(mu * (1.0 - share), 5))

    # Explicit lam_home/lam_away take precedence when finite and in NUMERIC(8,5) bounds.
    obs_exp, _ = _build(
        {("ML", None): {"pinnacle": [2.0, 3.4, 4.0], "bet365": [2.05, 3.3, 4.0]}},
        grid=grid,
        metadata={"model_source": "sharp_odds_fallback", "lam_home": 1.623456, "lam_away": 1.012344},
    )
    assert obs_exp[0]["lam_home"] == 1.62346
    assert obs_exp[0]["lam_away"] == 1.01234

    # sharp_odds_fallback without explicit lambdas and unavailable MUST stay None.
    obs_fb, _ = _build(
        {("ML", None): {"pinnacle": [2.0, 3.4, 4.0], "bet365": [2.05, 3.3, 4.0]}},
        grid=grid,
        metadata={"model_source": "sharp_odds_fallback", "mu": 2.6},
    )
    assert obs_fb[0]["lam_home"] is None and obs_fb[0]["lam_away"] is None

    obs_unavail, _ = _build(
        {("ML", None): {"pinnacle": [2.0, 3.4, 4.0], "bet365": [2.05, 3.3, 4.0]}},
        grid=None,
        metadata={"model_source": "unavailable"},
    )
    assert obs_unavail[0]["lam_home"] is None and obs_unavail[0]["lam_away"] is None


def test_snapshots_exclude_new_shadow_columns():
    grid = dixon_coles_matrix(1.5, 1.1)
    _, snaps = _build(
        {("ML", None): {"pinnacle": [2.0, 3.4, 4.0], "bet365": [2.1, 3.3, 4.0]}},
        grid=grid,
        metadata={"model_source": "archive_elo", "mu": 2.6, "home_elo": 1520.0, "away_elo": 1500.0},
    )
    assert snaps
    for snap in snaps:
        for col in NEW_COLS:
            assert col not in snap


def test_write_observations_persists_new_columns_in_batch_and_migration_is_idempotent():
    class RecordingConn:
        def __init__(self):
            self.calls = []

        def execute(self, sql, params=None):
            self.calls.append((sql, params))
            return self

    grid = dixon_coles_matrix(1.5, 1.1)
    obs, snaps = _build(
        {
            ("ML", None): {"pinnacle": [2.0, 3.4, 4.0], "unibet": [2.1, 3.2, 4.0]},
            ("AH", -0.5): {"pinnacle+30": [1.9, 2.0], "betano": [1.98, 1.92]},
        },
        grid=grid,
        metadata={"model_source": "unavailable"},
    )
    conn = RecordingConn()
    telemetry.write_observations(conn, obs, snaps)
    assert len(conn.calls) <= 6
    shadow_sql, shadow_params = next((s, p) for s, p in conn.calls if s.startswith("INSERT INTO public.salmo_shadow_ev_candidates"))
    for col in NEW_COLS:
        assert col in shadow_sql
    assert "pinnacle" in shadow_params.values()
    assert "pinnacle+30" in shadow_params.values()
    assert "unibet" in shadow_params.values()
    assert "betano" in shadow_params.values()
    assert shadow_params["lam_home_0"] is None and shadow_params["lam_away_0"] is None

    raw = MIGRATION.read_bytes()
    assert b"\r" not in raw and not raw.startswith(b"\xef\xbb\xbf")
    sql = raw.decode("utf-8")
    sql_body = "\n".join(line for line in sql.splitlines() if not line.lstrip().startswith("--"))
    for col in NEW_COLS:
        assert f"ADD COLUMN IF NOT EXISTS {col} " in sql_body
    for forbidden in ("salmo_picks_ledger", "salmo_pick_clv_evidence", "salmo_tennis_picks_ledger"):
        assert forbidden not in sql_body
