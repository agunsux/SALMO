"""Atomically apply and verify only the Phase 11 fair-price/shadow migration.

No provider clients or API credentials are imported. The only required secret is
SUPABASE_DB_URL. Any failed catalog check or ledger digest comparison rolls back
the complete DDL transaction. Successful stdout contains schema evidence only.
"""
from __future__ import annotations

import hashlib
import json
import os
from pathlib import Path
from typing import Any

from pipelines.archive.db import enforce_sslmode

MIGRATION = Path(__file__).resolve().parents[2] / "db/migrations/ledger/20261223000025_phase11_fair_price_and_shadow_ev.sql"
RADAR = "salmo_fair_price_snapshots"
SHADOW = ("salmo_shadow_ev_candidates", "salmo_shadow_ev_settlements")


def _ledger_digest(conn: Any) -> dict[str, Any]:
    """Hash every complete row in stable pick_id order with unambiguous framing."""
    count = 0
    digest = hashlib.sha256()
    with conn.cursor() as cursor:
        cursor.execute("SELECT to_jsonb(p) AS row_data FROM public.salmo_picks_ledger p ORDER BY p.pick_id")
        while batch := cursor.fetchmany(500):
            for record in batch:
                row = record[0]
                payload = json.dumps(row, sort_keys=True, separators=(",", ":"),
                                     ensure_ascii=False, default=str).encode("utf-8")
                digest.update(len(payload).to_bytes(8, "big"))
                digest.update(payload)
                count += 1
    return {"rows": count, "sha256": digest.hexdigest()}


def _catalog_evidence(conn: Any) -> dict[str, Any]:
    with conn.cursor() as cursor:
        cursor.execute("""
            SELECT c.relname, c.relrowsecurity,
                   has_table_privilege('anon', c.oid, 'SELECT') AS anon_select,
                   has_table_privilege('anon', c.oid, 'INSERT') AS anon_insert,
                   has_table_privilege('anon', c.oid, 'UPDATE') AS anon_update,
                   has_table_privilege('anon', c.oid, 'DELETE') AS anon_delete,
                   has_table_privilege('authenticated', c.oid, 'SELECT') AS auth_select,
                   has_table_privilege('authenticated', c.oid, 'INSERT') AS auth_insert,
                   has_table_privilege('authenticated', c.oid, 'UPDATE') AS auth_update,
                   has_table_privilege('authenticated', c.oid, 'DELETE') AS auth_delete,
                   has_table_privilege('service_role', c.oid, 'SELECT') AS service_select,
                   has_table_privilege('service_role', c.oid, 'INSERT') AS service_insert,
                   has_table_privilege('service_role', c.oid, 'UPDATE') AS service_update
            FROM pg_class c JOIN pg_namespace n ON n.oid = c.relnamespace
            WHERE n.nspname = 'public' AND c.relkind IN ('r','p')
              AND c.relname = ANY(%s)
            ORDER BY c.relname
        """, ([RADAR, *SHADOW],))
        columns = [item.name for item in cursor.description]
        tables = {row[0]: dict(zip(columns, row)) for row in cursor.fetchall()}

        cursor.execute("""
            SELECT c.relname, t.tgname, t.tgenabled,
                   (t.tgtype & 2) <> 0 AS is_before,
                   (t.tgtype & 1) <> 0 AS is_row,
                   (t.tgtype & 16) <> 0 AS on_update,
                   (t.tgtype & 8) <> 0 AS on_delete,
                   (t.tgtype & 32) <> 0 AS on_truncate
            FROM pg_trigger t JOIN pg_class c ON c.oid = t.tgrelid
            JOIN pg_namespace n ON n.oid = c.relnamespace
            WHERE n.nspname = 'public' AND NOT t.tgisinternal
              AND ((c.relname = 'salmo_picks_ledger' AND t.tgname = 'salmo_guard_sealed_pick')
                OR (c.relname = ANY(%s) AND t.tgname IN ('salmo_phase11_append_only','salmo_phase11_no_truncate')))
            ORDER BY c.relname, t.tgname
        """, (list(SHADOW),))
        trigger_columns = [item.name for item in cursor.description]
        triggers = [dict(zip(trigger_columns, row)) for row in cursor.fetchall()]

    _validate_catalog(tables, triggers)
    return {"tables": tables, "triggers": triggers}


