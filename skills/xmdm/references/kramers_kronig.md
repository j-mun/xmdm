# Kramers-Kronig transforms

## API

- `xmdm.kk.imag_to_real(frequency, imag, *, at=None, real_inf=0.0)` recovers the
  real part from the imaginary samples and adds `real_inf`.
- `xmdm.kk.real_to_imag(frequency, real, *, at=None, real_inf=0.0)` subtracts
  `real_inf` from the real samples before recovering the imaginary part.

Use the $e^{-i\omega t}$ convention. Set `real_inf` to the real high-frequency
limit of the response. For example, use `1.0` for refractive index or relative
permittivity that tends to unity.

Supply matching 1D arrays with at least two samples. The frequency grid must be
finite, nonnegative and strictly increasing. Uneven spacing is supported. Use
Hz, rad/s or another coordinate proportional to frequency such as eV. Convert
wavelengths to frequencies and reorder both arrays together before transforming.
`at` defaults to the sample grid and can also be a scalar or array in the same
frequency units. The transforms support JAX `jit` and differentiation with
respect to the response samples wherever the integral is finite for nearby
sample values.

## Finite-band behavior

The input component is interpolated linearly between samples. Outside the band
the imaginary part is zero and the real part equals `real_inf`, depending on
which component is supplied. This truncation can introduce errors even at
interior evaluation frequencies. At a band edge where the input jumps from
its outside value, the integral diverges and the result is `NaN`. An input
that meets its outside value at the edge has a finite transform there. The
`real_to_imag` transform returns zero at DC by odd symmetry.

See [Kramers-Kronig relations](../../../docs/theory/kramers_kronig.md) for the
equations and underlying assumptions.
