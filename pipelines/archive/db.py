"""
SALMO / HandicapLab — PostgreSQL Connection Manager & Chunked Upsert Helpers.

Uses psycopg (v3) with raw parameterized SQL (zero ORM bloat), SSL enforcement
for Supabase Session Pooler, SHA-256 skip lookups, and 500-row batch upserts.
"""

from __future__ import annotations

import json
import logging
from contextlib import contextmanager
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, Iterator, List, Optional, Sequence, Tuple
from urllib.parse import parse_qsl, urlencode, urlparse, urlunparse

from pipelines.archive.config import (
    MIGRATIONS_DIR,
    UPSERT_BATCH_SIZE,
    get_database_url,
    is_local_host,
)

logger = logging.getLogger(__name__)


def _require_psycopg():
    try:
        import psycopg  # type: ignore
        from psycopg.rows import dict_row  # type: ignore

        return psycopg, dict_row
    except ImportError as exc:
        raise RuntimeError(
            "psycopg (v3) is required for database operations. "
            "Install dependencies via: pip install -r pipelines/archive/requirements.txt"
        ) from exc


def enforce_sslmode(db_url: str) -> str:
    """
    Append `sslmode=require` to non-local PostgreSQL URLs when sslmode is omitted.
    Localhost connections default to existing parameters (no forced SSL error).
    """
    parsed = urlparse(db_url)
    if is_local_host(parsed.hostname):
        return db_url

    params = dict(parse_qsl(parsed.query, keep_blank_values=True))
    if "sslmode" not in params:
        params["sslmode"] = "require"
    new_query = urlencode(params)
    return urlunparse(parsed._replace(query=new_query))


@contextmanager
def get_connection(db_url: Optional[str] = None) -> Iterator[Any]:
    """Context manager yielding a psycopg v3 connection configured for Supabase/PG."""
    psycopg, _ = _require_psycopg()
    raw_url = db_url or get_database_url(required=True)
    assert raw_url is not None
    conn_url = enforce_sslmode(raw_url)
    # Disable server-side prepared statements for maximal PgBouncer/Supavisor safety
    conn = psycopg.connect(conn_url, autocommit=False, prepare_threshold=None)
    try:
        yield conn
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()


def apply_migrations(
    conn: Any,
    migrations_dir: Path = MIGRATIONS_DIR,
    dry_run: bool = False,
) -> List[str]:
    """Apply all sorted SQL migration files in `migrations_dir` idempotently."""
    sql_files = sorted(migrations_dir.glob("*.sql"))
    if not sql_files:
        raise FileNotFoundError(f"No SQL migration files found in {migrations_dir}")

    applied: List[str] = []
    for sql_file in sql_files:
        logger.info("%s migration: %s", "[DRY-RUN] Would apply" if dry_run else "Applying", sql_file.name)
        if not dry_run:
            sql_text = sql_file.read_text(encoding="utf-8")
            with conn.cursor() as cur:
                cur.execute(sql_text)
            conn.commit()
        applied.append(sql_file.name)
    return applied


def get_last_successful_sha256(
    conn: Any,
    source: str,
    league_code: str,
    season_code: str,
) -> Optional[str]:
    """Fetch the most recent content SHA-256 for (source, league, season) to skip unchanged CSVs."""
    with conn.cursor() as cur:
        cur.execute(
            """
            SELECT content_sha256
            FROM archive.ingestion_runs
            WHERE source = %s
              AND league_code = %s
              AND season_code = %s
              AND status = 'success'
              AND content_sha256 IS NOT NULL
            ORDER BY finished_at DESC NULLS LAST, started_at DESC
            LIMIT 1;
            """,
            (source, league_code, season_code),
        )
        row = cur.fetchone()
        return row[0] if row else None


