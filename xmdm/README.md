# XMDM

`xmdm` provides JAX-compatible optical material data, dispersion models, and a
bundled database of tabulated material properties. The HTTP, MCP, and command
line interfaces are being developed separately in `xmdm-server`.
See the [tutorial](docs/api/tutorials.md) to get started, [docs/theory](docs/theory/)
for the models and retrieval methods, and the [database guide](docs/api/database.md).

## Installation

From the repository root:

```bash
python -m pip install .           # package and bundled material database
python -m pip install '.[dev]'    # optional: test dependencies
```

## Features

- `Material.from_db("material/record")` loading with unit/kind conversion and JAX
  linear/cubic interpolation (`jit`/`grad` compatible) ([tutorial](docs/api/tutorials.md))
- Wavelength, frequency, wavenumber and photon-energy coordinates; refractive index,
  permittivity, extinction and nonlinear `n2` data
- Drude, Lorentz, Sellmeier, Cauchy and RefractiveIndex.INFO formula models
  ([optical model guide](docs/theory/optics_models.md))
- Bundled RefractiveIndex.INFO-derived database and custom material-first JSON databases
  ([database guide](docs/api/database.md))
- Retrieval helpers: ellipsometry ([guide](docs/theory/ellipsometry.md)), S-parameter
  effective index ([guide](docs/theory/effective_index.md)) and Kramers-Kronig relations
  ([guide](docs/theory/kramers_kronig.md))
