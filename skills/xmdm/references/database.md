# XMDM material database

xmdm reads two kinds of material databases:

- The **vendor database** ships with xmdm as read-only SQLite. The
  physics-first JSON source in `src/xmdm/db/_data/` is packed by
  `./build.sh` and `pip install`.
- **Custom databases** are JSON directories selected with `db=`. XMDM
  reads physics-first v2 indexes and material-first v1 indexes.

A v2 database stores each record under its physics group and material ID.

```text
my-database/
  index.json
  optics/Ag/<record-uuid>.json
  nlo/Au/<record-uuid>.json
```

See the [database schema reference](../../../src/xmdm/db/_data/README.md)
for model payloads and provenance.

## Select and load records

Pass a physics/material/record selector to the relevant model loader. Without `db`,
records come from the vendor database.

```python
from xmdm import Material, RefractiveIndexFormula, load_physics_catalog, load_record

silver = Material.from_db('optics/Ag/Johnson', unit='nm', kind='n', verbose=False)
formula = RefractiveIndexFormula.from_db('optics/SiO2/Malitson')

print(Material.avail('Ag'))  # available tabulated records for silver
print(RefractiveIndexFormula.avail())
record, material_name = load_record('optics/Ag/Rakic', model='lorentz')
nonlinear_materials = load_physics_catalog()['nlo']
```

The last component is the record name, such as `Johnson`. The model
identifies its representation, such as `tabulated` or `lorentz`. When a
name matches multiple representations, pass `model=` or use the record UUID.
Model classes supply their own representation filter. Both `material/name`
and UUID selectors are supported by `load_record()` and model loaders.

`load_catalog(physics='nlo')` returns a material-keyed catalog for one
domain. `load_physics_catalog()` groups the merged catalog by physics,
then material ID. `available_materials()`, `available_model_materials()`,
and `available_records()` also accept `physics=`.

## Custom databases and the vendor fallback

`db=` names a custom JSON database directory, or a list of them in priority
order. Custom databases are searched first and the vendor database is the
fallback, so a custom database only needs the records it adds or replaces:

```python
from xmdm import Material, available_materials, load_catalog

custom = '/path/to/my-database'
mine = Material.from_db('ColorFilter/Model-Red', db=custom)  # custom record
silver = Material.from_db('Ag/Johnson', db=custom)  # not in custom: vendor
both = Material.from_db('Si/Mine', db=[custom, '/path/to/lab-database'])

print(available_materials(db=custom))  # vendor and custom materials
print(load_catalog(db=custom)['Ag']['records'][0]['database'])  # "vendor"
```

- A custom record replaces a vendor record with the same physics, material,
  model, and name, or with the same UUID. The replacement is silent; `xmdm verify --db`
  and `xmdm.db.overridden_records()` list the vendor records it hides.
- Materials with the same ID are merged: a custom database can add records to
  a vendor material. A name or alias that matches materials in several
  databases selects the highest-priority one.
- Only a record that is not found falls back. A missing directory, an invalid
  index, or a custom record that fails its checks is an error.
- `available_*`, `load_record`, and `load_catalog` accept `vendor=False` to
  read the custom databases alone. `load_index(path)` reads a single custom
  database's `index.json` as a material catalog, with `records` on each
  material entry. Pass `raw=True` for the on-disk structure.

## Catalog and record layout

The v2 `index.json` has shared `materials` metadata and a `physics` object
that maps each domain to its per-material record lists. Index and payload
versions are independent. Record payloads continue to use schema version
`"1"` and carry `physics`, `model`, `name`, `id`, `data`, and `metadata`.
Legacy indexes and payloads that omit physics default to `optics`.

V2 references identify the native `property` and its `value_unit`. For
example, Drude fits have property `relative_permittivity` and unit `"1"`.
An `n2` reference has property `nonlinear_refractive_index` and a JSON
`null` unit when the original source unit is unavailable. XMDM returns
the stored values without converting them.

For tabulated records, `data` contains a coordinate `unit`, property `type`,
and equal-length arrays `f`, `re`, and `im`. Despite the conventional field
name `f`, the coordinates can be wavelengths, frequencies, wavenumbers, or
photon energies. Units are case-sensitive: `m`, `nm`, `um`, `Hz`, `GHz`,
`THz`, `cm-1`, and `eV`. `cm-1` is reciprocal vacuum wavelength in
centimeters, so `1000 cm-1` corresponds to `10 um`.

Tabulated property types are:

| `type` | Meaning | Stored values |
| --- | --- | --- |
| `n` | Complex refractive index | `re` is n; `im` is k (or zero for n-only input). |
| `nk` | Complex refractive index with n and k columns | `re` is n; `im` is k. |
| `e` / `eps` | Complex relative permittivity | `re` is \(\varepsilon_1\); `im` is \(\varepsilon_2\). |
| `k` | Extinction coefficient only | `re` is k; `im` is zero. |
| `n2` | Nonlinear refractive-index coefficient | `re` is \(n_2\); `im` is zero. |

