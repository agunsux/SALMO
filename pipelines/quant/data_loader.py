"""
SALMO / HandicapLab — Supabase Archive Data Loader & Backtest Run Persistence.

Reads strictly from the isolated `archive` schema using `SUPABASE_DB_URL`
(psycopg v3, sslmode=require, prepare_threshold=None). Never touches `public`.
"""

from __future__ import annotations

import json
import logging
from datetime import date
from pathlib import Path
from typing import Any, Dict, List, Optional, Sequence

import pandas as pd

from pipelines.archive.config import DEFAULT_CACHE_DIR, get_database_url
from pipelines.archive.db import enforce_sslmode, get_connection

logger = logging.getLogger(__name__)

VAR_ERA_START = {
    "D1": date(2017, 8, 1), "I1": date(2017, 8, 1),
    "SP1": date(2018, 8, 1), "F1": date(2018, 8, 1), "E0": date(2019, 8, 1),
}
DEFAULT_VAR_ERA_START = date(2021, 7, 1)


def var_era_start(league_code: str) -> date:
    return VAR_ERA_START.get(league_code, DEFAULT_VAR_ERA_START)


def flag_var_era(df: pd.DataFrame, var_era_only: bool) -> pd.DataFrame:
    if df.empty:
        return df.assign(var_era=pd.Series(index=df.index, dtype=bool))
    dates = pd.to_datetime(df["match_date"], errors="coerce", utc=True).dt.normalize()
    cutoffs = pd.to_datetime(df["league_code"].map(var_era_start), utc=True)
    flagged = df.assign(var_era=dates >= cutoffs)
    return flagged.loc[flagged["var_era"]].reset_index(drop=True) if var_era_only else flagged

CANONICAL_QUANT_QUERY = """
SELECT
    mc.match_uid,
    mc.league_code,
    l.league_name,
    l.country,
    l.tier,
    mc.season_code,
    mc.match_date,
    mc.kickoff_utc,
    mc.home_team_id,
    mc.away_team_id,
    mc.home_team_name,
    mc.away_team_name,
    mc.home_goals,
    mc.away_goals,
    mc.ht_home_goals,
    mc.ht_away_goals,
    mc.outcome_1x2,
    mc.btts_yes,
    mc.over_25,
    mc.goal_diff,
    mc.home_xg,
    mc.away_xg,
    mc.home_npxg,
    mc.away_npxg,
    mc.home_shots,
    mc.away_shots,
    mc.home_sot,
    mc.away_sot,
    mc.home_ppda,
    mc.away_ppda,
    mc.home_deep,
    mc.away_deep,
    -- Box-score extras from raw_football_data for Shot-Proxy xG (corners, red cards, fouls)
    rfd.hc AS home_corners,
    rfd.ac AS away_corners,
    rfd.hr AS home_reds,
    rfd.ar AS away_reds,
    rfd.hf AS home_fouls,
    rfd.af AS away_fouls,
    -- Raw Pinnacle & Betfair Exchange odds
    mc.pin_open_h,
    mc.pin_open_d,
    mc.pin_open_a,
    mc.pin_close_h,
    mc.pin_close_d,
    mc.pin_close_a,
    mc.pin_open_over25,
    mc.pin_open_under25,
    mc.pin_close_over25,
    mc.pin_close_under25,
    mc.ah_line_open,
    mc.pin_open_ah_home,
    mc.pin_open_ah_away,
    mc.ah_line_close,
    mc.pin_close_ah_home,
    mc.pin_close_ah_away,
    mc.bfeh,
    mc.bfed,
    mc.bfea,
    mc.bfech,
    mc.bfecd,
    mc.bfeca,
    mc.bfe_over_25,
    mc.bfe_under_25,
    mc.bfec_over_25,
    mc.bfec_under_25,
    mc.bfeahh,
    mc.bfeaha,
    mc.bfecahh,
    mc.bfecaha,
    -- Unified Sharp Opening & Closing probabilities
    mc.sharp_open_source_1x2,
    mc.sharp_open_prob_h,
    mc.sharp_open_prob_d,
    mc.sharp_open_prob_a,
    mc.sharp_open_source_ou25,
    mc.sharp_open_prob_over25,
    mc.sharp_open_prob_under25,
    mc.sharp_open_source_ah,
    mc.sharp_open_ah_line,
    mc.sharp_open_prob_ah_home,
    mc.sharp_open_prob_ah_away,
    mc.sharp_close_source_1x2,
    mc.sharp_close_prob_h,
    mc.sharp_close_prob_d,
    mc.sharp_close_prob_a,
    mc.sharp_close_overround_1x2,
    mc.sharp_close_source_ou25,
    mc.sharp_close_prob_over25,
    mc.sharp_close_prob_under25,
    mc.sharp_close_overround_ou25,
    mc.sharp_close_source_ah,
    mc.sharp_close_ah_line,
    mc.sharp_close_prob_ah_home,
    mc.sharp_close_prob_ah_away,
    mc.sharp_close_overround_ah,
    -- Soft / Retail Execution Odds (Bet365 + Market Max/Avg Opening & Closing)
    mc.b365_h,
    mc.b365_d,
    mc.b365_a,
    mc.b365_ch,
    mc.b365_cd,
    mc.b365_ca,
    mc.b365_over_25,
    mc.b365_under_25,
    mc.b365c_over_25,
    mc.b365c_under_25,
    mc.b365_ahh,
    mc.b365_aha,
    mc.b365cahh,
    mc.b365caha,
    mc.max_h,
    mc.max_d,
    mc.max_a,
    mc.avg_h,
    mc.avg_d,
    mc.avg_a,
    mc.max_ch,
    mc.max_cd,
    mc.max_ca,
    mc.avg_ch,
    mc.avg_cd,
    mc.avg_ca,
    mc.max_over_25,
    mc.max_under_25,
    mc.avg_over_25,
    mc.avg_under_25,
    mc.max_c_over_25,
    mc.max_c_under_25,
    mc.avg_c_over_25,
    mc.avg_c_under_25,
    mc.max_ahh,
    mc.max_aha,
    mc.avg_ahh,
    mc.avg_aha,
    mc.max_cahh,
    mc.max_caha,
    mc.avg_cahh,
    mc.avg_caha,
    mc.has_pinnacle_close,
    mc.has_sharp_close,
    mc.has_xg
FROM archive.matches_canonical mc
JOIN archive.leagues l ON l.league_code = mc.league_code
LEFT JOIN LATERAL (
    SELECT r.hc, r.ac, r.hr, r.ar, r.hf, r.af
    FROM archive.raw_football_data r
    WHERE r.league_code = mc.league_code
      AND r.season_code = mc.season_code
      AND r.match_date = mc.match_date
      AND r.fthg = mc.home_goals
      AND r.ftag = mc.away_goals
      AND COALESCE(r.hs, -1) = COALESCE(mc.home_shots, -1)
      AND COALESCE(r.as_shots, -1) = COALESCE(mc.away_shots, -1)
    LIMIT 1
) rfd ON TRUE
ORDER BY mc.match_date ASC, mc.kickoff_utc ASC NULLS LAST, mc.match_uid ASC;
"""


