# XMDM Server

`xmdm-server` provides shared material catalog and optical-model services over
HTTP, MCP, a command-line interface (`xmdm-server`), and a small browser UI.
It can serve xmdm's vendor database, optionally with a custom material-first
JSON database on top, or an explicitly initialized SQLite catalog. See the [guide](docs/api/tutorials.md) to get started and the
[HTTP API](docs/api/http_api.md), [CLI](docs/api/cli.md), [database](docs/api/db.md),
[MCP](docs/api/mcp.md) and [security](docs/api/security.md) references.

## Installation

```bash
python -m pip install '.[all]'          # server with HTTP and MCP interfaces
```

From a source checkout, install `xmdm` first:

```bash
python -m pip install ../xmdm
python -m pip install '.[dev,all]'
```

## Features

- Material catalog backed by xmdm's vendor and custom JSON databases or a writable SQLite catalog with
  revisions, provenance, import/export and backups ([database](docs/api/db.md))
- REST API for search, evaluation, resampling, validation and JSON/YAML/CSV export
  ([HTTP API](docs/api/http_api.md))
- Browser UI with data plotting, uploads, review and status pages
- MCP tools and resources over stdio or Streamable HTTP ([MCP](docs/api/mcp.md))
- `xmdm` command-line interface for setup, verification and administration ([CLI](docs/api/cli.md))
- Scoped bearer tokens, staged submissions with admin review, and audit logging
  ([security](docs/api/security.md))
