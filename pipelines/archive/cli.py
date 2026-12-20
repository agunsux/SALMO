"""
SALMO / HandicapLab — Historical Football Data Archive CLI.

Commands:
  migrate             Apply SQL migrations in db/migrations/archive/
  backfill            Ingest multiple seasons from Football-Data + Understat & canonicalize
  sync                Weekly sync of active season (default 2627) & canonicalize
  canonicalize        Join raw_football_data + raw_understat -> archive.matches_canonical
  verify              Print row counts, Pinnacle close %, xG join %, & schema size in MB
  export-unmapped     Export unresolved team aliases (CSV or JSON) for manual mapping
  import-legacy-fbref One-off importer for pre-2026 archived FBref CSV/Parquet files ONLY
"""

from __future__ import annotations

import argparse
import csv
import json
import logging
import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional

# Allow direct invocation via `python pipelines/archive/cli.py` without setting PYTHONPATH
_REPO_ROOT = str(Path(__file__).resolve().parents[2])
if _REPO_ROOT not in sys.path:
    sys.path.insert(0, _REPO_ROOT)

from pipelines.archive.config import (
    CURRENT_SEASON,
    DEFAULT_BACKFILL_LEAGUES,
    DEFAULT_CACHE_DIR,
    DEFAULT_EXTRA_MIN_SEASON_YEAR,
    DEFAULT_LOCAL_FD_DIR,
    DEFAULT_SEASONS,
    LEAGUE_REGISTRY,
    MIGRATIONS_DIR,
    is_extra_csv_league,
    season_code_to_understat_year,
    validate_league_codes,
    validate_season_codes,
)
from pipelines.archive.db import (
    apply_migrations,
    batch_upsert_football_data,
    batch_upsert_legacy_fbref,
    batch_upsert_understat,
    fetch_archive_verification_report,
    get_connection,
    get_last_successful_sha256,
    log_ingestion_run,
)
from pipelines.archive.sources.football_data import (
    build_football_data_extra_url,
    build_football_data_url,
    fetch_football_data_csv,
    fetch_football_data_extra_csv,
    parse_football_data_csv,
    parse_football_data_extra_csv,
)
from pipelines.archive.sources.legacy_fbref import load_legacy_fbref_file
from pipelines.archive.sources.understat import (
    fetch_understat_league_season,
    parse_understat_matches,
)
from pipelines.archive.transform.canonicalize import canonicalize_database

logger = logging.getLogger("salmo.archive")


def _configure_logging(verbose: bool = False) -> None:
    level = logging.DEBUG if verbose else logging.INFO
    logging.basicConfig(
        level=level,
        format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
        datefmt="%Y-%m-%d %H:%M:%S",
    )


def _split_csv_arg(value: str) -> List[str]:
    return [part.strip() for part in value.split(",") if part.strip()]


def cmd_migrate(args: argparse.Namespace) -> int:
    sql_files = sorted(MIGRATIONS_DIR.glob("*.sql"))
    if args.dry_run:
        print(f"[DRY-RUN] Found {len(sql_files)} migration(s) in {MIGRATIONS_DIR}:")
        for f in sql_files:
            print(f"  - {f.name}")
        return 0

    with get_connection() as conn:
        applied = apply_migrations(conn, MIGRATIONS_DIR, dry_run=False)
    print(f"Applied {len(applied)} migration(s): {', '.join(applied)}")
    return 0


