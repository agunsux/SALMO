"""Regression coverage for replaying the archive coverage view migrations."""

from pipelines.archive.config import MIGRATIONS_DIR
from pipelines.archive.db import apply_migrations


def test_expanded_coverage_view_is_preserved_on_migration_replay(tmp_path):
    old = (MIGRATIONS_DIR / "20261128000002_create_archive_views.sql").read_text(encoding="utf-8")
    new = (MIGRATIONS_DIR / "20261129000003_add_betfair_and_unified_sharp_close.sql").read_text(encoding="utf-8")
    assert "AND ordinal_position > 13" in old
    assert "sharp_close_matches" in new and "sharp_close_pct" in new
    (tmp_path / "02.sql").write_text(old, encoding="utf-8")
    (tmp_path / "03.sql").write_text(new, encoding="utf-8")

    class Connection:
        columns = 0

        def cursor(self):
            return self

        def __enter__(self):
            return self

        def __exit__(self, *args):
            pass

        def execute(self, sql):
            if sql == old:
                # Model PostgreSQL's prohibition on removing view columns.
                if self.columns > 13 and "AND ordinal_position > 13" not in sql:
                    raise ValueError("cannot drop columns from view")
                if self.columns <= 13:
                    self.columns = 13
            elif sql == new:
                self.columns = 15
            else:
                raise AssertionError("unexpected migration")

        def commit(self):
            pass

    conn = Connection()
    for _ in range(2):
        assert apply_migrations(conn, tmp_path) == ["02.sql", "03.sql"]
        assert conn.columns == 15