`k` and `n2` remain their own properties; the library does not convert them
to refractive index or permittivity. For a table containing only one sample,
the value is defined at that coordinate only; querying another coordinate
returns a non-finite result rather than treating the lone sample as a constant
or an extrapolatable segment.

## Reference property records

Use `load_catalog(physics='thermal')` to discover thermal properties, or
`load_record('thermal/Si/Ioffe-Thermal-conductivity')` to retrieve one.
For a `reference_value` record, read the number or named tensor components
from `record['data']['value']`, the units from `record['data']['unit']`, and
the measurement conditions and provenance from `record['metadata']`.
These records represent reported conditions and have no spectral evaluator.

The starter set includes silicon and gallium arsenide thermal data and
densities, directional silicon elastic properties, and lithium niobate
clamped Pockels and strain-optic coefficients. The source tables and
physical conventions are recorded in the individual payloads.

## Nonlinear PIC materials

Pass a selector from the following table to `load_record()`. Kerr values
are material nonlinear indices in m²/W. The other entries use pm/V.
The payload describes the source, method, optical process and sample,
including the tensor basis or mode polarization where available.

| Platform | SHG reference | Kerr or electro-optic reference |
| --- | --- | --- |
| LiNbO₃ / TFLN | `nlo/LiNbO3/Shoji-congruent-SHG-1064` (bulk, $d_{31},d_{33}$ magnitudes) | `nlo/LiNbO3/Shams-Ansari-TFLN-1550-TE` and `nlo/LiNbO3/Shams-Ansari-TFLN-1550-TM` (z-cut film, ordinary and extraordinary) |
| LiTaO₃ / TFLT | `nlo/LiTaO3/Shoji-SHG-1064` (bulk, $d_{31},d_{33}$ magnitudes) | `nlo/LiTaO3/Wang-LTOI-Pockels-1550` (material reference quoted for LTOI, $r_{33},r_{51}$) |
| AlGaAs | `nlo/AlGaAs/Carletti-Al018-SHG-1550` (18% Al, quoted $d_{14}$) | `nlo/AlGaAs/Chang-Al020-Kerr-C-band` (20% Al, representative Kerr index) |
| GaP | `nlo/GaP/Shoji-SHG-1313` (bulk, $d_{36}$ magnitude) | `nlo/GaP/Kuznetsov-GaPOI-Kerr-1550` (GaP-on-oxide reference) |
| AlN | `nlo/AlN/Pernice-SHG-1550` (sputtered film, scalar $\chi^{(2)}$) | `nlo/AlN/Jung-Kerr-1550-TE` (extracted film Kerr index) |
| BaTiO₃ / BTO | `nlo/BaTiO3/Lu-corona-poled-film-SHG-1064` (macroscopic film $d_{33}$) | `nlo/BaTiO3/Abel-BTO-on-Si-Pockels-1550` (film $r_{42}$) |
| GaN | `nlo/GaN/Irmer-Raman-SHG` (Raman-derived $d_{24},d_{31},d_{33}$ magnitudes) | `nlo/GaN/Zheng-GaNOI-Kerr-telecom` (extracted film Kerr index) |

The component labels are in their stated crystal or film basis. For
zinc-blende AlGaAs and GaP, `d14`, `d25`, and `d36` describe equivalent
cross-axis terms in the cubic principal basis. In trigonal LN and LT,
`d33` couples fields along the polar axis. Use the wafer cut and waveguide
direction to map the tensor into device coordinates. For example, an
in-plane optical mode can access `d33` in an x-cut film when its field
projects onto the in-plane crystal z axis. A z-cut film places that axis
normal to the wafer.

For photon-pair generation, use three-wave mixing tensor data for SPDC and
third-order or Kerr data for spontaneous four-wave mixing. A reference
coefficient is one input to the calculation of a device coupling rate.
The calculation also depends on the mode fields, interaction frequencies,
and phase matching. Apply any quasi-phase-matching factor separately from
the source's quoted material tensor.
[Tensor and susceptibility conventions](../../../docs/theory/nonlinear_optics.md)

## Vendor database contents and provenance

The vendor database contains 1,501 records across 277 materials. It includes
1,383 entries from the RefractiveIndex.INFO `main` library: 633 `nk` tables,
121 `n` tables, 33 `k` tables, 207 `n2` tables, and 389 formula records.
The main-library import excludes `glass` and `organic`. The previously bundled
PDMS/Zhang dataset was separately refreshed from the upstream organic library
as `PDMS/Zhang-10-1`; no other organic datasets were added.

Fresh upstream records take priority over equivalent legacy records, including
equivalents stored as permittivity rather than n/k, in different coordinate
units, or as sampled analytic formulas. Comparisons account for the numerical
precision of the legacy tables. The 13 initially reused entries now have their
upstream-derived UUIDs, and 28 additional legacy duplicates were removed.
The catalog has 1,266 optics, 223 nonlinear optics, 8 thermal, and 4 mechanical records.

