# PostgreSQL tenant isolation

The Compose initializer creates four roles:

- `migration_owner`: owns schema objects and runs Alembic only
- `application_user`: API reads/writes, always subject to RLS
- `worker_user`: job/index reads/writes, always subject to RLS
- `readonly_observer`: diagnostics, subject to RLS

Tenant transactions begin with:

```sql
SELECT set_config('app.current_organization_id', :organization_id, true);
```

The final `true` makes the setting transaction-local. Policies compare `organization_id`
with the setting after converting an empty setting to `NULL`. Every tenant table has
both `ENABLE ROW LEVEL SECURITY` and `FORCE ROW LEVEL SECURITY`.

Run the direct isolation test against the Compose database:

```bash
PROOFLAYER_TEST_APPLICATION_DSN=postgresql://application_user:application_password@localhost:55432/prooflayer \
  uv run pytest -m integration tests/integration/test_rls.py
```
