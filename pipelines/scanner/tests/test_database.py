import os
from datetime import datetime, timedelta, timezone
from uuid import uuid4

import pytest

from pipelines.archive.db import get_connection
from pipelines.scanner.providers import quota_available, reserve
from pipelines.scanner.seal import digest, insert_pick


def test_quota_cap():
    assert quota_available(229, 0, 0, 0, 0, 250, 250, 1)
    assert not quota_available(230, 0, 0, 0, 0, 250, 250, 1)
    assert not quota_available(195, 2, 100, 3, 0, 250, 200, 1)
    assert not quota_available(0, 0, 0, 0, 230, 250, 250, 1)


@pytest.mark.skipif(not os.getenv("SALMO_LEDGER_TEST_DB_URL"), reason="requires migrated test database")
def test_live_rls_seal_immutability_and_quota():
    from psycopg import errors

    with get_connection(os.environ["SALMO_LEDGER_TEST_DB_URL"]) as conn, conn.transaction(force_rollback=True):
        # 1. Published HIGH_CONFIDENCE, published STANDARD_VALUE (including Popular 3.2% EV!), and SHADOW picks
        cases = [
            ("I1", "HIGH_DISPARITY", "HIGH_CONFIDENCE", True, 4.0, "ML", None, "HOME"),
            ("E0", "POPULAR", "STANDARD_VALUE", True, 3.2, "OU", 2.25, "OVER"),
            ("I1", "HIGH_DISPARITY", "SHADOW", False, 3.5, "BTTS", None, "YES"),
        ]
        last_pid = None
        for code, grp, tier, pub, ev, mkt, line, side in cases:
            key = "verify:" + str(uuid4())
            row = dict(
                fixture_key=key,
                provider_id=key,
                result_id=None,
                league_code=code,
                league_name="Verification",
                group=grp,
                home="Synthetic Home",
                away="Synthetic Away",
                kickoff=datetime.now(timezone.utc) + timedelta(hours=2),
                market=mkt,
                line=line,
                side=side,
                book="22bet",
                odds=2.0,
                prob=0.52,
                ev=ev,
                model=None,
                regime="MID_SEASON",
                tier=tier,
                strategy="M4_TOPDOWN_SHARP",
                sharp="pinnacle",
                published=pub,
            )
            pid, seal = insert_pick(conn, row)
            last_pid = pid
            payload = conn.execute("SELECT seal_payload FROM public.salmo_picks_ledger WHERE pick_id=%s", (pid,)).fetchone()[0]
            assert digest(payload) == seal
            assert insert_pick(conn, row) is None  # Idempotent UNIQUE(fixture_key, market)

            # Pre-kickoff prediction edits, deletes, and premature settlement MUST fail
            with pytest.raises(errors.RaiseException), conn.transaction():
                conn.execute("UPDATE public.salmo_picks_ledger SET best_odds=2.01 WHERE pick_id=%s", (pid,))
            with pytest.raises(errors.RaiseException), conn.transaction():
                conn.execute("DELETE FROM public.salmo_picks_ledger WHERE pick_id=%s", (pid,))
            with pytest.raises(errors.RaiseException), conn.transaction():
                conn.execute(
                    "UPDATE public.salmo_picks_ledger SET settled_at=clock_timestamp(), settlement_status=%s, pnl_units=0 WHERE pick_id=%s",
                    ("VOID", pid),
                )

            # RLS: anon sees ONLY published picks, cannot mutate public ledger, cannot access archive
            conn.execute("SET LOCAL ROLE anon")
            assert bool(conn.execute("SELECT 1 FROM public.salmo_picks_ledger WHERE pick_id=%s", (pid,)).fetchone()) is pub
            with pytest.raises(errors.InsufficientPrivilege), conn.transaction():
                conn.execute("UPDATE public.salmo_picks_ledger SET best_odds=2 WHERE pick_id=%s", (pid,))
            with pytest.raises(errors.InsufficientPrivilege), conn.transaction():
                conn.execute("INSERT INTO public.salmo_picks_ledger DEFAULT VALUES")
            with pytest.raises(errors.InsufficientPrivilege), conn.transaction():
                conn.execute("SELECT 1 FROM archive.matches_canonical LIMIT 1")
            conn.execute("RESET ROLE")

        # 2. Post-kickoff immutability trigger: only ONE settlement transition permitted; prediction cols immutable
        conn.execute("CREATE TEMP TABLE settlement_verify (LIKE public.salmo_picks_ledger INCLUDING ALL)")
        conn.execute("INSERT INTO settlement_verify SELECT * FROM public.salmo_picks_ledger WHERE pick_id=%s", (last_pid,))
        conn.execute("UPDATE settlement_verify SET sealed_at=now()-interval '4 hours', kickoff_utc=now()-interval '3 hours'")
        conn.execute("CREATE TRIGGER verify BEFORE UPDATE OR DELETE ON settlement_verify FOR EACH ROW EXECUTE FUNCTION public.salmo_guard_sealed_pick()")
        with pytest.raises(errors.RaiseException), conn.transaction():
            conn.execute("UPDATE settlement_verify SET best_odds=2.01")
        with pytest.raises(errors.RaiseException), conn.transaction():
            conn.execute("DELETE FROM settlement_verify")
        conn.execute(
            "UPDATE settlement_verify SET settlement_status='WIN', final_home_goals=2, final_away_goals=1, pnl_units=1, closing_sharp_prob=0.53, clv_pct=6.0, settled_at=clock_timestamp()"
        )
        with pytest.raises(errors.RaiseException), conn.transaction():
            conn.execute("UPDATE settlement_verify SET clv_pct=1")

        # 3. Quota Guard: 12 billable calls per-scan hard cap & 230/250 monthly hard cap
        run = uuid4()
        acct_row = reserve(conn, "oddspapi", "/account", run, 12, 0)
        conn.execute("UPDATE public.api_quota_ledger SET reported_count=55, reported_limit=250 WHERE id=%s", (acct_row,))
        conn.execute(
            """INSERT INTO public.api_quota_ledger(provider, endpoint, month_key, scan_id, cost_units)
               SELECT 'oddspapi', '/odds-by-tournaments', current_date, %s, 1 FROM generate_series(1, 12)""",
            (run,),
        )
        with pytest.raises(RuntimeError, match="Per-run"):
            reserve(conn, "oddspapi", "/odds-by-tournaments", run, 100, 1)

        run2 = uuid4()
        reserved = reserve(conn, "oddspapi", "/account", run2, 12, 0)
        conn.execute("UPDATE public.api_quota_ledger SET reported_count=230, reported_limit=250 WHERE id=%s", (reserved,))
        with pytest.raises(RuntimeError, match="monthly safety cap"):
            reserve(conn, "oddspapi", "/odds-by-tournaments", run2, 12, 1)
