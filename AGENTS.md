# AGENTS.md

This file provides guidance to AI coding agents (Claude Code, Codex, GitHub Copilot, ...) when working with code in this repository. It is the single source of agent guidance: `CLAUDE.md` and `.github/copilot-instructions.md` only point here.

## Repository structure

- `xmdm/` is the scientific Python package: JAX-compatible optical models,
  tabulated material data, retrieval helpers, and the bundled material-first
  JSON database.
- `xmdm-server/` is a separate distribution that provides database services,
  HTTP API and browser UI, CLI, and MCP interfaces. Its transport adapters
  should use the shared service layer rather than implement database behavior
  independently.
- `old/` (git-ignored, may be absent) contains the preceding `xemm` implementation;
  the active packages are `xmdm/` and `xmdm-server/`. `proj/` is git-ignored local data.

There is no repository-root Python project. Install, test, and build each
distribution from its own directory. The package READMEs describe installation
and optional dependencies.

## Build and test

Install the `xmdm` test extra and run its tests from `xmdm/`:

```bash
python -m pip install '.[dev]'
python -m pytest
python -m pytest tests/test_models.py::test_drude_parameters_and_units
```

For server tests, install `xmdm` first as described in `xmdm-server/README.md`,
then install the server's development and interface extras and run from
`xmdm-server/`:

```bash
python -m pip install '.[dev,all]'
python -m pytest
python -m pytest tests/test_cli.py::test_verify_command_uses_custom_database
```

Installing a package with `python -m pip install .` builds and installs that
distribution.

## Architecture and data conventions

- The public `xmdm` API re-exports model classes and database/retrieval helpers.
  Model implementations live in `xmdm/src/xmdm/_src/`; database loading,
  schema checks, and model-data validation live in `xmdm/src/xmdm/db/`.
- The material database is material-first: `index.json` catalogs materials and
  references UUID-named JSON records beneath each material directory. Records
  use string `schema_version` `"1"` and identify their domain with `physics`
  (`"optics"` or `"nlo"`) and representation with `model`. Keep the index,
  record payload, and validation rules consistent when changing this format.
- Scientific calculations should remain JAX-compatible. Keep numerical model
  operations in JAX (`jax.numpy`) and preserve support for JAX transformations
  such as `jit` and `grad`.
- `xmdm-server` uses `DatabaseService` as the transport-independent interface.
  JSON directories are read-only; SQLite is the writable, revisioned backend.
  HTTP, CLI, and MCP are adapters over that service.
- The server distribution pins `xmdm==2026.1.0`; keep this dependency
  constraint aligned with the core package version when changing releases.
- SQLite schema changes belong in a new migration in
  `xmdm-server/src/xmdm_server/db/repository.py`; do not rewrite migrations
  already applied to existing database files. Preserve immutable revision and
  audit-history behavior.
- Keep server behavior aligned across backends where both are supported.
  Shared service operations and backend parity are covered by
  `xmdm-server/tests/`.

## Code conventions

- Python modules use two-space indentation and single-quoted strings.
- Use `xmdm.db.validation.validate_record_data` for record model-payload
  validation so package loading and server writes enforce the same model rules.
- Database selection is explicit: a missing configured database path is an
  error, not a signal to create a database or silently fall back to another
  backend.

## Docs

Each distribution follows the same layout:

- `README.md`: short description, installation and features only, linking into `docs/`.
- `xmdm/docs/theory/`: optical models, ellipsometry, S-parameter effective index and
  Kramers-Kronig background. `xmdm/docs/api/`: tutorial and database guide.
  `xmdm/demo/`: notebooks.
- `xmdm-server/docs/api/`: guide, HTTP API, CLI, database, MCP and security references.
- `docs/bench/` in each distribution holds benchmarks (none recorded yet).

Update the relevant docs when behavior, schemas or endpoints change.

## Code style

Python code follows [docs/STYLE.md](docs/STYLE.md).

## Untracked folders

`thirdparty/` holds third-party libraries for reference and benchmarking. `devel/` (in
each distribution) holds temporary development data: `devel/refs/` (papers and other
documents) and `devel/PLAN.md` (development plans and status). Both are git-ignored and
may be absent; do not make tracked docs or code depend on them.