def _run_ingestion(
    *,
    leagues: List[str],
    seasons: List[str],
    sources: List[str],
    dry_run: bool,
    force: bool,
    skip_canonicalize: bool,
    local_fd_dir: Optional[Path],
    prefer_local_fd: bool,
    cache_dir: Optional[Path],
    min_extra_year: int = DEFAULT_EXTRA_MIN_SEASON_YEAR,
) -> int:
    standard_leagues = [lg for lg in leagues if not is_extra_csv_league(lg)]
    extra_leagues = [lg for lg in leagues if is_extra_csv_league(lg)]

    if dry_run:
        fd_jobs = (
            [(lg, sc, build_football_data_url(lg, sc)) for sc in seasons for lg in standard_leagues]
            + [(lg, f"extra(>={min_extra_year})", build_football_data_extra_url(lg)) for lg in extra_leagues]
            if "football_data" in sources
            else []
        )
        us_jobs = [
            (lg, sc, season_code_to_understat_year(sc), LEAGUE_REGISTRY[lg].understat_slug)
            for sc in seasons
            for lg in standard_leagues
            if LEAGUE_REGISTRY[lg].understat_slug is not None
        ] if "understat" in sources else []

        print("=== SALMO ARCHIVE PIPELINE [DRY-RUN PLAN] ===")
        print(f"Leagues ({len(leagues)}): {', '.join(leagues)}")
        print(f"Seasons ({len(seasons)}): {', '.join(seasons)}")
        if extra_leagues:
            print(f"Extra /new/*.csv leagues ({len(extra_leagues)}, min_year>={min_extra_year}): {', '.join(extra_leagues)}")
        print(f"Sources: {', '.join(sources)}")
        print(f"Football-Data CSV jobs planned: {len(fd_jobs)}")
        for lg, sc, url in fd_jobs[:12]:
            print(f"  [FD] {lg} {sc} -> {url}")
        if len(fd_jobs) > 12:
            print(f"  ... (+{len(fd_jobs) - 12} more Football-Data CSV jobs)")
        print(f"Understat Top-5 jobs planned: {len(us_jobs)}")
        for lg, sc, yr, slug in us_jobs[:12]:
            print(f"  [US] {lg} ({slug}) {sc} [year={yr}]")
        if len(us_jobs) > 12:
            print(f"  ... (+{len(us_jobs) - 12} more Understat jobs)")
        print(f"Post-ingest canonicalization: {'SKIPPED' if skip_canonicalize else 'ENABLED'}")
        print("[DRY-RUN] Zero network requests and zero database writes performed.")
        return 0

    fd_upserted_total = 0
    fd_skipped_total = 0
    us_upserted_total = 0
    us_skipped_total = 0
    errors: List[str] = []

    with get_connection() as conn:
        if "football_data" in sources:
            for sc in seasons:
                for lg in standard_leagues:
                    started = datetime.now(timezone.utc)
                    url = build_football_data_url(lg, sc)
                    try:
                        fetched = fetch_football_data_csv(
                            lg,
                            sc,
                            local_dir=local_fd_dir,
                            cache_dir=cache_dir,
                            prefer_local=prefer_local_fd,
                        )
                        if fetched is None:
                            logger.info("[FD] %s %s not published yet; skipping.", lg, sc)
                            continue

                        if not force:
                            prev_sha = get_last_successful_sha256(conn, "football_data", lg, sc)
                            if prev_sha == fetched.content_sha256:
                                fd_skipped_total += 1
                                log_ingestion_run(
                                    conn,
                                    source="football_data",
                                    league_code=lg,
                                    season_code=sc,
                                    source_url=fetched.source_url,
                                    content_sha256=fetched.content_sha256,
                                    rows_fetched=0,
                                    rows_upserted=0,
                                    status="skipped_unchanged",
                                    started_at=started,
                                )
                                logger.info("[FD] %s %s unchanged (sha256=%s...); skipped.", lg, sc, fetched.content_sha256[:10])
                                continue

                        rows = parse_football_data_csv(fetched.raw_bytes, lg, sc)
                        upserted = batch_upsert_football_data(conn, rows)
                        fd_upserted_total += upserted
                        log_ingestion_run(
                            conn,
                            source="football_data",
                            league_code=lg,
                            season_code=sc,
                            source_url=fetched.source_url,
                            content_sha256=fetched.content_sha256,
                            rows_fetched=len(rows),
                            rows_upserted=upserted,
                            status="success",
                            started_at=started,
                        )
                        logger.info("[FD] %s %s: parsed=%d upserted=%d", lg, sc, len(rows), upserted)
                    except Exception as exc:
                        msg = f"[FD] {lg} {sc} failed: {exc}"
                        logger.error(msg)
                        errors.append(msg)
                        log_ingestion_run(
                            conn,
                            source="football_data",
                            league_code=lg,
                            season_code=sc,
                            source_url=url,
                            content_sha256=None,
                            rows_fetched=0,
                            rows_upserted=0,
                            status="failed",
                            error_message=str(exc)[:1000],
                            started_at=started,
                        )

            for lg in extra_leagues:
                started = datetime.now(timezone.utc)
                url = build_football_data_extra_url(lg)
                try:
                    fetched = fetch_football_data_extra_csv(
                        lg,
                        local_dir=local_fd_dir,
                        cache_dir=cache_dir,
                        prefer_local=prefer_local_fd,
                    )
                    if fetched is None:
                        logger.info("[FD/NEW] %s not available; skipping.", lg)
                        continue

                    if not force:
                        prev_sha = get_last_successful_sha256(conn, "football_data", lg, "extra")
                        if prev_sha == fetched.content_sha256:
                            fd_skipped_total += 1
                            log_ingestion_run(
                                conn,
                                source="football_data",
                                league_code=lg,
                                season_code="extra",
                                source_url=fetched.source_url,
                                content_sha256=fetched.content_sha256,
                                rows_fetched=0,
                                rows_upserted=0,
                                status="skipped_unchanged",
                                started_at=started,
                            )
                            logger.info("[FD/NEW] %s unchanged (sha256=%s...); skipped.", lg, fetched.content_sha256[:10])
                            continue

                    rows = parse_football_data_extra_csv(fetched.raw_bytes, lg, min_year=min_extra_year)
                    upserted = batch_upsert_football_data(conn, rows)
                    fd_upserted_total += upserted
                    parsed_seasons = sorted({str(r["season_code"]) for r in rows})
                    log_ingestion_run(
                        conn,
                        source="football_data",
                        league_code=lg,
                        season_code="extra",
                        source_url=fetched.source_url,
                        content_sha256=fetched.content_sha256,
                        rows_fetched=len(rows),
                        rows_upserted=upserted,
                        status="success",
                        started_at=started,
                    )
                    logger.info(
                        "[FD/NEW] %s (min_year>=%d): parsed=%d upserted=%d seasons=%s",
                        lg, min_extra_year, len(rows), upserted, parsed_seasons,
                    )
                except Exception as exc:
                    msg = f"[FD/NEW] {lg} failed: {exc}"
                    logger.error(msg)
                    errors.append(msg)
                    log_ingestion_run(
                        conn,
                        source="football_data",
                        league_code=lg,
                        season_code="extra",
                        source_url=url,
                        content_sha256=None,
                        rows_fetched=0,
                        rows_upserted=0,
                        status="failed",
                        error_message=str(exc)[:1000],
                        started_at=started,
                    )

        if "understat" in sources:
            for sc in seasons:
                season_year = season_code_to_understat_year(sc)
                for lg in standard_leagues:
                    if not LEAGUE_REGISTRY[lg].understat_slug:
                        continue
                    started = datetime.now(timezone.utc)
                    try:
                        fetched_us = fetch_understat_league_season(
                            lg,
                            season_year,
                            cache_dir=cache_dir,
                            use_cache=not force,
                        )
                        if fetched_us is None:
                            continue

                        if not force:
                            prev_sha = get_last_successful_sha256(conn, "understat", lg, sc)
                            if prev_sha == fetched_us.content_sha256:
                                us_skipped_total += 1
                                log_ingestion_run(
                                    conn,
                                    source="understat",
                                    league_code=lg,
                                    season_code=sc,
                                    source_url=fetched_us.source_url,
                                    content_sha256=fetched_us.content_sha256,
                                    rows_fetched=0,
                                    rows_upserted=0,
                                    status="skipped_unchanged",
                                    started_at=started,
                                )
                                logger.info("[US] %s %s unchanged; skipped.", lg, sc)
                                continue

                        rows = parse_understat_matches(
                            fetched_us.dates_data,
                            fetched_us.teams_data,
                            lg,
                            season_year,
                        )
                        upserted = batch_upsert_understat(conn, rows)
                        us_upserted_total += upserted
                        log_ingestion_run(
                            conn,
                            source="understat",
                            league_code=lg,
                            season_code=sc,
                            source_url=fetched_us.source_url,
                            content_sha256=fetched_us.content_sha256,
                            rows_fetched=len(rows),
                            rows_upserted=upserted,
                            status="success",
                            started_at=started,
                        )
                        logger.info("[US] %s %s (year=%d): parsed=%d upserted=%d", lg, sc, season_year, len(rows), upserted)
                    except Exception as exc:
                        msg = f"[US] {lg} {sc} failed: {exc}"
                        logger.error(msg)
                        errors.append(msg)
                        log_ingestion_run(
                            conn,
                            source="understat",
                            league_code=lg,
                            season_code=sc,
                            source_url=None,
                            content_sha256=None,
                            rows_fetched=0,
                            rows_upserted=0,
                            status="failed",
                            error_message=str(exc)[:1000],
                            started_at=started,
                        )

        canon_summaries = []
        if not skip_canonicalize and not errors:
            if standard_leagues:
                canon_summaries.append(
                    canonicalize_database(conn, leagues=standard_leagues, seasons=seasons, dry_run=False)
                )
            if extra_leagues:
                canon_summaries.append(
                    canonicalize_database(conn, leagues=extra_leagues, seasons=None, dry_run=False)
                )
        elif errors and not skip_canonicalize:
            logger.warning("Skipping canonicalization because ingestion failed; retry after resolving errors.")

    print("=== INGESTION SUMMARY ===")
    print(f"Football-Data: upserted={fd_upserted_total}, skipped_unchanged={fd_skipped_total}")
    print(f"Understat:     upserted={us_upserted_total}, skipped_unchanged={us_skipped_total}")
    if canon_summaries:
        print(
            f"Canonicalized: upserted={sum(s.canonical_rows_upserted for s in canon_summaries)}, "
            f"pinnacle_close={sum(s.pinnacle_close_count for s in canon_summaries)}, "
            f"sharp_close={sum(s.sharp_close_count for s in canon_summaries)}, "
            f"understat_matched={sum(s.understat_matched for s in canon_summaries)}, "
            f"understat_unmatched={sum(s.understat_unmatched for s in canon_summaries)}, "
            f"unresolved_aliases={sum(len(s.unresolved_aliases) for s in canon_summaries)}"
        )
    if errors:
        print(f"Errors ({len(errors)}):")
        for err in errors:
            print(f"  - {err}")
        return 1
    return 0


