# XMDM Database

## Layout

The vendor JSON source and new custom databases use index schema `"2"`.
Each payload lives at `<physics>/<material>/<uuid>.json`.

```text
db/
  index.json
  optics/Ag/<record-uuid>.json
  nlo/Au/<record-uuid>.json
```

`index.json` stores shared material names and aliases in `materials`, keyed
by stable material ID. The `physics` object maps a group such as `optics`,
`nlo`, `thermal`, or `mechanical` to material IDs, then to lists of record references.

```json
{
  "schema_version": "2",
  "materials": {
    "Ag": {"name": "silver", "aliases": ["Ag"]}
  },
  "physics": {
    "optics": {
      "Ag": [
        {
          "id": "00000000-0000-4000-8000-000000000001",
          "name": "Johnson",
          "model": "tabulated",
          "source": "Original publication reference",
          "path": "optics/Ag/00000000-0000-4000-8000-000000000001.json",
          "property": "refractive_index",
          "value_unit": "1"
        }
      ]
    }
  }
}
```

`property` identifies the native value before conversion, and `value_unit`
is its unit. Dimensionless values use `"1"`. Legacy nonlinear
refractive-index data with an unspecified output unit uses `null`.

Record payloads use their own schema version, `"1"`, which matches
`xmdm.__schema_version__`. Use `<physics>/<material>/<name>`, for example
`optics/Ag/Johnson`, to select a record. The optional model filter resolves
names reused across representations. Record UUIDs and legacy
`<material>/<name>` selectors also work.

```JSON
{
"schema_version": "1",
"physics": "<physics context>",
"model": "<model=tabulated/drude/lorentz/sellmeier/cauchy/rii_formula/reference_value>",
"name": "<dataset or source name>",
"id": "<uuid>",
"data": {},
"metadata": {}
}
```

The `data` and `metadata` fields depend on the model. Legacy metadata is
preserved when available; unknown authors and timestamps are omitted rather
than inferred.

`physics` identifies the record's physical domain. Linear optical
records use `"optics"`, nonlinear refractive-index, second-order, and Pockels records
use `"nlo"`, and thermal and mechanical records use their respective domains.
The payload physics agrees with its enclosing index group. A legacy
index uses schema `"1"`, with record lists under each material and files
at `<material>/<uuid>.json`. Missing physics in legacy data defaults
to `"optics"`. Use `xmdm migrate SOURCE DESTINATION` to create a v2 copy.

## Reference values

The `reference_value` model stores a reported material property at the stated
conditions. Its `data` fields are `property`, `unit`, and `value`. The
value is a number for scalar properties or an object of named tensor
components for Pockels, second-order nonlinear, and photoelastic coefficients. The index mirrors the
property and unit. Use `metadata.conditions` for sample, temperature,
orientation, and optical wavelength where the source specifies them.

| Physics | Property | Unit |
| --- | --- | --- |
| `nlo` | `pockels_coefficient` | `pm/V` |
| `nlo` | `second_order_nonlinear_coefficient` | `pm/V` |
| `nlo` | `second_order_susceptibility` | `pm/V` |
| `nlo` | `nonlinear_refractive_index` | `m^2/W` |
| `optics` | `photoelastic_coefficient` | `1` |
| `thermal` | `thermal_conductivity` | `W/(m K)` |
| `thermal` | `thermal_diffusivity` | `m^2/s` |
| `thermal` | `linear_thermal_expansion` | `1/K` |
| `thermal` | `specific_heat_capacity` | `J/(kg K)` |
| `mechanical` | `mass_density` | `kg/m^3` |
| `mechanical` | `youngs_modulus` | `GPa` |
| `mechanical` | `poisson_ratio` | `1` |

## Models

For tabulated materials:

