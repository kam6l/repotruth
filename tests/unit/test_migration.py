import importlib.util
from pathlib import Path

from pytest import MonkeyPatch


def test_foundation_migration_forces_rls_on_every_tenant_table() -> None:
    migration = Path("migrations/versions/0001_foundation.py").read_text(encoding="utf-8")
    assert "ENABLE ROW LEVEL SECURITY" in migration
    assert "FORCE ROW LEVEL SECURITY" in migration
    assert "current_setting('app.current_organization_id'" in migration
    assert "NOBYPASSRLS" not in migration


def test_foundation_migration_executes_one_statement_at_a_time(
    monkeypatch: MonkeyPatch,
) -> None:
    migration_path = Path("migrations/versions/0001_foundation.py")
    spec = importlib.util.spec_from_file_location("foundation_migration", migration_path)
    assert spec is not None
    assert spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)

    executed: list[str] = []
    monkeypatch.setattr(module.op, "execute", executed.append)
    module.upgrade()

    assert len(executed) > len(module.TABLES) * 3
    assert all(";" not in statement for statement in executed)