def cmd_backfill(args: argparse.Namespace) -> int:
    leagues = validate_league_codes(_split_csv_arg(args.leagues))
    seasons = validate_season_codes(_split_csv_arg(args.seasons))
    sources = [s.strip().lower() for s in _split_csv_arg(args.sources)]
    for s in sources:
        if s not in {"football_data", "understat"}:
            raise ValueError(f"Unsupported source: {s!r} (choose football_data, understat)")

    return _run_ingestion(
        leagues=leagues,
        seasons=seasons,
        sources=sources,
        dry_run=args.dry_run,
        force=args.force,
        skip_canonicalize=args.skip_canonicalize,
        local_fd_dir=Path(args.local_fd_dir) if args.local_fd_dir else DEFAULT_LOCAL_FD_DIR,
        prefer_local_fd=args.prefer_local,
        cache_dir=Path(args.cache_dir) if args.cache_dir else DEFAULT_CACHE_DIR,
        min_extra_year=args.min_extra_year,
    )


def cmd_sync(args: argparse.Namespace) -> int:
    leagues = validate_league_codes(_split_csv_arg(args.leagues))
    seasons = validate_season_codes(_split_csv_arg(args.season))
    sources = ["football_data"] if args.skip_understat else ["football_data", "understat"]
    return _run_ingestion(
        leagues=leagues,
        seasons=seasons,
        sources=sources,
        dry_run=args.dry_run,
        force=args.force,
        skip_canonicalize=False,
        local_fd_dir=Path(args.local_fd_dir) if args.local_fd_dir else DEFAULT_LOCAL_FD_DIR,
        prefer_local_fd=args.prefer_local,
        cache_dir=Path(args.cache_dir) if args.cache_dir else DEFAULT_CACHE_DIR,
        min_extra_year=args.min_extra_year,
    )