def load_canonical_dataframe(
    db_url: Optional[str] = None,
    *,
    cache_path: Optional[Path] = None,
    use_cache: bool = False,
    var_era_only: bool = True,
) -> pd.DataFrame:
    """
    Load the complete canonical historical match archive from Supabase PostgreSQL
    in strict chronological order, excluding pre-VAR rows by default for both DB
    and cached reads. The cache retains the full archive for explicit opt-outs.
    """
    if use_cache and cache_path and cache_path.is_file():
        df = pd.read_parquet(cache_path)
        logger.info("Loaded %d canonical matches from local cache %s", len(df), cache_path)
        return flag_var_era(df, var_era_only)

    import psycopg  # type: ignore
    from psycopg.rows import dict_row  # type: ignore

    raw_url = db_url or get_database_url(required=True)
    assert raw_url is not None
    conn_url = enforce_sslmode(raw_url)

    with psycopg.connect(conn_url, prepare_threshold=None) as conn:
        with conn.cursor(row_factory=dict_row) as cur:
            cur.execute(CANONICAL_QUANT_QUERY)
            rows = cur.fetchall()

    df = pd.DataFrame(rows)
    if df.empty:
        return df

    # Convert Decimal / object numeric columns cleanly to float64
    non_numeric = {
        "match_uid",
        "league_code",
        "league_name",
        "country",
        "season_code",
        "match_date",
        "kickoff_utc",
        "home_team_id",
        "away_team_id",
        "home_team_name",
        "away_team_name",
        "outcome_1x2",
        "btts_yes",
        "over_25",
        "has_pinnacle_close",
        "has_sharp_close",
        "has_xg",
        "sharp_open_source_1x2",
        "sharp_open_source_ou25",
        "sharp_open_source_ah",
        "sharp_close_source_1x2",
        "sharp_close_source_ou25",
        "sharp_close_source_ah",
    }
    for col in df.columns:
        if col not in non_numeric:
            df[col] = pd.to_numeric(df[col], errors="coerce")

    df["match_date"] = pd.to_datetime(df["match_date"]).dt.date
    df["btts_yes"] = df["btts_yes"].astype(bool)
    df["over_25"] = df["over_25"].astype(bool)
    df["has_pinnacle_close"] = df["has_pinnacle_close"].astype(bool)
    df["has_sharp_close"] = df["has_sharp_close"].astype(bool)
    df["has_xg"] = df["has_xg"].astype(bool)
    df["tier"] = df["tier"].astype(int)

    # Guarantee strict chronological sorting
    df = df.sort_values(
        by=["match_date", "league_code", "match_uid"],
        ascending=[True, True, True],
    ).reset_index(drop=True)

    if cache_path:
        cache_path.parent.mkdir(parents=True, exist_ok=True)
        try:
            df.to_parquet(cache_path, index=False)
        except Exception as exc:
            logger.debug("Skipping parquet cache write: %s", exc)

    logger.info("Loaded %d canonical matches from Supabase archive.", len(df))
    return flag_var_era(df, var_era_only)


def persist_backtest_run(
    *,
    experiment_name: str,
    split_type: str,
    train_seasons: Sequence[str],
    val_seasons: Sequence[str],
    test_seasons: Sequence[str],
    total_matches: int,
    summary_payload: Dict[str, Any],
    db_url: Optional[str] = None,
) -> str:
    """Persist summarized walk-forward experiment results cleanly into `archive.backtest_runs`."""
    with get_connection(db_url) as conn:
        with conn.cursor() as cur:
            cur.execute(
                """
                INSERT INTO archive.backtest_runs (
                    experiment_name, split_type, train_seasons, val_seasons,
                    test_seasons, total_matches, summary_json
                )
                VALUES (%s, %s, %s, %s, %s, %s, %s::jsonb)
                RETURNING run_id::text;
                """,
                (
                    experiment_name,
                    split_type,
                    list(train_seasons),
                    list(val_seasons),
                    list(test_seasons),
                    int(total_matches),
                    json.dumps(summary_payload, default=str),
                ),
            )
            run_id = cur.fetchone()[0]
        conn.commit()
    return run_id
