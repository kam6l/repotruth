from __future__ import annotations

import os
from uuid import UUID, uuid4

import asyncpg
import pytest

pytestmark = pytest.mark.integration


@pytest.mark.asyncio
async def test_application_role_cannot_read_another_tenants_repository() -> None:
    dsn = os.getenv("PROOFLAYER_TEST_APPLICATION_DSN")
    if not dsn:
        pytest.skip("PROOFLAYER_TEST_APPLICATION_DSN is not configured")
    connection = await asyncpg.connect(dsn)
    try:
        tenant_a = UUID("00000000-0000-0000-0000-000000000001")
        tenant_b = uuid4()
        repository_id = uuid4()
        await connection.execute(
            "SELECT set_config('app.current_organization_id', $1, false)",
            str(tenant_a),
        )
        await connection.execute(
            """
            INSERT INTO repositories (id, organization_id, name, local_path)
            VALUES ($1, $2, 'rls-test', $3)
            """,
            repository_id,
            tenant_a,
            f"/rls-test/{repository_id}",
        )
        await connection.execute(
            "SELECT set_config('app.current_organization_id', $1, false)",
            str(tenant_b),
        )
        assert (
            await connection.fetchval(
                "SELECT count(*) FROM repositories WHERE id = $1", repository_id
            )
            == 0
        )
        await connection.execute(
            "SELECT set_config('app.current_organization_id', $1, false)",
            str(tenant_a),
        )
        assert (
            await connection.fetchval(
                "SELECT count(*) FROM repositories WHERE id = $1", repository_id
            )
            == 1
        )
        await connection.execute("DELETE FROM repositories WHERE id = $1", repository_id)
    finally:
        await connection.close()
