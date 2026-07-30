# Windows development

Use PowerShell 7 where possible. Docker Desktop must be running with Linux containers.

## Native launcher

Build the professional Windows launcher once:

```powershell
Set-Location C:\path\to\repotruth
.\scripts\build-launcher.ps1
```

Double-click `dist\ProofLayer.exe` for the guided menu, or select a mode directly:

```powershell
.\dist\ProofLayer.exe all
.\dist\ProofLayer.exe backend
.\dist\ProofLayer.exe frontend
.\dist\ProofLayer.exe doctor
.\dist\ProofLayer.exe status
.\dist\ProofLayer.exe stop
```

The backend mode starts PostgreSQL and Redis, waits for their health checks, runs
migrations with localhost connection URLs, then starts the worker and FastAPI. It uses
host ports 55432 and 56379 by default and selects free alternatives when they are
unavailable. This prevents both the PostgreSQL port collision and the Redis timeout
produced by launching FastAPI without its infrastructure.

The launcher redacts the checkout and user-home prefixes from its logs. Logs remain local
under `%LOCALAPPDATA%\ProofLayer`; inspect them before sharing because repository or
application output can still contain sensitive data.

## Manual development

```powershell
Copy-Item .env.example .env
docker compose up --build --wait
```

For backend-only development:

```powershell
py -3.14 -m pip install --user --upgrade "uv==0.12.0"
py -3.14 -m uv sync --all-extras --frozen
py -3.14 -m uv run fastapi dev --entrypoint prooflayer.api.main:app
py -3.14 -m uv run pytest
```

The repository pins Python 3.14.6 in `.python-version`. Run the API from either location:

```powershell
# From the repository root
py -3.14 -m uv run fastapi dev .\packages\core\main.py

# From packages\core
py -3.14 -m uv run fastapi dev .\main.py

# Explicit entrypoint; works from either directory
py -3.14 -m uv run fastapi dev --entrypoint prooflayer.api.main:app
```

To run against Python 3.14.6 without synchronizing or changing an existing `.venv`, add
uv's isolated mode:

```powershell
py -3.14 -m uv run --isolated --python 3.14.6 --frozen fastapi dev --entrypoint prooflayer.api.main:app
```

If Windows reports that `.venv\Scripts` cannot be removed, `uv` is running from the
same environment it needs to replace. Leave the active environment first, then invoke
the Python 3.14 user-level `uv` installation:

```powershell
deactivate
Set-Location C:\path\to\repotruth
py -3.14 -m uv sync --all-extras --frozen
```

Repository roots are separated with semicolons on Windows:

```powershell
$env:PROOFLAYER_ALLOWED_REPOSITORY_ROOTS = 'C:\src;D:\work'
```

The Go CLI uses `PROOFLAYER_API_URL` or `--api-url`. No shell-specific path is persisted
in repository evidence; source paths are normalized to forward-slash relative paths.
