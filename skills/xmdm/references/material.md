# Tabulated materials, units and interpolation

## API

Use `Material.from_db(selector, unit=..., kind=..., physics='optics')` to
load a record. Use `physics='nlo'` for a two-part nonlinear selector.
A qualified selector such as `nlo/ZnSe/Matteo-200ps` or a UUID specifies its
own physics. Evaluate the result with `material.interp`.

`Material.avail(physics='optics')` lists materials with optical tables.
Pass a material name for its record names or `physics='nlo'` for nonlinear
tables. The printed names appear in aligned columns sized to the terminal.
Use `verbose=False` to return the list without printing it. Analytic model
classes accept the same `physics` and `avail` options.

## Common Pitfalls

- Find selectors with `Material.avail('Ag')`. Use `material/record` without
  a file extension. Check a model's own `avail()` for compatible records.
- Specify units when loading and querying. Names are case-sensitive.
  Wavelengths accept `m`, `um`, `nm`. Other coordinates include `Hz`,
  `GHz`, `THz`, `cm-1` and `eV`.
- `kind='n'` or `'nk'` gives complex index. Use `'e'` or `'eps'` for
  relative permittivity. For example, XFMS slab index and pattern
  permittivity require different quantities. Tabulated `'k'` is extinction
  and `'n2'` is the nonlinear coefficient.
- Check the data range before evaluating. Linear and cubic interpolation
  clip out-of-range queries to endpoints by default. Choose `extrap=True`
  deliberately. Load records outside JIT and transform numerical queries.

## Examples

- [Interpolate the complex index of silver](../examples/silver_index.md)
