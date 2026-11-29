"""Idempotent SQL migration runner for `db/migrations/ledger/*.sql`."""
from __future__ import annotations

import sys
from pathlib import Path

if __package__ in (None, ""):
    sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from pipelines.archive.config import REPO_ROOT
from pipelines.scanner.providers import configure, connect


def apply_ledger_migrations() -> list[str]:
    mig_dir = REPO_ROOT / "db" / "migrations" / "ledger"
    files = sorted(mig_dir.glob("*.sql"))
    applied: list[str] = []
    with connect() as conn:
        with conn.transaction():
            has_base = conn.execute(
                "SELECT to_regclass('public.salmo_picks_ledger') IS NOT NULL"
            ).fetchone()[0]
        for path in files:
            if has_base and path.name.startswith("20261129000010_"):
                applied.append(f"SKIP_EXISTING:{path.name}")
                continue
            sql = path.read_text(encoding="utf-8")
            with conn.transaction():
                conn.execute(sql)
            applied.append(f"APPLIED:{path.name}")
    return applied


if __name__ == "__main__":
    configure()
    for line in apply_ledger_migrations():
        print(line)
