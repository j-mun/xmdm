# XMDM Server guide

## Database setup

xmdm's vendor database is served by default. A custom JSON database directory
can be added with `--db`; it is searched first, and records it lacks come from
the vendor database:

```bash
xmdm-server verify --db /path/to/material-database --backend json
xmdm-server server --db /path/to/material-database --backend json
```

Create a SQLite catalog by importing the vendor records, or create an empty
schema and import a custom JSON catalog:

```bash
xmdm-server db init --db ./materials.sqlite
xmdm-server db init --db ./empty.sqlite --empty
xmdm-server db import --source /path/to/material-database --db ./empty.sqlite
xmdm-server verify --db ./materials.sqlite
xmdm-server db backup --db ./materials.sqlite --destination ./materials-backup.sqlite
xmdm-server db export --db ./materials.sqlite --destination ./json-export
xmdm-server server --db ./materials.sqlite --backend sqlite
```

To serve the browser UI and Streamable HTTP MCP from the same process, use
`xmdm-server server --mcp`. When binding beyond localhost, configure the MCP
host and origin allowlists described in the [CLI guide](cli.md).

Initialization refuses to overwrite an existing file. Migration, verification,
import, export, and backup are explicit CLI operations. JSON imports are
idempotent for a stable source namespace; changed imported payloads are rejected
unless `--on-change new_revision` is specified. UUID collisions are assigned
new server UUIDs and the import identity is retained.

`--backend` accepts `json` or `sqlite`; existing directories/files are also
recognized when no backend is supplied. A missing configured path is an error,
not a request to create a database or silently use another one.
`XMDM_DB`, `XMDM_DB_BACKEND`, `XMDM_HOST`, and `XMDM_PORT` provide environment
defaults; command-line options take precedence.

## HTTP API and browser UI

See the detailed [HTTP API](http_api.md), [CLI](cli.md),
[database](db.md), and [MCP](mcp.md) references for endpoint tables,
command options, schema details, and client workflows.

Run the API and web interface:

```bash
xmdm-server server --db ./materials.sqlite --backend sqlite
```

The API listens on `127.0.0.1:8000` by default. The browser has separate
`/data`, `/upload`, `/admin`, and `/status` pages; `/` redirects to `/data`.
Use Data to search records and plot complex refractive-index spectra (`n`/`k`),
permittivity (`ε`), standalone extinction coefficients, and nonlinear index
(`n²`), Upload to preview and submit records, Admin to review submissions and
archive/restore records, and Status to check API/database health.

| Method and path | Description |
| --- | --- |
| `GET /api/v1/health` | Database readiness. |
| `GET /api/v1/materials` | Search/page materials; supports `query`, `physics`, `model`, `limit`, and `offset`. |
| `GET /api/v1/materials/{material_id}` | Material aliases and current record summaries. |
| `GET /api/v1/records` | Search/page current records; supports `query`, `material_id`, `physics`, `model`, `limit`, and `offset`. |
| `GET /api/v1/records/{record_id}` | Record and revision envelope; optional `revision`. |
| `GET /api/v1/records/{record_id}/revisions` | Revision history summaries. |
| `GET /api/v1/records/{record_id}/data` | Original model data; optional `revision`. |
| `GET /api/v1/records/{record_id}/metadata` | Source metadata; optional `revision`. |
| `GET /api/v1/records/{record_id}/provenance` | Payload hash, import mapping, and derivation details. |
| `GET /api/v1/records/{record_id}/export?format=json\|yaml\|csv` | Export a record. CSV is tabulated-only. |
| `GET /api/v1/records/{material_id}/{record_name}` | Existing human-selector lookup. |
| `POST /api/v1/evaluate` | Evaluate a selected material/name or UUID/revision. |
| `POST /api/v1/records/{record_id}/resample` | Compute a transient tabulated record with provenance; no write. |
| `POST /api/v1/records/{record_id}/validate` | Validate a stored revision. |
| `POST /api/v1/submissions` | Verify and stage a new record for approval (requires `records:write`; returns 202). |
| `PUT /api/v1/records/{record_id}` | Stage a revision using `If-Match: "revision"` (requires `records:write`; returns 202). |
| `/api/v1/admin/submissions` | List, approve, or reject pending uploads (requires `tokens:admin`). |
| `GET /api/v1/admin/records` | Search published and archived records (requires `tokens:admin`). |
| `DELETE /api/v1/admin/records/{record_id}` | Archive a record without removing history. |
| `POST /api/v1/admin/records/{record_id}/restore` | Restore an archived record if its selector is available. |
| `/api/v1/admin/tokens`, `/api/v1/admin/audit` | Token administration and audit data (requires `tokens:admin`). |

Page sizes are limited to 1000 and evaluation/resampling to 10,000 finite
coordinates. Supported spectral units are `m`, `nm`, `um`, `Hz`, `GHz`, `THz`,
`cm-1`, and `eV`. Parameters are `n`, `e`, `k`, and tabulated `n2`. Tabulated
data supports linear and cubic interpolation, with `clip`, `error`, or
`extrapolate` range policies for resampling.