def log_ingestion_run(
    conn: Any,
    *,
    source: str,
    league_code: Optional[str],
    season_code: Optional[str],
    source_url: Optional[str],
    content_sha256: Optional[str],
    rows_fetched: int,
    rows_upserted: int,
    status: str,
    error_message: Optional[str] = None,
    started_at: Optional[datetime] = None,
) -> str:
    """Insert an auditable execution record into `archive.ingestion_runs`."""
    start_ts = started_at or datetime.now(timezone.utc)
    end_ts = datetime.now(timezone.utc)
    with conn.cursor() as cur:
        cur.execute(
            """
            INSERT INTO archive.ingestion_runs (
                source, league_code, season_code, source_url, content_sha256,
                rows_fetched, rows_upserted, status, error_message, started_at, finished_at
            )
            VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
            RETURNING run_id::text;
            """,
            (
                source,
                league_code,
                season_code,
                source_url,
                content_sha256,
                rows_fetched,
                rows_upserted,
                status,
                error_message,
                start_ts,
                end_ts,
            ),
        )
        run_id = cur.fetchone()[0]
    conn.commit()
    return run_id


def _chunks(rows: Sequence[Any], size: int) -> Iterator[Sequence[Any]]:
    for idx in range(0, len(rows), size):
        yield rows[idx : idx + size]


RAW_FD_COLUMNS: Tuple[str, ...] = (
    "league_code",
    "season_code",
    "match_date",
    "match_time",
    "home_team_raw",
    "away_team_raw",
    "referee",
    "fthg",
    "ftag",
    "ftr",
    "hthg",
    "htag",
    "htr",
    "hs",
    "as_shots",
    "hst",
    "ast",
    "hf",
    "af",
    "hc",
    "ac",
    "hy",
    "ay",
    "hr",
    "ar",
    "psh",
    "psd",
    "psa",
    "p_over_25",
    "p_under_25",
    "ah_line_open",
    "pahh",
    "paha",
    "psch",
    "pscd",
    "psca",
    "pc_over_25",
    "pc_under_25",
    "ah_line_close",
    "pcahh",
    "pcaha",
    "b365h",
    "b365d",
    "b365a",
    "b365_over_25",
    "b365_under_25",
    "b365ahh",
    "b365aha",
    "b365ch",
    "b365cd",
    "b365ca",
    "max_h",
    "max_d",
    "max_a",
    "avg_h",
    "avg_d",
    "avg_a",
    "max_over_25",
    "max_under_25",
    "avg_over_25",
    "avg_under_25",
    "max_ahh",
    "max_aha",
    "avg_ahh",
    "avg_aha",
    "bfeh",
    "bfed",
    "bfea",
    "bfe_over_25",
    "bfe_under_25",
    "bfeahh",
    "bfeaha",
    "bfech",
    "bfecd",
    "bfeca",
    "bfec_over_25",
    "bfec_under_25",
    "bfecahh",
    "bfecaha",
    "max_ch",
    "max_cd",
    "max_ca",
    "avg_ch",
    "avg_cd",
    "avg_ca",
    "b365c_over_25",
    "b365c_under_25",
    "max_c_over_25",
    "max_c_under_25",
    "avg_c_over_25",
    "avg_c_under_25",
    "b365cahh",
    "b365caha",
    "max_cahh",
    "max_caha",
    "avg_cahh",
    "avg_caha",
    "fd_hxg",
    "fd_axg",
    "raw_extra",
)


