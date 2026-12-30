---
name: xmdm
description: Use XMDM for optical constants, material database lookup, refractive index and permittivity interpolation, dispersion models, ellipsometry and S-parameter retrieval.
---

# XMDM

Choose a tabulated record for measured samples or a dispersion model for
an analytic fit. Record the selector, units and spectral range with the
simulation so another run can reproduce the same material.

## Find a task

- [Tabulated materials, units and interpolation](references/material.md#api) · [Pitfalls](references/material.md#common-pitfalls)
- [Dispersion models, custom data and parameter retrieval](references/retrieval.md#api) · [Pitfalls](references/retrieval.md#common-pitfalls)
- [Kramers-Kronig transforms for sampled spectra](references/kramers_kronig.md#api)

## Detailed guides

- [Physics-first selectors, custom databases, and migration](references/database.md)
- [Thermal, mechanical, and tensor reference values](references/database.md#reference-property-records)
- [PIC and quantum-optics material coefficients](references/database.md#nonlinear-pic-materials)
- [Nonlinear optical susceptibilities and the Kerr coefficient](../../docs/theory/nonlinear_optics.md)
- [XMDM tutorial](references/tutorials.md)

## Examples

- [Interpolate the complex index of silver](examples/silver_index.md)
- [Convert ellipsometric angles to complex ratios](examples/ellipsometry.md)
- [Nonlinear optics and thermal properties notebook](../../demo/nonlinear_optics_and_thermal.ipynb)

## Selective reading

Open only the matching example or reference section. From this directory,
search example metadata with `rg -i '^(Keywords|APIs):.*TERM' examples/`.
List headings with `rg -n '^#{2,4} ' FILE`. If anchors are ignored, change
the heading and file below to extract one section with its subsections.

```sh
awk -v h='## API' '
  /^```/ {code=!code}
  !code && $0==h {on=1; n=length($1); print; next}
  !code && on && /^#+ / && length($1)<=n {exit}
  on
' FILE
```

Verify unfamiliar arguments against the current source. The skill bundles the API
guides and examples. Links to theory, benchmarks, tests and demos require
the repository checkout.
