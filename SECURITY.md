# Security policy

## Supported versions

Until the first public release, only the latest commit on `main` receives security fixes.

## Reporting a vulnerability

Use the repository's private security-advisory feature. Do not open a public issue for a
suspected secret leak, cross-tenant exposure, remote-code execution, SSRF, authentication
bypass, or supply-chain vulnerability.

Include affected commit(s), deployment mode, reproduction steps, impact, and any proposed
mitigation. Maintainers should acknowledge a report within three business days and keep
the reporter informed during triage. Timelines depend on severity and coordinated
disclosure needs.

If a credential may have leaked, revoke and rotate it immediately, then report the
incident privately. Removing the current file or rewriting Git history does not make an
already exposed credential safe.

Sanitize reproductions, screenshots, and logs. Remove tokens, connection strings, user
names, home directories, absolute checkout paths, and confidential repository content.

## Deployment guidance

- Replace all example database passwords before any non-local deployment.
- Keep PostgreSQL and Redis off public networks.
- Run migrations only as `migration_owner`; run API and worker processes as their
  restricted roles.
- Set `PROOFLAYER_ALLOWED_REPOSITORY_ROOTS` to the smallest required paths.
- Treat local-workspace mode as single-user. Do not expose it to an untrusted network.
- Back up PostgreSQL before upgrades and preserve source evidence history.
- Keep host bindings on `127.0.0.1` unless a reviewed deployment architecture provides
  authentication, TLS, and network controls.