def _validate_catalog(tables: dict[str, dict[str, Any]], triggers: list[dict[str, Any]]) -> None:
    if set(tables) != {RADAR, *SHADOW}:
        raise RuntimeError("Phase 11 table catalog verification failed")
    if any(not table["relrowsecurity"] for table in tables.values()):
        raise RuntimeError("RLS is not enabled on every Phase 11 table")
    radar = tables[RADAR]
    if not (radar["anon_select"] and radar["auth_select"] and radar["service_select"]
            and radar["service_insert"] and radar["service_update"]):
        raise RuntimeError("Radar SELECT/service_role grant contract failed")
    if any(radar[name] for name in ("anon_insert", "anon_update", "anon_delete",
                                    "auth_insert", "auth_update", "auth_delete")):
        raise RuntimeError("Unexpected public Radar write privilege")
    for name in SHADOW:
        table = tables[name]
        if any(table[f"{role}_{priv}"] for role in ("anon", "auth")
               for priv in ("select", "insert", "update", "delete")):
            raise RuntimeError("Public role can access internal shadow table")
        if not (table["service_select"] and table["service_insert"] and not table["service_update"]):
            raise RuntimeError("Unexpected service_role shadow privilege")

    legacy = [t for t in triggers if t["relname"] == "salmo_picks_ledger"
              and t["tgname"] == "salmo_guard_sealed_pick" and t["tgenabled"] == "O"]
    if len(legacy) != 1:
        raise RuntimeError("Existing salmo_guard_sealed_pick is missing or not enabled O")
    for table_name in SHADOW:
        row_guard = [t for t in triggers if t["relname"] == table_name
                     and t["tgname"] == "salmo_phase11_append_only" and t["tgenabled"] == "O"
                     and t["is_before"] and t["is_row"] and t["on_update"] and t["on_delete"]]
        truncate_guard = [t for t in triggers if t["relname"] == table_name
                          and t["tgname"] == "salmo_phase11_no_truncate" and t["tgenabled"] == "O"
                          and t["on_truncate"]]
        if len(row_guard) != 1 or len(truncate_guard) != 1:
            raise RuntimeError(f"Append-only trigger verification failed for {table_name}")


def apply_and_verify(conn: Any, migration_sql: str) -> dict[str, Any]:
    """Run DDL and all postconditions inside the one transaction owned here."""
    try:
        with conn.transaction():
            conn.execute("SET TRANSACTION ISOLATION LEVEL REPEATABLE READ")
            # Keep concurrent ledger writes out until both full-table digests match.
            conn.execute("LOCK TABLE public.salmo_picks_ledger IN SHARE MODE")
            before = _ledger_digest(conn)
            conn.execute(migration_sql, prepare=False)
            catalog = _catalog_evidence(conn)
            after = _ledger_digest(conn)
            if before != after:
                raise RuntimeError("Full salmo_picks_ledger digest changed during migration")
        return {"migration": MIGRATION.name, "catalog": catalog,
                "salmo_picks_ledger_before": before, "salmo_picks_ledger_after": after,
                "ledger_unchanged": True, "transaction": "committed"}
    except Exception:
        conn.rollback()
        raise


def main() -> int:
    database_url = os.environ.get("SUPABASE_DB_URL")
    if not database_url:
        raise SystemExit("SUPABASE_DB_URL is required")
    try:
        import psycopg
    except ImportError as exc:
        raise SystemExit("psycopg is required; install pipelines/archive/requirements.txt") from exc
    result: dict[str, Any]
    try:
        sql = MIGRATION.read_text(encoding="utf-8")
        with psycopg.connect(enforce_sslmode(database_url), autocommit=True, prepare_threshold=None) as conn:
            result = apply_and_verify(conn, sql)
    except Exception as exc:
        # Avoid printing exception detail: connection errors may embed endpoint data.
        print(json.dumps({"status": "rolled_back_or_not_applied", "error_type": type(exc).__name__}))
        return 1
    print(json.dumps(result, default=str, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