def cmd_canonicalize(args: argparse.Namespace) -> int:
    leagues = validate_league_codes(_split_csv_arg(args.leagues)) if args.leagues else None
    seasons = validate_season_codes(_split_csv_arg(args.seasons)) if args.seasons else None
    with get_connection() as conn:
        summary = canonicalize_database(conn, leagues=leagues, seasons=seasons, dry_run=args.dry_run)
    print(
        json.dumps(
            {
                "dry_run": args.dry_run,
                "raw_football_data_rows": summary.raw_football_data_rows,
                "raw_understat_rows": summary.raw_understat_rows,
                "canonical_rows_built": summary.canonical_rows_built,
                "canonical_rows_upserted": summary.canonical_rows_upserted,
                "pinnacle_close_count": summary.pinnacle_close_count,
                "sharp_close_count": summary.sharp_close_count,
                "understat_matched": summary.understat_matched,
                "understat_unmatched": summary.understat_unmatched,
                "unresolved_alias_count": len(summary.unresolved_aliases),
            },
            indent=2,
        )
    )
    return 0


def cmd_verify(args: argparse.Namespace) -> int:
    with get_connection() as conn:
        report = fetch_archive_verification_report(conn)

    if args.json:
        print(json.dumps(report, indent=2, default=str))
        return 0

    print("=========================================================================")
    print("SALMO HISTORICAL ARCHIVE — SUPABASE POSTGRESQL VERIFICATION REPORT")
    print("=========================================================================")
    print(f"Canonical Matches:       {report['total_canonical_matches']:,}")
    print(f"Raw Football-Data Rows:  {report['raw_football_data_rows']:,}")
    print(f"Raw Understat Rows:      {report['raw_understat_rows']:,}")
    print(
        f"Pinnacle Close Coverage: {report['pinnacle_close_matches']:,} / "
        f"{report['total_canonical_matches']:,} ({report['pinnacle_close_pct']:.2f}%)"
    )
    print(
        f"Unified Sharp Close:     {report['sharp_close_matches']:,} / "
        f"{report['total_canonical_matches']:,} ({report['sharp_close_pct']:.2f}%) "
        f"[sources: {report.get('sharp_close_source_breakdown', {})}]"
    )
    print(
        f"Understat xG Join (Top5): {report['xg_matches']:,} / "
        f"{report['top5_matches']:,} ({report['top5_xg_join_pct']:.2f}%)"
    )
    print(f"Unresolved Team Aliases: {report['unmapped_alias_count']:,}")
    print(
        f"Archive Schema Size:     {report['archive_schema_mb']:.4f} MB / "
        f"{report['supabase_free_tier_limit_mb']:.0f} MB "
        f"({report['free_tier_utilization_pct']:.2f}% of Supabase Free Tier)"
    )

    if report["table_sizes"]:
        print("\n--- Per-Table Footprint (pg_total_relation_size) ---")
        for t in report["table_sizes"]:
            print(f"  archive.{t['table_name']:<24} {float(t['total_mb']):>8.4f} MB ({int(t['total_bytes']):,} bytes)")

    if report["coverage_by_league_season"]:
        print("\n--- Coverage by League & Season ---")
        print(f"  {'League':<6} {'Season':<6} {'Matches':>8} {'PinClose%':>10} {'Sharp%':>8} {'xG%':>8} {'Date Range'}")
        for r in report["coverage_by_league_season"]:
            xg_str = f"{float(r['xg_coverage_pct'] or 0):>6.1f}%" if r["expects_xg"] else "    N/A"
            sharp_str = f"{float(r.get('sharp_close_pct') or 0):>6.1f}%"
            print(
                f"  {r['league_code']:<6} {r['season_code']:<6} {int(r['total_matches']):>8} "
                f"{float(r['pinnacle_close_pct'] or 0):>9.1f}% {sharp_str} {xg_str} "
                f"{r['first_match_date']} .. {r['last_match_date']}"
            )
    print("=========================================================================")
    return 0


