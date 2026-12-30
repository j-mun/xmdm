# AGENTS.md

This file provides guidance to AI coding agents (Claude Code, Codex, GitHub Copilot, ...) when working with code in this repository. It is the single source of agent guidance: `CLAUDE.md` and `.github/copilot-instructions.md` only point here.

## Repository structure

`xmdm-server` provides database services, the HTTP API and browser UI, CLI, and
MCP interfaces for `xmdm` material databases. Its transport adapters use the
shared service layer rather than implement database behavior independently.

- `src/xmdm_server/`: `services/` (transport-independent `DatabaseService`),
  `db/` (JSON catalog and SQLite repository), `api/` (HTTP), `cli/`, `mcp/`,
  and `web/static/` (browser UI).
- `tests/`: service, backend, HTTP, CLI and MCP tests.
- `proj/` is git-ignored local data (e.g. a working SQLite catalog).

The core Python API (models, retrieval, record validation, the vendor
database and custom JSON database lookup) lives in the separate `xmdm`
repository, expected as a sibling checkout at
`../xmdm`. Several tests use `../xmdm/tests/custom-db` and `../xmdm/src`
directly, so keep that checkout present when running them; its
`src/xmdm/db/vendor.sqlite` is built by `../xmdm/build.sh` (or by installing
`xmdm`). The server's command is `xmdm-server`; `xmdm` belongs to the core
package.

## Build and test

Install `xmdm` first, then the server's development and interface extras:

```bash
python -m pip install ../xmdm
python -m pip install '.[dev]'
python -m pytest
python -m pytest tests/test_cli.py::test_verify_command_uses_custom_database
```

## Architecture and data conventions

- `DatabaseService` is the transport-independent interface. JSON directories
  are read-only; SQLite is the writable, revisioned backend. HTTP, CLI, and MCP
  are adapters over that service.
- The material database format (material-first `index.json`, UUID-named
  records, `schema_version` `"1"`, `physics` and `model` fields) is defined by
  `xmdm`; keep server reads and writes consistent with it.
- `pyproject.toml` pins `xmdm`; keep this dependency constraint aligned with
  the core package version when changing releases.
- SQLite schema changes belong in a new migration in
  `src/xmdm_server/db/repository.py`; do not rewrite migrations already
  applied to existing database files. Preserve immutable revision and
  audit-history behavior.
- Keep server behavior aligned across backends where both are supported.
  Shared service operations and backend parity are covered by `tests/`.

## Code conventions

- Python modules use two-space indentation and single-quoted strings.
- Use `xmdm.db.validation.validate_record_data` for record model-payload
  validation so package loading and server writes enforce the same model rules.
- Database selection is explicit: a missing configured database path is an
  error, not a signal to create a database or silently fall back to another
  backend. The JSON backend follows xmdm's lookup: xmdm's vendor database,
  with an optional `--db` custom JSON database searched first. Use xmdm's
  `load_catalog`, `load_record`, and `resolve_material` rather than reading
  JSON files directly, so both packages resolve records the same way.

## Docs

- `README.md`: short description, installation and features only, linking into `docs/`.
- `docs/api/`: guide, HTTP API, CLI, database, MCP and security references.
- `docs/bench/`: benchmarks (none recorded yet).

Update the relevant docs when behavior, schemas or endpoints change.

## Code style

Python code follows [docs/STYLE.md](docs/STYLE.md).

## Untracked folders

`devel/` holds temporary development data: `devel/refs/` (papers and other
documents) and `devel/PLAN.md` (development plans and status). It is
git-ignored and may be absent; do not make tracked docs or code depend on it.
`devel/` is also a local-only git repo with no remote; commit plans and notes
there. Put large or temporary files generated during development or tests in
`devel/cache/` (create it if missing), which that repo ignores.
