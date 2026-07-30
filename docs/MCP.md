# MCP integration

ProofLayer exposes read-only repository intelligence to MCP-compatible coding agents. The
server calls the local ProofLayer API and never executes indexed repository code.

## Available tools

| Tool | Purpose |
| --- | --- |
| `search_code` | Hybrid code search with commit/path/line/hash provenance |
| `ask_repository` | Deterministic evidence-backed answer or explicit abstention |
| `build_evidence_capsule` | Verified, token-budgeted context for a bounded task |

## Start the server

Start the ProofLayer backend first, then run:

```powershell
$env:PROOFLAYER_API_URL = "http://127.0.0.1:8000"
py -3.14 -m uv run --frozen python .\apps\mcp-server\server.py
```

Example client configuration from a checkout:

```json
{
  "mcpServers": {
    "prooflayer": {
      "command": "py",
      "args": [
        "-3.14",
        "-m",
        "uv",
        "run",
        "--frozen",
        "python",
        "apps/mcp-server/server.py"
      ],
      "env": {
        "PROOFLAYER_API_URL": "http://127.0.0.1:8000"
      }
    }
  }
}
```

Configure the MCP client's working directory to the repository checkout. Some clients
require an absolute working directory; use your own local path and never commit it.

## Recommended agent workflow

1. Use `search_code` to discover likely symbols and files.
2. Use `build_evidence_capsule` with the task objective and the smallest useful budget.
3. Cite labels such as `[E1]` in reasoning or proposed changes.
4. Rebuild the capsule after the repository is re-indexed at a new commit.
5. Abstain or ask for more scope when no verified evidence is returned.

The MCP transport itself is not authenticated in the current local-only milestone. Keep
the API and MCP process on the local machine and do not expose them to an untrusted
network.