```JSON
{
"schema_version": "1",
"physics": "optics",
"model": "tabulated",
"name": "CRC",
"id": "<uuid>",
"data": {
  "unit": "<spectral-coordinate unit>",
  "type": "<n, nk, e, eps, k, or n2>",
  "f": [f0, f1, f2],
  "re": [re0, re1, re2],
  "im": [im0, im1, im2],
  "additional_columns": {}
},
"metadata": {
  "source": "<reference>",
  "description": "<comments>"
}
}
```

`f` is the source dataset's spectral coordinate (often wavelength), not
necessarily frequency. Its original `unit` and `type` are preserved. The real
and imaginary columns are stored separately as `re` and `im`.
Datasets with more columns preserve them in `additional_columns`, keyed by
column name. A two-column `n`, `k`, or `n2` dataset has a zero imaginary component.
`k` stores the extinction coefficient in `re`; `n2` stores the real nonlinear
index coefficient in `re`. These property types are not converted into `n` or
permittivity.


For a Drude model,

```JSON
{
"schema_version": "1",
"physics": "optics",
"model": "drude",
"name": "Ordal",
"id": <uuid>,
"data": {
  "eps_inf": <epsilon infinity>,
  "omega_p": <plasma frequency>,
  "gamma": <gamma>,
},
"metadata": {
  "source": "<reference>",
  "description": "<comments>"
}
}
```

```math
  \varepsilon(\omega) = \varepsilon_\infty - \frac{\omega_p^2}{\omega^2 + i \gamma \omega}
```

where 
  $\varepsilon_\infty = \varepsilon(\omega \to \infty)$ is the high-frequency permittivity,
  $\omega_p$ is the plasma frequency,
  $\gamma$ is the Drude damping rate. The stored `omega_p` and `gamma`
  are energy equivalents in eV, and `eps_inf` is dimensionless.



For a (Drude-)Lorentz model,

```JSON
{
"schema_version": "1",
"physics": "optics",
"model": "lorentz",
"name": "Rakic",
"id": <uuid>,
"data": {
  "eps_inf": <epsilon infinity>,
  "omega_p": <plasma frequency>,
  "f": [f0, f1, f2, ...],
  "gamma": [g0, g1, g2, ...],
  "omega_0": [w0, w1, w2, ...]
},
"metadata": {
  "source": "<reference>"
}
}
```

```math
  \varepsilon(\omega) = \varepsilon_\infty + \sum_j \frac{f_j\omega_p^2}{\omega_{0,j}^2 - \omega^2 - i \gamma_j \omega}
```

  where 
    $\varepsilon_\infty$ is the high-frequency permittivity,
    $\omega_p$ is the shared plasma frequency,
    $f_j$, $\omega_{0,j}$, and $\gamma_j$ are the oscillator strength, resonance frequency, and damping rate of the j-th Lorentz oscillator. The stored `f` is dimensionless, and `omega_p`, `omega_0`, and `gamma` are energy
    equivalents in eV. The model evaluates the given oscillator sum.


For a Sellmeier model,

```JSON
{
"schema_version": "1",
"physics": "optics",
"model": "sellmeier",
"name": "<dataset or source name>",
"id": <uuid>,
"data": {
  "unit": "<wavelength unit; default um>",
  "B": [B0, B1, B2, ...],
  "C": [C0, C1, C2, ...]
},
"metadata": {
  "source": "<reference>"
}
}
```

```math
  n^2(\lambda) = 1 + \sum_i \frac{B_i \lambda^2}{\lambda^2 - C_i}
```

where 
  $B_i$ and $C_i$ are the Sellmeier coefficients,
  $\lambda$ is the wavelength.



For a Cauchy model,

```JSON
{
"schema_version": "1",
"physics": "optics",
"model": "cauchy",
"name": "<dataset or source name>",
"id": <uuid>,
"data": {
  "A": <A>,
  "B": <B>,
  "C": <C>,
  "unit": "<wavelength unit; default um>"
},
"metadata": {
  "source": "<reference>"
}
}
```

```math
  n(\lambda) = A + \frac{B}{\lambda^2} + \frac{C}{\lambda^4}
```