def cmd_export_unmapped(args: argparse.Namespace) -> int:
    from psycopg.rows import dict_row  # type: ignore

    with get_connection() as conn:
        with conn.cursor(row_factory=dict_row) as cur:
            cur.execute(
                """
                SELECT source, league_code, source_team_name, suggested_id,
                       suggested_name, similarity_score, occurrence_count,
                       first_seen_at, last_seen_at
                FROM archive.unmapped_team_aliases
                ORDER BY league_code, source, occurrence_count DESC, source_team_name;
                """
            )
            rows = list(cur.fetchall())

    out_path = Path(args.output) if args.output else None
    if args.format == "json":
        payload = json.dumps(rows, indent=2, default=str)
        if out_path:
            out_path.parent.mkdir(parents=True, exist_ok=True)
            out_path.write_text(payload, encoding="utf-8")
            print(f"Exported {len(rows)} unmapped alias(es) to {out_path}")
        else:
            print(payload)
    else:
        fieldnames = [
            "source",
            "league_code",
            "source_team_name",
            "suggested_id",
            "suggested_name",
            "similarity_score",
            "occurrence_count",
            "first_seen_at",
            "last_seen_at",
        ]
        if out_path:
            out_path.parent.mkdir(parents=True, exist_ok=True)
            with out_path.open("w", newline="", encoding="utf-8") as f:
                writer = csv.DictWriter(f, fieldnames=fieldnames)
                writer.writeheader()
                writer.writerows(rows)
            print(f"Exported {len(rows)} unmapped alias(es) to {out_path}")
        else:
            writer = csv.DictWriter(sys.stdout, fieldnames=fieldnames)
            writer.writeheader()
            writer.writerows(rows)
    return 0


