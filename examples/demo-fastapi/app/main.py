from fastapi import FastAPI, Header, HTTPException

from .auth import TokenPair, require_role, rotate_refresh_token

app = FastAPI(title="ProofLayer FastAPI demo")


@app.post("/api/v1/tokens/refresh")
async def refresh_token(x_refresh_token: str = Header()) -> TokenPair:
    """Rotate a presented refresh token after validation."""
    if not x_refresh_token.startswith("refresh:"):
        raise HTTPException(status_code=401, detail="invalid refresh token")
    return rotate_refresh_token(x_refresh_token.removeprefix("refresh:"))


@app.get("/api/v1/admin/users")
async def list_users(x_roles: str = Header(default="")) -> list[dict[str, str]]:
    """This admin-only behavior is intentionally absent from the README."""
    require_role(set(x_roles.split(",")), "admin")
    return [{"id": "local-demo-user"}]
