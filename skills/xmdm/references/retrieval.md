# Dispersion models, custom data and parameter retrieval

## API

| Goal | Entry points in xmdm |
|---|---|
| Analytic dispersion | `Drude`, `Lorentz`, `Sellmeier`, `Cauchy`, `RefractiveIndexFormula` |
| Inspect a record | `available_records`, `load_record` |
| Validate custom data | `validate_record_data`, `verify_database` |
| Ellipsometry | `ellipsometry_rho` (degrees by default), `ellipsometry_index` |
| Effective medium from complex scattering data | `retrieve_sparameters(s11, s21, thickness, frequency)` |

## Common Pitfalls

For S-parameter retrieval check frequency units (default Hz), branch and
phase unwrapping. Preserve complex amplitudes when exporting solver results.

Pass custom JSON database directories with `db=` in priority order. Vendor
data supplies missing records. Fix invalid custom entries before retrying.
See [database.md](database.md) for selection and [tutorials.md](tutorials.md) for
models and retrieval examples.

## Examples

- [Convert ellipsometric angles to complex ratios](../examples/ellipsometry.md)
