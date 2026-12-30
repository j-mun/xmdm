"""Finite-band Kramers-Kronig transforms for sampled material responses."""

from __future__ import annotations

import jax.numpy as jp
from jax import vmap
from jax.typing import ArrayLike

__all__ = ['imag_to_real', 'real_to_imag']


def _transform(
    frequency:ArrayLike,
    samples:ArrayLike,
    at:ArrayLike | None,
    real_inf:ArrayLike,
    *,
    from_imag:bool,
) -> jp.ndarray:
  frequency = jp.asarray(frequency)
  samples = jp.asarray(samples)
  at = frequency if at is None else jp.asarray(at)
  real_inf = jp.asarray(real_inf)
  if frequency.ndim != 1 or frequency.size < 2 or samples.shape != frequency.shape:
    raise ValueError('frequency and samples must be matching 1D arrays of length >= 2')
  if any(jp.iscomplexobj(value) for value in (frequency, samples, at)):
    raise ValueError('frequency, samples, and evaluation frequencies must be real')
  if real_inf.ndim != 0 or jp.iscomplexobj(real_inf):
    raise ValueError('real_inf must be a real scalar')

  dtype = jp.result_type(frequency, samples, at, real_inf, jp.float32)
  frequency = frequency.astype(dtype)
  at = at.astype(dtype)
  samples = samples.astype(dtype)
  if not from_imag:
    samples = samples - real_inf

  # A common scale keeps the logarithms dimensionless. The transform is
  # invariant to a common change of frequency units.
  scale = frequency[-1]
  slopes = jp.diff(samples) / (jp.diff(frequency) / scale)

  def cauchy(pole):
    distance = (frequency - pole) / scale
    on_pole = distance == 0
    log_distance = jp.log(jp.where(on_pole, 1, jp.abs(distance)))
    # Integrate by parts on each linear segment. Interior boundary terms
    # cancel, and the log primitive tends to zero at the pole.
    primitive = distance * (log_distance - 1)
    boundary = samples[-1] * log_distance[-1] - samples[0] * log_distance[0]
    integral = boundary - jp.sum(slopes * jp.diff(primitive))
    divergent = (on_pole[0] & (samples[0] != 0)) | (on_pole[-1] & (samples[-1] != 0))
    return jp.where(divergent, jp.nan, integral)

  def evaluate(point):
    positive = cauchy(point)
    negative = cauchy(-point)
    if from_imag:
      return real_inf + (positive + negative) / jp.pi
    return jp.where(point == 0, 0, (negative - positive) / jp.pi)

  return vmap(evaluate)(at.reshape(-1)).reshape(at.shape)


def imag_to_real(
    frequency:ArrayLike,
    imag:ArrayLike,
    *,
    at:ArrayLike | None=None,
    real_inf:ArrayLike=0.0,
) -> jp.ndarray:
  '''Recover the real response from the imaginary response for exp(-iωt).

  Args:
    frequency: Strictly increasing, finite, nonnegative frequencies. Use a
      coordinate proportional to frequency, such as Hz, rad/s, or eV.
    imag: Real-valued imaginary response samples with the same 1D shape as
      `frequency`. Samples are interpolated linearly and taken as zero outside
      the sampled band.
    at: Nonnegative evaluation frequencies in the same units. Defaults to
      `frequency`. Accepts a scalar or an array.
    real_inf: Scalar real high-frequency limit of the response.

  Returns:
    Real response with the shape of `at` (or `frequency`). A band endpoint
    with a nonzero imaginary sample has a divergent integral and returns NaN.
  '''
  return _transform(frequency, imag, at, real_inf, from_imag=True)


def real_to_imag(
    frequency:ArrayLike,
    real:ArrayLike,
    *,
    at:ArrayLike | None=None,
    real_inf:ArrayLike=0.0,
) -> jp.ndarray:
  '''Recover the imaginary response from the real response for exp(-iωt).

  Args:
    frequency: Strictly increasing, finite, nonnegative frequencies. Use a
      coordinate proportional to frequency, such as Hz, rad/s, or eV.
    real: Real response samples with the same 1D shape as `frequency`.
      `real - real_inf` is interpolated linearly and taken as zero outside
      the sampled band.
    at: Nonnegative evaluation frequencies in the same units. Defaults to
      `frequency`. Accepts a scalar or an array.
    real_inf: Scalar real high-frequency limit of the response.

  Returns:
    Imaginary response with the shape of `at` (or `frequency`). A positive
    band endpoint where `real` differs from `real_inf` returns NaN. The
    imaginary response at zero is zero by odd symmetry.
  '''
  return _transform(frequency, real, at, real_inf, from_imag=False)