JSON export retains the XMDM material-first schema. YAML export is emitted as
JSON syntax, which is valid YAML 1.2. CSV export contains coordinate, real, and
imaginary columns for tabulated records. Lumerical export is not implemented
until its format and metadata fidelity are specified. The JSON interchange
format exports current records; SQLite revision history remains in SQLite.

## Bearer-token administration

Read and evaluation endpoints are public; the default bind address is loopback.
Only SQLite-backed HTTP mutation and token administration are supported, and
they require bearer tokens with the relevant scope. Tokens are generated
locally, stored only as SHA-256 digests, and displayed once:

```bash
xmdm-server admin token create --db ./materials.sqlite --name writer \
  --scope records:write --expires-in-days 30
xmdm-server admin token create --db ./materials.sqlite --name administrator \
  --scope tokens:admin --scope records:write
xmdm-server admin token list --db ./materials.sqlite
xmdm-server admin token revoke --db ./materials.sqlite TOKEN_ID
xmdm-server admin token audit --db ./materials.sqlite --limit 100
```

`records:write` permits verified submission staging. `tokens:admin` permits
submission review, record archive/restore, and token and audit API access.
Archived records are hidden from public catalog views but retained in SQLite
with their revisions and provenance. Uploads remain pending and invisible to
catalog reads until approved. Token creation/revocation,
submission, review, and publication append audit events. The CLI token
commands are local administrative operations and require filesystem access to
the database.

The browser UI supports paste or multiple CSV/TXT/JSON files, preview of each
selected spectrum, submission with a `records:write` token, and review with a
separate `tokens:admin` token; tokens are not persisted. MCP tools and
resources share the service layer for discovery,
revision access, evaluation, validation, and transient resampling. Stdio MCP
submission is opt-in with `XMDM_MCP_TOKEN`; HTTP MCP is mounted at `/mcp/` with
`xmdm-server server --mcp` and requires per-request bearer authorization for
uploads.

## Connecting MCP clients

Claude Code and GitHub Copilot CLI read project MCP servers from `.mcp.json`
at the project root, under a top-level `mcpServers` object. Other MCP clients
take the same information (a command with arguments and environment for a
local server, a URL with headers for an HTTP server) in their own file format.
The [MCP reference](mcp.md) lists the tools and resources the server provides.

### Local server (stdio)

The client starts `xmdm-server mcp` itself, so no server has to be running.
Clients do not activate conda or virtual environments: give the absolute path
of the environment's `xmdm-server` (run `which xmdm-server` with the
environment active) and an absolute `--db` path.

```json
{
  "mcpServers": {
    "xmdm": {
      "type": "stdio",
      "command": "/path/to/env/bin/xmdm-server",
      "args": ["mcp", "--db", "/path/to/materials.sqlite", "--backend", "sqlite"],
      "tools": ["*"]
    }
  }
}
```

Leave out `--db` and `--backend` to serve xmdm's vendor database. The server
is read-only unless it starts with a `records:write` token (see
[Bearer-token administration](#bearer-token-administration)), which adds the
`submit_record` tool. Reference the token from the environment instead of
writing it into the file, and set `XMDM_MCP_TOKEN` in the shell that starts the
client:

```json
      "env": { "XMDM_MCP_TOKEN": "${XMDM_MCP_TOKEN}" }
```

An invalid, expired or revoked token stops the server from starting.

### HTTP server

Start the API server with MCP enabled; it listens on `127.0.0.1:8000` by
default:

```bash
xmdm-server server --db ./materials.sqlite --backend sqlite --mcp
```

```json
{
  "mcpServers": {
    "xmdm": {
      "type": "http",
      "url": "http://127.0.0.1:8000/mcp/"
    }
  }
}
```

Keep the trailing slash: `/mcp` answers with a redirect that not every client
follows. Read tools need no token. For `submit_record`, add a bearer token with
the `records:write` scope, again taken from the environment:

```json
      "headers": { "Authorization": "Bearer ${XMDM_TOKEN}" }
```

Claude Code rejects a `tools` list on HTTP entries, so leave it out there. To
reach a server on another host, put it behind TLS and add its hostname to
`XMDM_MCP_ALLOWED_HOSTS` (see the [CLI guide](cli.md) and
[security notes](security.md)).

### Checking the connection

- **Claude Code:** `claude mcp list` shows project servers as pending until you
  start `claude` in the project and approve them. In a session, `/mcp` shows
  the connection and the server's tools.
- **GitHub Copilot CLI:** project servers load only in trusted folders.
  `copilot mcp list` lists them under "Workspace servers"; in a session, `/mcp`
  shows their status.

`.mcp.json` holds machine-specific paths, so commit it only when they are
shared, for example an HTTP URL. For a personal setup across projects, add the
server to your user configuration instead:

```bash
claude mcp add --scope user --transport stdio xmdm -- \
  /path/to/env/bin/xmdm-server mcp --db /path/to/materials.sqlite --backend sqlite
claude mcp add --scope user --transport http xmdm http://127.0.0.1:8000/mcp/
```

GitHub Copilot CLI reads the same `mcpServers` format from
`~/.copilot/mcp-config.json`.

Once connected, ask the agent something like "find ZnSe records in xmdm and
evaluate n2 at 10.6 µm". It receives the server's usage instructions on
connection and chooses the tools itself.

## Tests

```bash
python -m pip install '.[dev]'
python -m pytest
```