def batch_upsert_football_data(
    conn: Any,
    rows: List[Dict[str, Any]],
    batch_size: int = UPSERT_BATCH_SIZE,
) -> int:
    """Idempotently batch-upsert Football-Data rows into `archive.raw_football_data`."""
    if not rows:
        return 0

    col_list = ", ".join(RAW_FD_COLUMNS)
    placeholders = ", ".join(["%s"] * len(RAW_FD_COLUMNS))
    conflict_cols = {"league_code", "season_code", "match_date", "home_team_raw", "away_team_raw"}
    update_assignments = ", ".join(
        f"{col} = EXCLUDED.{col}" for col in RAW_FD_COLUMNS if col not in conflict_cols
    )
    sql = f"""
        INSERT INTO archive.raw_football_data ({col_list})
        VALUES ({placeholders})
        ON CONFLICT (league_code, season_code, match_date, home_team_raw, away_team_raw)
        DO UPDATE SET
            {update_assignments},
            ingested_at = NOW();
    """

    total = 0
    with conn.cursor() as cur:
        for batch in _chunks(rows, batch_size):
            params = [
                tuple(
                    json.dumps(r.get(col)) if col == "raw_extra" and r.get(col) is not None else r.get(col)
                    for col in RAW_FD_COLUMNS
                )
                for r in batch
            ]
            cur.executemany(sql, params)
            total += len(batch)
    conn.commit()
    return total


RAW_US_COLUMNS: Tuple[str, ...] = (
    "understat_match_id",
    "league_code",
    "season_year",
    "kickoff_utc",
    "home_team_raw",
    "away_team_raw",
    "home_goals",
    "away_goals",
    "home_xg",
    "away_xg",
    "home_npxg",
    "away_npxg",
    "home_deep",
    "away_deep",
    "home_ppda",
    "away_ppda",
    "home_shots",
    "away_shots",
    "forecast_w",
    "forecast_d",
    "forecast_l",
)


def batch_upsert_understat(
    conn: Any,
    rows: List[Dict[str, Any]],
    batch_size: int = UPSERT_BATCH_SIZE,
) -> int:
    """Idempotently batch-upsert Understat rows into `archive.raw_understat`."""
    if not rows:
        return 0

    col_list = ", ".join(RAW_US_COLUMNS)
    placeholders = ", ".join(["%s"] * len(RAW_US_COLUMNS))
    update_assignments = ", ".join(
        f"{col} = EXCLUDED.{col}" for col in RAW_US_COLUMNS if col != "understat_match_id"
    )
    sql = f"""
        INSERT INTO archive.raw_understat ({col_list})
        VALUES ({placeholders})
        ON CONFLICT (understat_match_id)
        DO UPDATE SET
            {update_assignments},
            ingested_at = NOW();
    """

    total = 0
    with conn.cursor() as cur:
        for batch in _chunks(rows, batch_size):
            params = [tuple(r.get(col) for col in RAW_US_COLUMNS) for r in batch]
            cur.executemany(sql, params)
            total += len(batch)
    conn.commit()
    return total


RAW_FBREF_COLUMNS: Tuple[str, ...] = (
    "league_code",
    "season_code",
    "match_date",
    "home_team_raw",
    "away_team_raw",
    "home_xg",
    "away_xg",
    "home_npxg",
    "away_npxg",
    "home_poss",
    "away_poss",
    "raw_extra",
)


def batch_upsert_legacy_fbref(
    conn: Any,
    rows: List[Dict[str, Any]],
    batch_size: int = UPSERT_BATCH_SIZE,
) -> int:
    """Idempotently batch-upsert pre-2026 legacy FBref rows into `archive.raw_legacy_fbref`."""
    if not rows:
        return 0

    col_list = ", ".join(RAW_FBREF_COLUMNS)
    placeholders = ", ".join(["%s"] * len(RAW_FBREF_COLUMNS))
    conflict_cols = {"league_code", "season_code", "match_date", "home_team_raw", "away_team_raw"}
    update_assignments = ", ".join(
        f"{col} = EXCLUDED.{col}" for col in RAW_FBREF_COLUMNS if col not in conflict_cols
    )
    sql = f"""
        INSERT INTO archive.raw_legacy_fbref ({col_list})
        VALUES ({placeholders})
        ON CONFLICT (league_code, season_code, match_date, home_team_raw, away_team_raw)
        DO UPDATE SET
            {update_assignments},
            ingested_at = NOW();
    """

    total = 0
    with conn.cursor() as cur:
        for batch in _chunks(rows, batch_size):
            params = [
                tuple(
                    json.dumps(r.get(col)) if col == "raw_extra" and r.get(col) is not None else r.get(col)
                    for col in RAW_FBREF_COLUMNS
                )
                for r in batch
            ]
            cur.executemany(sql, params)
            total += len(batch)
    conn.commit()
    return total


