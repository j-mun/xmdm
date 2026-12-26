# XMDM material database

xmdm reads two kinds of material databases:

- The **vendor database** ships with xmdm as a read-only SQLite file,
  `xmdm/db/vendor.sqlite`. It is always available. Its source is a
  material-first JSON catalog in the repository, `src/xmdm/db/_data/`, which
  `./build.sh` and `pip install` pack into SQLite; installed packages contain
  only the SQLite file.
- **Custom databases** are material-first JSON directories, such as your own
  measurements or models, selected with `db=`.

Both use the same material-first JSON layout:

```text
my-database/
  index.json
  Ag/
    <record-uuid>.json
  Si/
    <record-uuid>.json
```

Each top-level material key is a stable identifier (usually a chemical
formula or element symbol). The catalog entry provides a display name, aliases,
and record references. Each reference points to one record JSON file, whose
`model` field specifies how its `data` is represented. The database has no
separate directory per model.

See the [database schema reference](../../../src/xmdm/db/_data/README.md) for
fuller model payload examples and provenance fields.

## Select and load records

Pass a material/record selector to the relevant model loader. Without `db`,
records come from the vendor database.

```python
from xmdm import Material, RefractiveIndexFormula

silver = Material.from_db('Ag/Johnson', unit='nm', kind='n', verbose=False)
formula = RefractiveIndexFormula.from_db('SiO2/Malitson')

print(Material.avail('Ag'))  # available tabulated records for silver
print(RefractiveIndexFormula.avail())
```

The record selector is `material/name`, not a path to the JSON file. Use
`Material.avail()` or a model's `avail()` method to list matching materials
and records. Each `from_db()` validates the record structure before creating
the model.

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

- A custom record replaces a vendor record with the same material, model, and
  name, or with the same UUID. The replacement is silent; `xmdm verify --db`
  and `xmdm.db.overridden_records()` list the vendor records it hides.
- Materials with the same ID are merged: a custom database can add records to
  a vendor material. A name or alias that matches materials in several
  databases selects the highest-priority one.
- Only a record that is not found falls back. A missing directory, an invalid
  index, or a custom record that fails its checks is an error.
- `available_*`, `load_record`, and `load_catalog` accept `vendor=False` to
  read the custom databases alone. `load_index(path)` reads a single custom
  database's `index.json`.

## Catalog and record layout

`index.json` has a schema version and a `materials` object. A simplified
catalog entry looks like:

```json
{
  "schema_version": "1",
  "materials": {
    "Ag": {
      "name": "silver",
      "aliases": ["Ag"],
      "records": [
        {
          "id": "00000000-0000-4000-8000-000000000001",
          "physics": "optics",
          "model": "tabulated",
          "name": "Johnson",
          "source": "Original publication reference",
          "path": "Ag/00000000-0000-4000-8000-000000000001.json"
        }
      ]
    }
  }
}
```

Each record file is a JSON object with `schema_version`, `physics`, `model`,
`name`, `id`, `data`, and `metadata`. The current schema version is `"1"`.
The record UUID, material directory, record name, model, and catalog reference
must agree. Relative record paths are checked to remain inside the database.
Linear optical records use `physics: "optics"`; tabulated nonlinear
coefficients (`type: "n2"`) use `physics: "nlo"` (nonlinear optics).
The same value is stored in the record and its catalog reference.

For tabulated records, `data` contains a coordinate `unit`, property `type`,
and equal-length arrays `f`, `re`, and `im`. Despite the conventional field
name `f`, the coordinates can be wavelengths, frequencies, wavenumbers, or
photon energies. Units are case-sensitive: `m`, `nm`, `um`, `Hz`, `GHz`,
`THz`, `cm-1`, and `eV`.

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

## Vendor database contents and provenance

The vendor database contains 1,472 records across 276 materials. It includes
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
There are 207 nonlinear and 1,265 linear optical records.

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

One record in that snapshot, `AgGaSe2/Boyd-o`, has an incomplete upstream
formula-2 coefficient list. Its coefficients are retained exactly; evaluation
reports the malformed list rather than guessing a missing value.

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
xmdm init ./my-database                     # empty custom JSON database
xmdm verify                                 # vendor database
xmdm verify --db ./my-database              # custom database, vendor, overrides
xmdm verify --db ./my-database --no-vendor  # custom database alone
```

`xmdm verify` checks custom databases for index and record identity
mismatches, duplicate selectors and UUIDs, files missing from the index, and
model data (`validate_record_data()`), and exits nonzero on any error.
`verify_database()` returns the same report in Python. For a custom database,
maintain both the JSON record and its matching index reference, including the
`nlo` classification for `n2`.

## Adding records to the vendor database

Custom records verified for general use can join the vendor database:

1. Copy the record files into `src/xmdm/db/_data/<material>/` and add their
   references to `src/xmdm/db/_data/index.json`.
2. Run `./build.sh` to rebuild `src/xmdm/db/vendor.sqlite`. The build refuses
   a source with format problems and lists them. `./build.sh --check` reports
   whether the SQLite file matches the JSON.
3. Run `xmdm verify` and the tests before committing.

Only the JSON source is committed; `vendor.sqlite` is built and ignored by
git. In a source checkout, xmdm refuses to read a vendor database that no
longer matches its JSON source and asks for `./build.sh`.
