# ProofLayer Windows launcher

`ProofLayer.exe` is a native Windows development launcher for the repository. It
provides an interactive double-click menu and command-line modes for the frontend,
backend, infrastructure, diagnostics, status, and shutdown.

## Commands

```powershell
.\dist\ProofLayer.exe all
.\dist\ProofLayer.exe backend
.\dist\ProofLayer.exe frontend
.\dist\ProofLayer.exe infra
.\dist\ProofLayer.exe doctor
.\dist\ProofLayer.exe status
.\dist\ProofLayer.exe stop
```

The backend command:

1. validates Python 3.14.6 and the user-level `uv` installation;
2. reuses healthy Compose mappings or selects free loopback PostgreSQL/Redis ports;
3. starts and health-checks PostgreSQL and Redis through Docker Compose;
4. supplies localhost URLs that override Docker-only hostnames in `.env`;
5. applies Alembic migrations;
6. starts the ARQ indexing worker; and
7. launches FastAPI with reload and waits for `/health/live`.

If the configured API is already healthy, the launcher reuses it but still starts and
supervises a worker so newly queued indexing jobs cannot remain stranded.

The frontend command validates Node.js, runs `npm ci` when the lockfile is newer than
the installed dependency tree, starts Next.js, waits for an HTTP response, and opens
the browser. `all` supervises both processes and terminates their process trees on
Ctrl+C. PostgreSQL and Redis remain running for fast restarts; use `stop` to stop them.

Logs and managed-process state are stored below `%LOCALAPPDATA%\ProofLayer`. Checkout and
user-home paths are redacted from launcher-managed log output. Review child-process logs
before sharing because application data can still be sensitive.

Port overrides are available when needed:

```powershell
.\dist\ProofLayer.exe backend --postgres-port 55433 --redis-port 56380
```

## Build

From the repository root:

```powershell
.\scripts\build-launcher.ps1
```

The release build is written to `dist\ProofLayer.exe`.

`dist` and Rust `target` directories are ignored. Publish the compiled executable as a
versioned release artifact rather than committing it to the source repository.
