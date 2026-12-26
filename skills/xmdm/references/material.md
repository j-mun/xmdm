# Tabulated materials, units and interpolation

## API

Use `Material.from_db(selector, unit=..., kind=...)` to load a record. Evaluate it with `material.interp(coordinates, unit=..., kind=..., interp=...)`.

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
