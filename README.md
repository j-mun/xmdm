# XMDM

[API guides and examples](skills/xmdm/SKILL.md)

`xmdm` provides JAX-compatible optical material data, dispersion models, and a
vendor database of tabulated material properties. The HTTP and MCP interfaces
are developed separately in `xmdm-server`.
See the [tutorial](skills/xmdm/references/tutorials.md) to get started, [docs/theory](docs/theory/)
for the models and retrieval methods, and the [database guide](skills/xmdm/references/database.md).

## Installation

From the repository root:

```bash
python -m pip install .           # package and vendor material database
python -m pip install '.[dev]'    # optional: test dependencies
```

## Features

- `Material.from_db("physics/material/record")` loading with unit/kind conversion and JAX
  linear/cubic interpolation (`jit`/`grad` compatible) ([tutorial](skills/xmdm/references/tutorials.md))
- Wavelength, frequency, wavenumber and photon-energy coordinates; refractive index,
  permittivity, extinction and nonlinear `n2` data
- Drude, Lorentz, Sellmeier, Cauchy and RefractiveIndex.INFO formula models
  ([optical model guide](docs/theory/optics_models.md))
- RefractiveIndex.INFO-derived vendor database (SQLite) with custom
  JSON databases searched first ([database guide](skills/xmdm/references/database.md))
- `xmdm init`, `xmdm verify`, and `xmdm migrate` for managing JSON databases
- Retrieval helpers: ellipsometry ([guide](docs/theory/ellipsometry.md)), S-parameter
  effective index ([guide](docs/theory/effective_index.md)) and Kramers-Kronig relations
  ([guide](docs/theory/kramers_kronig.md))