CANONICAL_COLUMNS: Tuple[str, ...] = (
    "match_uid",
    "league_code",
    "season_code",
    "match_date",
    "kickoff_utc",
    "home_team_id",
    "away_team_id",
    "home_team_name",
    "away_team_name",
    "home_goals",
    "away_goals",
    "ht_home_goals",
    "ht_away_goals",
    "outcome_1x2",
    "btts_yes",
    "over_25",
    "goal_diff",
    "home_xg",
    "away_xg",
    "home_npxg",
    "away_npxg",
    "home_shots",
    "away_shots",
    "home_sot",
    "away_sot",
    "home_ppda",
    "away_ppda",
    "home_deep",
    "away_deep",
    "pin_open_h",
    "pin_open_d",
    "pin_open_a",
    "pin_close_h",
    "pin_close_d",
    "pin_close_a",
    "pin_open_over25",
    "pin_open_under25",
    "pin_close_over25",
    "pin_close_under25",
    "ah_line_open",
    "pin_open_ah_home",
    "pin_open_ah_away",
    "ah_line_close",
    "pin_close_ah_home",
    "pin_close_ah_away",
    "pin_open_prob_h",
    "pin_open_prob_d",
    "pin_open_prob_a",
    "pin_close_prob_h",
    "pin_close_prob_d",
    "pin_close_prob_a",
    "pin_open_prob_over25",
    "pin_open_prob_under25",
    "pin_close_prob_over25",
    "pin_close_prob_under25",
    "pin_open_prob_ah_home",
    "pin_open_prob_ah_away",
    "pin_close_prob_ah_home",
    "pin_close_prob_ah_away",
    "pin_overround_1x2_close",
    "pin_overround_ou25_close",
    "pin_overround_ah_close",
    "b365_h",
    "b365_d",
    "b365_a",
    "b365_over_25",
    "b365_under_25",
    "b365_ahh",
    "b365_aha",
    "b365_ch",
    "b365_cd",
    "b365_ca",
    "max_h",
    "max_d",
    "max_a",
    "avg_h",
    "avg_d",
    "avg_a",
    "max_over_25",
    "max_under_25",
    "avg_over_25",
    "avg_under_25",
    "max_ahh",
    "max_aha",
    "avg_ahh",
    "avg_aha",
    "bfeh",
    "bfed",
    "bfea",
    "bfech",
    "bfecd",
    "bfeca",
    "bfe_over_25",
    "bfe_under_25",
    "bfec_over_25",
    "bfec_under_25",
    "bfeahh",
    "bfeaha",
    "bfecahh",
    "bfecaha",
    "max_ch",
    "max_cd",
    "max_ca",
    "avg_ch",
    "avg_cd",
    "avg_ca",
    "b365c_over_25",
    "b365c_under_25",
    "max_c_over_25",
    "max_c_under_25",
    "avg_c_over_25",
    "avg_c_under_25",
    "b365cahh",
    "b365caha",
    "max_cahh",
    "max_caha",
    "avg_cahh",
    "avg_caha",
    "sharp_open_source_1x2",
    "sharp_open_prob_h",
    "sharp_open_prob_d",
    "sharp_open_prob_a",
    "sharp_open_source_ou25",
    "sharp_open_prob_over25",
    "sharp_open_prob_under25",
    "sharp_open_source_ah",
    "sharp_open_ah_line",
    "sharp_open_prob_ah_home",
    "sharp_open_prob_ah_away",
    "sharp_close_source_1x2",
    "sharp_close_prob_h",
    "sharp_close_prob_d",
    "sharp_close_prob_a",
    "sharp_close_overround_1x2",
    "sharp_close_source_ou25",
    "sharp_close_prob_over25",
    "sharp_close_prob_under25",
    "sharp_close_overround_ou25",
    "sharp_close_source_ah",
    "sharp_close_ah_line",
    "sharp_close_prob_ah_home",
    "sharp_close_prob_ah_away",
    "sharp_close_overround_ah",
    "has_pinnacle_close",
    "has_sharp_close",
    "has_xg",
    "understat_match_id",
)


