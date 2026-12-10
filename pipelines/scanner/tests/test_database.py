import os
from datetime import datetime, timedelta, timezone
from uuid import uuid4

import pytest

from pipelines.archive.db import get_connection
from pipelines.scanner.providers import quota_available, reserve
from pipelines.scanner.seal import digest, insert_pick
from pipelines.scanner.admin_alert import record_run


def test_quota_cap():
    assert quota_available(199, 0, 0, 0, 0, 250, 250, 1)
    assert not quota_available(200, 0, 0, 0, 0, 250, 250, 1)
    assert quota_available(211, 0, 0, 0, 0, 250, 250, 1, is_settlement=True)
    assert not quota_available(212, 0, 0, 0, 0, 250, 250, 1, is_settlement=True)
    assert not quota_available(195, 2, 100, 3, 0, 250, 200, 1)
    assert not quota_available(0, 0, 0, 0, 200, 250, 250, 1)


@pytest.mark.skipif(not os.getenv("SALMO_LEDGER_TEST_DB_URL"), reason="requires migrated test database")
def test_live_rls_seal_immutability_and_quota():
    from psycopg import errors

    with get_connection(os.environ["SALMO_LEDGER_TEST_DB_URL"]) as conn, conn.transaction(force_rollback=True):
        assert conn.execute("""SELECT count(*) FROM pg_constraint WHERE conrelid = 'public.pick_bookmaker_offers'::regclass
            AND contype = 'u' AND pg_get_constraintdef(oid) = 'UNIQUE (pick_id, bookmaker_key)'""").fetchone()[0] == 1
        # Verify published HIGH_CONFIDENCE, Popular STANDARD_VALUE (3.2% EV!), and SHADOW picks
        test_cases = [
            ("I1", "HIGH_DISPARITY", "HIGH_CONFIDENCE", 4.0, True),
            ("E0", "POPULAR", "STANDARD_VALUE", 3.2, True),
            ("I1", "HIGH_DISPARITY", "SHADOW", 4.0, False),
        ]
        last_pid = None
        for code, grp, tier, ev_v, pub in test_cases:
            key = "verify:" + str(uuid4())
            row = dict(
                fixture_key=key,
                provider_id=key,
                result_id=None,
                league_code=code,
                league_name="Verification",
                group=grp,
                home="Synthetic home",
                away="Synthetic away",
                kickoff=datetime.now(timezone.utc) + timedelta(hours=2),
                market="ML",
                line=None,
                side="HOME",
                book="synthetic",
                odds=2.0,
                prob=0.52,
                ev=ev_v,
                model=None,
                regime="MID_SEASON",
                tier=tier,
                strategy="M4_TOPDOWN_SHARP",
                sharp="pinnacle",
                published=pub,
                status="ACTIVE" if pub else "SHADOW",
                risk_tier="CORE",
                ref_stake_u=1.0,
                model_metadata={"mu": 2.5, "home_elo": 1500, "away_elo": 1500, "rho": -0.05, "lam_3": 0.02},
                model_version="model-v1",
                policy_version="policy-v1",
                git_sha="a" * 40,
                snapshot_hash="b" * 64,
            )
            if code == "I1":
                from pipelines.scanner.bookmaker_offers import rank_offers
                best, shopping = rank_offers({"synthetic": [2.0], "betfair": [1.95], "outlier": [2.30]},
                                             0, 0.52, 2.5, lambda _: datetime.now(timezone.utc).isoformat())
                row.update(shopping, ev=best["ev_pct"])
            pid, seal = insert_pick(conn, row)
            last_pid = pid
            payload, stake, metadata = conn.execute(
                "SELECT seal_payload, ref_stake_u, model_metadata FROM public.salmo_picks_ledger WHERE pick_id=%s", (pid,)
            ).fetchone()
            assert digest(payload) == seal
            assert payload.split("|")[11:17] == ["model-v1", "policy-v1", "a" * 40, "b" * 64, "CORE", row["status"]]
            assert payload.split("|")[17] == "1.00"
            assert stake == 1 and metadata == row["model_metadata"]
            assert insert_pick(conn, row) is None  # unique (fixture_key, market) idempotency
            if code == "I1":
                stored = conn.execute("SELECT bookmaker_key, execution_band, is_best_price FROM public.pick_bookmaker_offers WHERE pick_id=%s ORDER BY net_odds DESC", (pid,)).fetchall()
                assert stored == [("outlier", "OUTLIER_REJECTED", False), ("synthetic", "PLAYABLE", True), ("betfair", "MARGINAL", False)]
                assert payload.endswith("|1.923|1.971|1|3")
                with pytest.raises(errors.RaiseException), conn.transaction():
                    conn.execute("UPDATE public.pick_bookmaker_offers SET bookmaker_label='changed' WHERE pick_id=%s", (pid,))

            with pytest.raises(errors.RaiseException), conn.transaction():
                conn.execute("UPDATE public.salmo_picks_ledger SET best_odds=2.01 WHERE pick_id=%s", (pid,))
            with pytest.raises(errors.RaiseException), conn.transaction():
                conn.execute("DELETE FROM public.salmo_picks_ledger WHERE pick_id=%s", (pid,))
            with pytest.raises(errors.RaiseException), conn.transaction():
                conn.execute(
                    "UPDATE public.salmo_picks_ledger SET settled_at=clock_timestamp(), settlement_status='VOID', pnl_units=0 WHERE pick_id=%s",
                    (pid,),
                )

            conn.execute("SET LOCAL ROLE anon")
            visible = bool(
                conn.execute("SELECT 1 FROM public.salmo_picks_ledger WHERE pick_id=%s", (pid,)).fetchone()
            )
            # Migration 20261202000017 leaves pending execution to the server-side soft gate.
            assert visible is False
            assert conn.execute("SELECT count(*) FROM public.pick_bookmaker_offers WHERE pick_id=%s", (pid,)).fetchone()[0] == 0
            with pytest.raises(errors.InsufficientPrivilege), conn.transaction():
                conn.execute("UPDATE public.salmo_picks_ledger SET best_odds=2 WHERE pick_id=%s", (pid,))
            with pytest.raises(errors.InsufficientPrivilege), conn.transaction():
                conn.execute("INSERT INTO public.salmo_picks_ledger DEFAULT VALUES")
            with pytest.raises(errors.InsufficientPrivilege), conn.transaction():
                conn.execute("SELECT 1 FROM archive.matches_canonical LIMIT 1")
            with pytest.raises(errors.InsufficientPrivilege), conn.transaction():
                conn.execute("SELECT * FROM public.v_salmo_admin_ops")
            conn.execute("RESET ROLE")

        record_run(conn, "scanner", 3, versions=row)
        record_run(conn, "settlement", 0)
        conn.execute("SET LOCAL ROLE service_role")
        assert conn.execute(
            "SELECT scanner_rows, settlement_rows, model_version, active_count, shadow_count FROM public.v_salmo_admin_ops"
        ).fetchone() == (3, 0, "model-v1", 2, 1)
        assert conn.execute("SELECT league_counts FROM public.v_salmo_admin_ops").fetchone()[0] == {
            "I1": {"active": 1, "shadow": 1}, "E0": {"active": 1, "shadow": 0},
        }
        conn.execute("RESET ROLE")

        # Post-kickoff immutability + single-settlement transition test on temp clone using real production trigger
        conn.execute("CREATE TEMP TABLE settlement_verify (LIKE public.salmo_picks_ledger INCLUDING ALL)")
        conn.execute("INSERT INTO settlement_verify SELECT * FROM public.salmo_picks_ledger WHERE pick_id=%s", (last_pid,))
        conn.execute("UPDATE settlement_verify SET sealed_at=NOW()-INTERVAL '4 hours', kickoff_utc=NOW()-INTERVAL '3 hours'")
        conn.execute(
            "CREATE TRIGGER verify BEFORE UPDATE OR DELETE ON settlement_verify FOR EACH ROW EXECUTE FUNCTION public.salmo_guard_sealed_pick()"
        )
        with pytest.raises(errors.RaiseException), conn.transaction():
            conn.execute("UPDATE settlement_verify SET best_odds=2.01")
        with pytest.raises(errors.RaiseException), conn.transaction():
            conn.execute("DELETE FROM settlement_verify")
        conn.execute(
            "UPDATE settlement_verify SET settlement_status='WIN', final_home_goals=1, final_away_goals=0, pnl_units=1, closing_sharp_prob=0.53, clv_pct=6.0, settled_at=clock_timestamp()"
        )
        with pytest.raises(errors.RaiseException), conn.transaction():
            conn.execute("UPDATE settlement_verify SET clv_pct=1")

        # Quota guard tests: per-run 12 billable cap + monthly 230/250 hard cap
        run = uuid4()
        reserved = reserve(conn, "oddspapi", "/account", run, 12, 0)
        conn.execute(
            "UPDATE public.api_quota_ledger SET reported_count=55, reported_limit=250 WHERE id=%s", (reserved,)
        )
        conn.execute(
            """
            INSERT INTO public.api_quota_ledger(provider, endpoint, month_key, scan_id, cost_units)
            SELECT 'oddspapi', '/odds-by-tournaments', date_trunc('month', now())::date, %s, 1
            FROM generate_series(1, 12)
            """,
            (run,),
        )
        with pytest.raises(RuntimeError, match="Per-run"):
            reserve(conn, "oddspapi", "/odds-by-tournaments", run, 12, 1)

        run2 = uuid4()
        reserved2 = reserve(conn, "oddspapi", "/account", run2, 12, 0)
        conn.execute(
            "UPDATE public.api_quota_ledger SET reported_count=230, reported_limit=250 WHERE id=%s", (reserved2,)
        )
        with pytest.raises(RuntimeError, match="monthly safety cap"):
            reserve(conn, "oddspapi", "/odds-by-tournaments", run2, 12, 1)
