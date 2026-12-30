# XMDM tutorial

## Quick start

Load Johnson and Christy silver data and interpolate its refractive index:

```python
import jax.numpy as jp

from xmdm import Material

silver = Material.from_db('Ag/Johnson', unit='nm', kind='n', verbose=False)
wavelength_nm = jp.array([450.0, 550.0, 650.0])
index = silver.interp(
  wavelength_nm,
  unit='nm',
  kind='n',
  interp='cubic',
)
```

`Material.from_db()` accepts a `material/record` selector. Its `unit` and
`kind` arguments optionally convert the source data while loading.

## Coordinates and parameters

Supported spectral coordinates are wavelength (`m`, `nm`, `um`), frequency
(`Hz`, `GHz`, `THz`), wavenumber (`cm-1`), and photon energy (`eV`). Unit names
are case-sensitive. `kind="n"` (also `"nk"`) selects complex refractive index;
`kind="e"` (also `"eps"`) selects complex relative permittivity. For tabulated
records, `kind="k"` selects the extinction coefficient and `kind="n2"` selects
the nonlinear refractive-index coefficient; these properties are not
interconverted with `n` or `e`.

Interpolation supports `interp="linear"` and `interp="cubic"`. Out-of-range
coordinates are clipped to the data endpoints by default; pass `extrap=True`
to extrapolate. The interpolation operations use JAX and support
transformations such as `jax.jit` and `jax.grad`.

## Dispersion models

The package exports `Drude`, `Lorentz`, `Sellmeier`, `Cauchy`, and
`RefractiveIndexFormula` models.
Each model can be built from parameters or loaded from the vendor database:

```python
from xmdm import Drude

silver_model = Drude.from_db('Ag/Ordal')
epsilon = silver_model.eps(2.0, unit='eV')
```

`RefractiveIndexFormula` evaluates analytic formulae 1–9 used by
RefractiveIndex.INFO, preserving the original coefficient order and optional
wavelength range. Its wavelength units default to micrometres.

See the [optical model guide](../../../docs/theory/optics_models.md) for equations and
parameter conventions.

## Custom databases

Pass `db` to search a custom JSON database before the vendor
database. Records missing from it come from the vendor database, and a custom
record with the same material, model, and name replaces the vendor one:

```python
silicon = Material.from_db(
  'Si/custom-record',
  db='/path/to/material-database',
  unit='um',
)
```

Create an empty custom database with `xmdm init DIR` and check it with
`xmdm verify --db DIR`. A small synthetic database with tabulated, Cauchy, and
color filter model records is available in
[tests/custom-db](../../../tests/custom-db). It is exercised by
[test_custom_db.py](../../../tests/test_custom_db.py), including material/source
availability, alias lookup, interpolation, unit conversion, vendor fallback and
overrides, and missing-record errors.

Record files and catalog record references use `"physics": "optics"` for
linear optical data and `"physics": "nlo"` for tabulated nonlinear `n2`
coefficients. The catalog also includes thermal and mechanical reference
values. The vendor RefractiveIndex.INFO data comes from a static snapshot.
See the [database schema](../../../src/xmdm/db/_data/README.md) for the JSON
layout. The [database guide](database.md) explains the vendor and custom
databases, lookup, and provenance.

## Retrieval helpers

`ellipsometry_rho()`, `ellipsometry_index()`, and
`retrieve_sparameters()` provide JAX-compatible conversions and pointwise
retrieval of optical properties from measured data. See the guides for
[ellipsometry](../../../docs/theory/ellipsometry.md),
[S-parameter effective index](../../../docs/theory/effective_index.md), and the
[Kramers-Kronig relations](../../../docs/theory/kramers_kronig.md).

An executed notebook version is in [demo/tutorials.ipynb](../../../demo/tutorials.ipynb).
The [nonlinear optics and thermal notebook](../../../demo/nonlinear_optics_and_thermal.ipynb)
shows Kerr and SHG record lookup and a thermal diffusivity calculation.

## Tests

```bash
python -m pip install '.[dev]'
python -m pytest
```