where 
  $A$, $B$, and $C$ are the Cauchy coefficients,
  $\lambda$ is the wavelength.

For a RefractiveIndex.INFO analytic formula,

```JSON
{
"schema_version": "1",
"physics": "optics",
"model": "rii_formula",
"name": "<dataset or source name>",
"id": "<uuid>",
"data": {
  "formula": 1,
  "coefficients": [c0, c1, c2],
  "unit": "um",
  "wavelength_range": [0.2, 2.0]
},
"metadata": {
  "source": "<original reference>; downloaded from refractiveindex.info"
}
}
```

The `formula` field selects one of RefractiveIndex.INFO's formulae 1–9;
`coefficients` retain their upstream order. Formula wavelengths and tabulated
coordinates from this source are in micrometres. Optional wavelength ranges
are kept as supplied. Incomplete upstream coefficients are preserved and
reported as evaluation errors rather than inferred.

For a Lorentz record migrated from the legacy database, the source field
`omega` is represented as `omega_0` in the JSON schema. The Lorentz-model
parameters in the existing data are expressed in eV.

`metadata` may include fabrication conditions, measurement setup,
environmental conditions, source references, descriptions, and source
warnings. All RefractiveIndex.INFO imports omit `refractiveindex_entry_type`,
`database`, `database_*`, and `source_reference`; import-only `database_*`
fields are also removed from their catalog references. Legacy records with
unmatched RII attribution instead use "downloaded from Lumerical", retaining
their publication references. Explicit local measurements preserve their
measurement citations and identify POSTECH. Fields absent from the source
are not fabricated.

## Vendor database contents

This directory is the JSON source of the vendor database. `./build.sh` packs
it into `src/xmdm/db/vendor.sqlite`, which is what xmdm reads and ships.

The vendor database contains 1,501 records across 277 materials, including
the pinned RefractiveIndex.INFO `main` dataset. Its 1,383 entries comprise 994
tabulated records (`nk`: 633, `n`: 121, `k`: 33, `n2`: 207) and 389 analytic
formula records. The catalog has 1,266 optics, 223 nonlinear optics,
8 thermal, and 4 mechanical records. The one-time main-library import excluded `glass` and
`organic` libraries and preserved original references with the attribution
"downloaded from refractiveindex.info". The previously bundled PDMS/Zhang
record was separately refreshed from the organic library as
`PDMS/Zhang-10-1`; no other organic records were added. The synthetic
`ColorFilter/Model-*` color filter models are not vendor records; they live in
the test custom database (see the database guide).

Fresh upstream entries replace equivalent legacy records, including unit
conversions, n/k-to-permittivity conversions, and sampled formula equivalents
within the legacy table's recorded numerical precision. The 13 originally
reused entries now use upstream-derived UUIDs; 28 additional legacy duplicates
were removed. Use upstream names and models, such as `CdSe/Bond-o` instead of
`CdSe/Bond_o`, `GaN/Kawashima` instead of `GaN/Adachi`, and `Si/Pierce` instead
of `a-Si/Pierce`. `Si3N4/Luke` now uses `rii_formula`, not `tabulated`.
Removed legacy UUIDs are no longer available.

This is a static snapshot, not an ongoing synchronization with upstream.
No recurring importer or automatic database refresh is provided. The upstream
database is dedicated to the public domain under CC0 1.0; cite each original
record reference and M. N. Polyanskiy, *Scientific Data* **11**, 94 (2024)
when using the imported dataset. The pinned source is commit
[`c5c2f188e848453def5970e347399d653df2ffc2`](https://github.com/polyanskiy/refractiveindex.info-database/tree/c5c2f188e848453def5970e347399d653df2ffc2/database/data/main).
For `AgGaSe2/Boyd-o`, xmdm restores the formula-2 coefficient `1600` omitted
by the upstream YAML. The ordinary-ray coefficients are reproduced from Bhar
(1976) in [US 6304583 B1, Table V](https://patents.google.com/patent/US6304583B1/en).