def batch_upsert_canonical_matches(
    conn: Any,
    rows: List[Dict[str, Any]],
    batch_size: int = UPSERT_BATCH_SIZE,
    *,
    commit: bool = True,
) -> int:
    """Idempotently batch-upsert canonical matches into `archive.matches_canonical`."""
    if not rows:
        return 0

    col_list = ", ".join(CANONICAL_COLUMNS)
    placeholders = ", ".join(["%s"] * len(CANONICAL_COLUMNS))
    update_assignments = ", ".join(
        f"{col} = EXCLUDED.{col}" for col in CANONICAL_COLUMNS if col != "match_uid"
    )
    sql = f"""
        INSERT INTO archive.matches_canonical ({col_list})
        VALUES ({placeholders})
        ON CONFLICT (match_uid)
        DO UPDATE SET
            {update_assignments},
            updated_at = NOW();
    """

    total = 0
    with conn.cursor() as cur:
        for batch in _chunks(rows, batch_size):
            params = [tuple(r.get(col) for col in CANONICAL_COLUMNS) for r in batch]
            cur.executemany(sql, params)
            total += len(batch)
    if commit:
        conn.commit()
    return total


def batch_upsert_unmapped_aliases(
    conn: Any,
    unmapped: List[Dict[str, Any]],
) -> int:
    """Record unresolved team aliases into `archive.unmapped_team_aliases`."""
    if not unmapped:
        return 0

    sql = """
        INSERT INTO archive.unmapped_team_aliases (
            source, league_code, source_team_name, suggested_id, suggested_name, similarity_score
        )
        VALUES (%s, %s, %s, %s, %s, %s)
        ON CONFLICT (source, league_code, source_team_name)
        DO UPDATE SET
            suggested_id = COALESCE(EXCLUDED.suggested_id, archive.unmapped_team_aliases.suggested_id),
            suggested_name = COALESCE(EXCLUDED.suggested_name, archive.unmapped_team_aliases.suggested_name),
            similarity_score = COALESCE(EXCLUDED.similarity_score, archive.unmapped_team_aliases.similarity_score),
            last_seen_at = NOW(),
            occurrence_count = archive.unmapped_team_aliases.occurrence_count + 1;
    """
    with conn.cursor() as cur:
        cur.executemany(
            sql,
            [
                (
                    u["source"],
                    u["league_code"],
                    u["source_team_name"],
                    u.get("suggested_id"),
                    u.get("suggested_name"),
                    u.get("similarity_score"),
                )
                for u in unmapped
            ],
        )
    conn.commit()
    return len(unmapped)