def cmd_import_legacy_fbref(args: argparse.Namespace) -> int:
    leagues = validate_league_codes([args.league])
    seasons = validate_season_codes([args.season])
    rows = load_legacy_fbref_file(Path(args.file), leagues[0], seasons[0])
    if args.dry_run:
        print(f"[DRY-RUN] Validated {len(rows)} pre-2026 legacy FBref rows from {args.file}")
        return 0
    with get_connection() as conn:
        upserted = batch_upsert_legacy_fbref(conn, rows)
    print(f"Upserted {upserted} pre-2026 legacy FBref row(s) into archive.raw_legacy_fbref")
    return 0


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="salmo-archive",
        description="SALMO Historical Football Data Archive ETL -> Supabase PostgreSQL",
    )
    parser.add_argument("-v", "--verbose", action="store_true", help="Enable debug logging")
    sub = parser.add_subparsers(dest="command", required=True)

    # migrate
    p_mig = sub.add_parser("migrate", help="Apply SQL migrations in db/migrations/archive/")
    p_mig.add_argument("--dry-run", action="store_true", help="Print migrations without executing")
    p_mig.set_defaults(func=cmd_migrate)

    # backfill
    p_bf = sub.add_parser("backfill", help="Backfill historical seasons from Football-Data + Understat")
    p_bf.add_argument(
        "--leagues",
        default=",".join(DEFAULT_BACKFILL_LEAGUES),
        help="Comma-separated league codes (default: Top 5 + Tier 2 European leagues)",
    )
    p_bf.add_argument(
        "--seasons",
        default=",".join(DEFAULT_SEASONS),
        help="Comma-separated 4-digit season codes (default: 2122,2223,2324,2425,2526,2627)",
    )
    p_bf.add_argument(
        "--sources",
        default="football_data,understat",
        help="Comma-separated sources: football_data,understat",
    )
    p_bf.add_argument("--dry-run", action="store_true", help="Plan backfill without network or DB writes")
    p_bf.add_argument("--force", action="store_true", help="Ignore SHA-256 skip and cache")
    p_bf.add_argument("--skip-canonicalize", action="store_true", help="Skip canonicalization step")
    p_bf.add_argument("--local-fd-dir", default=None, help="Directory with local Football-Data CSVs")
    p_bf.add_argument("--prefer-local", action="store_true", help="Read Football-Data CSVs from local-fd-dir first")
    p_bf.add_argument("--cache-dir", default=None, help="Local disk cache directory for downloads")
    p_bf.add_argument(
        "--min-extra-year",
        type=int,
        default=DEFAULT_EXTRA_MIN_SEASON_YEAR,
        help="Minimum starting season year for /new/*.csv leagues (default: 2021)",
    )
    p_bf.set_defaults(func=cmd_backfill)

    # sync
    p_sync = sub.add_parser("sync", help="Incremental sync for the current active season")
    p_sync.add_argument("--leagues", default=",".join(DEFAULT_BACKFILL_LEAGUES))
    p_sync.add_argument("--season", default=CURRENT_SEASON, help="Active season code(s), comma-separated")
    p_sync.add_argument("--skip-understat", action="store_true", help="Skip Understat sync")
    p_sync.add_argument("--dry-run", action="store_true")
    p_sync.add_argument("--force", action="store_true")
    p_sync.add_argument("--local-fd-dir", default=None)
    p_sync.add_argument("--prefer-local", action="store_true")
    p_sync.add_argument("--cache-dir", default=None)
    p_sync.add_argument(
        "--min-extra-year",
        type=int,
        default=DEFAULT_EXTRA_MIN_SEASON_YEAR,
        help="Minimum starting season year for /new/*.csv leagues (default: 2021)",
    )
    p_sync.set_defaults(func=cmd_sync)

    # canonicalize
    p_can = sub.add_parser("canonicalize", help="Merge raw tables into archive.matches_canonical")
    p_can.add_argument("--leagues", default=None, help="Optional comma-separated league filter")
    p_can.add_argument("--seasons", default=None, help="Optional comma-separated season filter")
    p_can.add_argument("--dry-run", action="store_true")
    p_can.set_defaults(func=cmd_canonicalize)

    # verify
    p_ver = sub.add_parser("verify", help="Verify coverage metrics and archive schema storage size (MB)")
    p_ver.add_argument("--json", action="store_true", help="Emit machine-readable JSON")
    p_ver.set_defaults(func=cmd_verify)

    # export-unmapped
    p_unm = sub.add_parser("export-unmapped", help="Export unresolved team aliases")
    p_unm.add_argument("--output", "-o", default=None, help="Output file path (stdout if omitted)")
    p_unm.add_argument("--format", choices=("csv", "json"), default="csv")
    p_unm.set_defaults(func=cmd_export_unmapped)

    # import-legacy-fbref
    p_fb = sub.add_parser(
        "import-legacy-fbref",
        help="One-off read-only importer for pre-2026 archived FBref CSV/Parquet files",
    )
    p_fb.add_argument("--file", required=True, help="Path to archived .csv or .parquet file")
    p_fb.add_argument("--league", required=True, help="League code (e.g. E0)")
    p_fb.add_argument("--season", required=True, help="4-digit season code (e.g. 2425)")
    p_fb.add_argument("--dry-run", action="store_true")
    p_fb.set_defaults(func=cmd_import_legacy_fbref)

    return parser


def main(argv: Optional[List[str]] = None) -> int:
    # Load .env if python-dotenv is installed (does not overwrite already-exported env vars)
    try:
        from dotenv import load_dotenv  # type: ignore

        load_dotenv(override=False)
    except ImportError:
        pass

    parser = build_parser()
    args = parser.parse_args(argv)
    _configure_logging(verbose=args.verbose)
    return int(args.func(args))


if __name__ == "__main__":
    sys.exit(main())
