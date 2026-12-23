from pathlib import Path

import pytest

from pipelines.scanner import apply_phase11_migration as migration


ROOT = Path(__file__).resolve().parents[3]


class Cursor:
    def __init__(self, conn):
        self.conn = conn
        self.description = None

    def __enter__(self):
        return self

    def __exit__(self, *_):
        return False

    def execute(self, sql, params=None):
        self.conn.queries.append((sql, params))
        if "SELECT to_jsonb(p)" in sql:
            self.rows = [(row,) for row in self.conn.ledger_rows]
        elif "FROM pg_class c JOIN pg_namespace" in sql:
            return self._catalog_rows()
        elif "FROM pg_trigger t JOIN pg_class" in sql:
            return self._trigger_rows()
        else:
            raise AssertionError(f"Unexpected query: {sql}")
        return self

    def _catalog_rows(self):
        self.description = [type("Col", (), {"name": n}) for n in (
            "relname", "relrowsecurity", "anon_select", "anon_insert", "anon_update", "anon_delete",
            "auth_select", "auth_insert", "auth_update", "auth_delete", "service_select",
            "service_insert", "service_update")]
        self.rows = [tuple(table[col.name] for col in self.description)
                     for table in self.conn.catalog["tables"].values()]
        return self

    def _trigger_rows(self):
        self.description = [type("Col", (), {"name": n}) for n in (
            "relname", "tgname", "tgenabled", "is_before", "is_row", "on_update", "on_delete", "on_truncate")]
        self.rows = [tuple(trigger.get(col.name) for col in self.description)
                     for trigger in self.conn.catalog["triggers"]]
        return self

    def fetchall(self):
        return list(self.rows)

    def fetchmany(self, size):
        rows, self.rows = self.rows[:size], self.rows[size:]
        return rows


class Connection:
    def __init__(self):
        self.ledger_rows = [{"pick_id": "one", "seal_hash": "unchanged"}]
        self.queries = []
        self.committed = False
        self.rolled_back = False
        self.fail_migration = False
        self.mutates_ledger = False
        self.catalog = valid_catalog()

    def cursor(self):
        return Cursor(self)

    def execute(self, sql, prepare=None):
        self.queries.append((sql, prepare))
        if self.fail_migration and sql.startswith("-- Phase 11"):
            raise RuntimeError("ddl failure")
        if self.mutates_ledger and sql.startswith("-- Phase 11"):
            self.ledger_rows[0]["seal_hash"] = "changed"
        return self

    class Transaction:
        def __init__(self, conn):
            self.conn = conn

        def __enter__(self):
            return self

        def __exit__(self, typ, *_):
            if typ is None:
                self.conn.committed = True
            else:
                self.conn.rolled_back = True
            return False

    def transaction(self):
        return self.Transaction(self)

    def rollback(self):
        self.rolled_back = True


def valid_catalog():
    tables = {}
    for name in (migration.RADAR, *migration.SHADOW):
        public = name == migration.RADAR
        tables[name] = dict(relname=name, relrowsecurity=True,
            anon_select=public, anon_insert=False, anon_update=False, anon_delete=False,
            auth_select=public, auth_insert=False, auth_update=False, auth_delete=False,
            service_select=True, service_insert=True, service_update=public)
    triggers = [dict(relname="salmo_picks_ledger", tgname="salmo_guard_sealed_pick", tgenabled="O")]
    for table in migration.SHADOW:
        triggers.extend([
            dict(relname=table, tgname="salmo_phase11_append_only", tgenabled="O",
                 is_before=True, is_row=True, on_update=True, on_delete=True, on_truncate=False),
            dict(relname=table, tgname="salmo_phase11_no_truncate", tgenabled="O",
                 is_before=True, is_row=False, on_update=False, on_delete=False, on_truncate=True),
        ])
    return {"tables": tables, "triggers": triggers}


def test_catalog_contract_accepts_expected_rls_grants_and_enabled_o_triggers():
    conn = Connection()
    result = migration.apply_and_verify(conn, "-- fake migration")
    assert result["ledger_unchanged"] is True
    assert result["salmo_picks_ledger_before"] == result["salmo_picks_ledger_after"]
    assert conn.committed and not conn.rolled_back


@pytest.mark.parametrize("failure", ["ddl", "digest"])
def test_failed_ddl_or_changed_ledger_digest_rolls_back(failure):
    conn = Connection()
    conn.fail_migration = failure == "ddl"
    conn.mutates_ledger = failure == "digest"
    original = migration._catalog_evidence
    try:
        migration._catalog_evidence = lambda _: valid_catalog()
        with pytest.raises(RuntimeError):
            migration.apply_and_verify(conn, "-- Phase 11 fake migration")
    finally:
        migration._catalog_evidence = original
    assert conn.rolled_back and not conn.committed


@pytest.mark.parametrize("mutate", [
    lambda c: c["tables"][migration.RADAR].update(anon_select=False),
    lambda c: c["tables"][migration.SHADOW[0]].update(auth_select=True),
    lambda c: c["tables"][migration.SHADOW[1]].update(service_update=True),
    lambda c: c["tables"][migration.RADAR].update(relrowsecurity=False),
    lambda c: c["triggers"].__setitem__(0, dict(c["triggers"][0], tgenabled="D")),
    lambda c: c["triggers"].__setitem__(1, dict(c["triggers"][1], on_delete=False)),
    lambda c: c["triggers"].__setitem__(1, dict(c["triggers"][1], tgenabled="D")),
])
def test_each_catalog_regression_fails_closed(mutate):
    conn = Connection()
    mutate(conn.catalog)
    with pytest.raises(RuntimeError):
        migration.apply_and_verify(conn, "-- fake migration")
    assert conn.rolled_back and not conn.committed
    assert conn.rolled_back and not conn.committed


def test_migration_and_workflow_are_phase11_only_and_never_call_paid_providers():
    workflow = (ROOT / ".github/workflows/salmo-phase11-migration.yml").read_text(encoding="utf-8")
    script = Path(migration.__file__).read_text(encoding="utf-8")
    sql = migration.MIGRATION.read_text(encoding="utf-8")
    assert "workflow_dispatch" in workflow and "APPLY_PHASE11_ONLY" in workflow
    assert workflow.count("python -m pipelines.scanner.apply_phase11_migration") == 2
    assert "secrets.SUPABASE_DB_URL" in workflow
    assert "ODDSPAPI_API_KEY" not in workflow and "THE_ODDS_API_KEY" not in workflow
    assert "SALMO_PREVIEW" not in workflow
    assert "providers" not in script and "httpx" not in script and "requests" not in script
    assert "salmo_guard_sealed_pick" not in sql and "UPDATE public.salmo_picks_ledger" not in sql
    assert "GRANT SELECT ON public.salmo_fair_price_snapshots TO anon, authenticated" in sql


def test_snapshot_and_shadow_rls_policies_match_publication_boundary():
    sql = migration.MIGRATION.read_text(encoding="utf-8")
    assert "ENABLE ROW LEVEL SECURITY" in sql
    assert "GRANT SELECT ON public.salmo_fair_price_snapshots TO anon, authenticated" in sql
    assert "FOR SELECT TO anon, authenticated USING (true)" in sql
    assert "GRANT SELECT, INSERT ON public.salmo_shadow_ev_candidates, public.salmo_shadow_ev_settlements TO service_role" in sql
    assert "service_role" not in sql.split("CREATE POLICY salmo_radar_public_read", 1)[1]
