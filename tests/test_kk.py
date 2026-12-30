"""Check principal values and sign conventions for sampled KK transforms."""

import jax
import jax.numpy as jp
import numpy as np

from xmdm.kk import imag_to_real, real_to_imag


def test_piecewise_linear_spectrum():
  frequency = jp.array([1., 2., 4.])
  samples = jp.array([0., 1., 0.])
  positive_pole = np.log(2)
  negative_pole = 3 * np.log(9 / 8)
  expected_real = (positive_pole + negative_pole) / np.pi
  expected_imag = (negative_pole - positive_pole) / np.pi

  np.testing.assert_allclose(imag_to_real(frequency, samples, at=2.),
                             expected_real, atol=1e-6)
  np.testing.assert_allclose(real_to_imag(frequency, 1 + samples, at=2., real_inf=1.),
                             expected_imag, atol=1e-6)
  assert jp.all(jp.isfinite(imag_to_real(frequency, samples)))
  assert jp.isnan(imag_to_real(frequency, samples.at[0].set(1.))[0])
  assert jp.isnan(real_to_imag(frequency, samples.at[-1].set(1.))[-1])
  assert real_to_imag(jp.array([0., 1.]), jp.array([1., 0.]), at=0.) == 0


def test_lorentz_response():
  frequency = jp.concatenate((jp.zeros(1), jp.geomspace(0.001, 50., 4800)))
  at = jp.array([[0.5, 1.0], [1.3, 2.0]])

  def lorentz(points):
    return 1 / (1 - points**2 - 0.3j * points)

  response = lorentz(frequency)
  expected = lorentz(at)
  np.testing.assert_allclose(jax.jit(imag_to_real)(frequency, response.imag, at=at),
                             expected.real, atol=5e-4)
  np.testing.assert_allclose(real_to_imag(frequency, response.real, at=at),
                             expected.imag, atol=5e-4)
  derivative = jax.grad(
    lambda strength: imag_to_real(frequency, strength * response.imag, at=0.5)
  )(1.0)
  np.testing.assert_allclose(derivative, expected.real[0, 0], atol=5e-4)
