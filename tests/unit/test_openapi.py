from prooflayer.api.main import app


def test_openapi_contains_vertical_slice_endpoints() -> None:
    paths = app.openapi()["paths"]
    assert "/api/v1/repositories" in paths
    assert "/api/v1/repositories/{repository_id}/index" in paths
    assert "/api/v1/search" in paths
    assert "/api/v1/ask" in paths
    assert "/api/v1/context-packs" in paths
    assert "/api/v1/jobs/{job_id}" in paths
