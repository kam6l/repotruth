# Demo Go API

The `/admin/health` endpoint is public so infrastructure probes do not need credentials.

This statement is intentionally stale: middleware in the current implementation requires
the `X-API-Key` header.