def fetch_archive_verification_report(conn: Any) -> Dict[str, Any]:
    """Collect comprehensive coverage, row counts, unmapped count, and exact MB storage footprint."""
    _, dict_row = _require_psycopg()
    with conn.cursor(row_factory=dict_row) as cur:
        cur.execute("SELECT * FROM archive.v_archive_coverage_summary;")
        coverage_rows = list(cur.fetchall())

        cur.execute(
            """
            SELECT
                COUNT(*) AS total_canonical_matches,
                COUNT(*) FILTER (WHERE has_pinnacle_close) AS pinnacle_close_matches,
                COUNT(*) FILTER (WHERE has_sharp_close) AS sharp_close_matches,
                COUNT(*) FILTER (WHERE has_xg) AS xg_matches
            FROM archive.matches_canonical;
            """
        )
        totals = dict(cur.fetchone() or {})

        cur.execute(
            """
            SELECT COALESCE(sharp_close_source_1x2, 'missing') AS source, COUNT(*) AS cnt
            FROM archive.matches_canonical
            GROUP BY 1
            ORDER BY cnt DESC;
            """
        )
        sharp_source_breakdown = {str(r["source"]): int(r["cnt"]) for r in cur.fetchall()}

        cur.execute(
            """
            SELECT
                COUNT(*) AS top5_matches,
                COUNT(*) FILTER (WHERE mc.has_xg) AS top5_xg_matches
            FROM archive.matches_canonical mc
            JOIN archive.leagues l ON l.league_code = mc.league_code
            WHERE l.understat_slug IS NOT NULL;
            """
        )
        top5_totals = dict(cur.fetchone() or {})

        cur.execute("SELECT COUNT(*) AS raw_fd_count FROM archive.raw_football_data;")
        raw_fd_count = cur.fetchone()["raw_fd_count"]

        cur.execute("SELECT COUNT(*) AS raw_us_count FROM archive.raw_understat;")
        raw_us_count = cur.fetchone()["raw_us_count"]

        cur.execute("SELECT COUNT(*) AS unmapped_alias_count FROM archive.unmapped_team_aliases;")
        unmapped_alias_count = cur.fetchone()["unmapped_alias_count"]

        cur.execute(
            """
            SELECT
                c.relname AS table_name,
                pg_total_relation_size(c.oid) AS total_bytes,
                ROUND(pg_total_relation_size(c.oid) / (1024.0 * 1024.0), 4) AS total_mb
            FROM pg_class c
            JOIN pg_namespace n ON n.oid = c.relnamespace
            WHERE n.nspname = 'archive'
              AND c.relkind IN ('r', 'p')
            ORDER BY pg_total_relation_size(c.oid) DESC;
            """
        )
        table_sizes = list(cur.fetchall())

    total_bytes = sum(int(r["total_bytes"]) for r in table_sizes)
    total_mb = round(total_bytes / (1024.0 * 1024.0), 4)

    total_matches = int(totals.get("total_canonical_matches") or 0)
    pin_matches = int(totals.get("pinnacle_close_matches") or 0)
    sharp_matches = int(totals.get("sharp_close_matches") or 0)
    xg_matches = int(totals.get("xg_matches") or 0)
    top5_matches = int(top5_totals.get("top5_matches") or 0)
    top5_xg = int(top5_totals.get("top5_xg_matches") or 0)

    return {
        "total_canonical_matches": total_matches,
        "raw_football_data_rows": int(raw_fd_count),
        "raw_understat_rows": int(raw_us_count),
        "pinnacle_close_matches": pin_matches,
        "pinnacle_close_pct": round(100.0 * pin_matches / total_matches, 2) if total_matches else 0.0,
        "sharp_close_matches": sharp_matches,
        "sharp_close_pct": round(100.0 * sharp_matches / total_matches, 2) if total_matches else 0.0,
        "sharp_close_source_breakdown": sharp_source_breakdown,
        "xg_matches": xg_matches,
        "xg_overall_pct": round(100.0 * xg_matches / total_matches, 2) if total_matches else 0.0,
        "top5_matches": top5_matches,
        "top5_xg_join_pct": round(100.0 * top5_xg / top5_matches, 2) if top5_matches else 0.0,
        "unmapped_alias_count": int(unmapped_alias_count),
        "archive_schema_bytes": total_bytes,
        "archive_schema_mb": total_mb,
        "supabase_free_tier_limit_mb": 500.0,
        "free_tier_utilization_pct": round(100.0 * total_mb / 500.0, 2),
        "table_sizes": table_sizes,
        "coverage_by_league_season": coverage_rows,
    }