RII records retain their original reference with the attribution
"downloaded from refractiveindex.info", plus available source notes,
conditions, and warnings. All imported records omit
`refractiveindex_entry_type`, `database`, `database_*`, and `source_reference`;
their catalog references also omit the import-only `database_*` fields.
Material `about.yml` information is kept in the material catalog where supplied.
Legacy RII claims without a matching upstream dataset are corrected to
"downloaded from Lumerical", preserving original publication references.
Explicit local measurements retain their measurement citations and identify
POSTECH instead; they are not attributed to Lumerical.

Use the upstream selector names and models after deduplication. For example,
`CdSe/Bond_o` becomes `CdSe/Bond-o`, `GaN/Adachi` becomes `GaN/Kawashima`,
and `a-Si/Pierce` becomes `Si/Pierce`. `Si3N4/Luke` is now an `rii_formula`
record rather than a sampled `tabulated` record. Removed legacy UUIDs are no
longer catalog entries. Do not infer missing authors, conditions, or output units.

Amorphous silicon measurements are cataloged under `Si` alongside crystalline
silicon. Load the POSTECH measurement with `Si/a-Si-H`; `a-Si` remains an alias
for the silicon material, not a separate material ID.

The imported upstream snapshot is
[`c5c2f188e848453def5970e347399d653df2ffc2`](https://github.com/polyanskiy/refractiveindex.info-database/tree/c5c2f188e848453def5970e347399d653df2ffc2/database/data/main).
The upstream database is dedicated to the public domain under CC0 1.0.
When using the data, cite the particular record's original reference and
M. N. Polyanskiy, "Refractiveindex.info database of optical constants,"
*Scientific Data* **11**, 94 (2024), alongside the download attribution.

For `AgGaSe2/Boyd-o`, xmdm restores the formula-2 coefficient `1600` omitted
by the upstream YAML. The ordinary-ray coefficients are reproduced from Bhar
(1976) in [US 6304583 B1, Table V](https://patents.google.com/patent/US6304583B1/en).

## Example custom database: color filter models

The test custom database, [`tests/custom-db`](../../../tests/custom-db), is not
part of the vendor database. Besides a synthetic `Example` material, its
`ColorFilter` material (alias `CF`) holds three synthetic records,
`ColorFilter/Model-Red`, `ColorFilter/Model-Green`, and
`ColorFilter/Model-Blue`, for pigmented image-sensor color filter resists. Load
them with `db="tests/custom-db"`. They are models, not measurements, and their
sources start with "Model, not measured". Each one is a tabulated `nk` record
from 350 to 1100 nm in 5 nm steps. It comes from a Kramers-Kronig-consistent
model: Gaussian absorption oscillators on a Sellmeier resin background. The
oscillator amplitudes were fitted so that a 1 um film's internal transmittance
`exp(-4 pi k d / lambda)` follows typical Bayer filter shapes. Blue passes
about 400-490 nm and green about 502-582 nm, and both turn transparent again in
the near infrared. Red is a long-pass filter with its 50% edge near 595 nm.
Neighboring filters cross at about 0.3 transmittance. Peak k is about
0.22-0.27. For another thickness, scale the transmittance as
`T(d) = T(1 um)**(d / 1 um)`. Near strong absorption bands n departs from the
resin's about 1.53-1.57; blue reaches about 1.28 near 515 nm.

## Static snapshot and validation

The RefractiveIndex.INFO import was a one-time operation. The vendor JSON
files are a static snapshot, not a continuously synchronized upstream
database. There is no ongoing importer or automatic refresh.

The `xmdm` command checks and creates databases:

```bash
xmdm init ./my-database                     # empty v2 database
xmdm init --legacy ./my-v1-database         # empty v1 database
xmdm migrate ./my-v1-database ./my-v2-database
xmdm verify                                 # vendor database
xmdm verify --db ./my-database              # custom database, vendor, overrides
xmdm verify --db ./my-database --no-vendor  # custom database alone
```

`xmdm verify` checks custom databases for index and record identity
mismatches, duplicate selectors and UUIDs, files missing from the index, and
model data (`validate_record_data()`), and exits nonzero on any error.
`verify_database()` returns the same report in Python. For a custom database,
maintain both the payload and its index reference in the matching physics group.
`xmdm migrate` validates a v1 source and writes a v2 copy to a new directory,
preserving payloads and UUIDs.

## Adding records to the vendor database

Custom records verified for general use can join the vendor database:

1. Copy the record files into `src/xmdm/db/_data/<physics>/<material>/` and add their
   references to `src/xmdm/db/_data/index.json`.
2. Run `./build.sh` to rebuild `src/xmdm/db/vendor.sqlite`. The build refuses
   a source with format problems and lists them. `./build.sh --check` reports
   whether the SQLite file matches the JSON.
3. Run `xmdm verify` and the tests before committing.

Only the JSON source is committed; `vendor.sqlite` is built and ignored by
git. In a source checkout, xmdm refuses to read a vendor database that no
longer matches its JSON source and asks for `./build.sh`.
