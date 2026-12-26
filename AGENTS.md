# AGENTS.md

This file provides guidance to AI coding agents (Claude Code, Codex, GitHub Copilot, ...) when working with code in this repository. It is the single source of agent guidance: `CLAUDE.md` and `.github/copilot-instructions.md` only point here.

## Package usage

Before adding a helper or calling an unfamiliar API, consult the
[XMDM skill](skills/xmdm/SKILL.md) for existing features,
examples and pitfalls. The skill's `references/` directory is the canonical
public API documentation. Update the docstring and guide when an API changes.
Link new capabilities from the compact skill index. Put each runnable example
in its own file under `examples/`, follow `docs/STYLE.md` and run it before
publishing. Keep derivations in `docs/theory/` and benchmarks in `docs/bench/`.

## Repository structure

`xmdm` is a Python API: JAX-compatible optical models, tabulated material
data, retrieval helpers, and the vendor material database. It is a shared
dependency of the solvers (`xfms`, `xfts`, `xffs`, ...), so keep it free of
server, UI, and solver-specific code. Its only command line is `xmdm`
(`src/xmdm/cli.py`), a small developer tool for creating and verifying
databases.

- `src/xmdm/` is the package.
- `src/xmdm/db/_data/` is the vendor database's JSON source (committed).
  `./build.sh` (or `pip install`) packs it into `src/xmdm/db/vendor.sqlite`
  (built, git-ignored), which is what xmdm reads and wheels ship.
  `src/xmdm/db/_store.py` holds the format checks and the builder; it must use
  only the standard library and never import `xmdm`, because `setup.py` loads
  it by path in pip's isolated build environment.
- `tests/custom-db/` is a small custom database (including the synthetic
  `ColorFilter` models) used by these tests and by `xmdm-server`'s tests
  (which reach it as `../xmdm/tests/custom-db`).

Database services, the HTTP API and browser UI, CLI, and MCP interfaces live in
the separate `xmdm-server` repository (`~/code/xmdm-server`), which depends on
this package. Changes to the public API, record schema, or
`xmdm.db.validation` can break it; check its tests when changing them.

## Build and test

```bash
python -m pip install '.[dev]'
python -m pytest
python -m pytest tests/test_models.py::test_drude_parameters_and_units
./build.sh            # after editing src/xmdm/db/_data; --check reports staleness
xmdm verify           # vendor database; --db DIR for a custom database
```

The tests rebuild a stale `vendor.sqlite` automatically. Outside the tests, a
source checkout refuses to read a stale vendor database until `./build.sh` runs.

## Architecture and data conventions

- The public `xmdm` API re-exports model classes and database/retrieval helpers.
  Model implementations live in `src/xmdm/_src/`; database loading,
  schema checks, and model-data validation live in `src/xmdm/db/`.
- The material database is material-first: `index.json` catalogs materials and
  references UUID-named JSON records beneath each material directory. Records
  use string `schema_version` `"1"` and identify their domain with `physics`
  (`"optics"` or `"nlo"`) and representation with `model`. Keep the index,
  record payload, and validation rules consistent when changing this format.
- Scientific calculations should remain JAX-compatible. Keep numerical model
  operations in JAX (`jax.numpy`) and preserve support for JAX transformations
  such as `jit` and `grad`.

## Code conventions

- Python modules use two-space indentation and single-quoted strings.
- Use `xmdm.db.validation.validate_record_data` for record model-payload
  validation; `xmdm-server` uses it too, so package loading and server writes
  enforce the same model rules.
- Database selection: `db=` custom JSON databases are searched first, in the
  order given, and the vendor database is the fallback; a custom record with
  the same material, model, and name (or UUID) replaces the vendor one. Only a
  record that is not found falls back: a missing configured path, an invalid
  index, or an invalid custom record is an error, never a silent fallback.
  `vendor=False` reads custom databases alone.

## Docs

- `README.md`: short description, installation and features only, linking into `docs/`.
- `docs/theory/`: optical models, ellipsometry, S-parameter effective index and
  Kramers-Kronig background. `skills/xmdm/references/`: tutorial and database guide.
- `docs/bench/`: benchmarks (none recorded yet). `demo/`: notebooks.

Update the relevant docs when behavior or schemas change.

## Code style

Python code follows [docs/STYLE.md](docs/STYLE.md).

## Untracked folders

`thirdparty/` holds third-party libraries for reference and benchmarking. `devel/` holds
temporary development data: `devel/refs/` (papers and other documents) and
`devel/PLAN.md` (development plans and status). Both are git-ignored and
may be absent; do not make tracked docs or code depend on them.
`devel/` is also a local-only git repo with no remote; commit plans and notes there. Put
large or temporary files generated during development or tests in `devel/cache/` (create
it if missing), which that repo ignores.
