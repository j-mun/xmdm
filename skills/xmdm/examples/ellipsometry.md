# Convert ellipsometric angles to complex ratios

Keywords: Psi, Delta, phase, rho

APIs: xmdm.ellipsometry_rho

At 45 degrees the magnitude is unity. The two phase angles give real and imaginary ratios.

```python
import jax.numpy as jp
from xmdm import ellipsometry_rho

psi = jp.array([45., 45.])
delta = jp.array([0., 90.])
rho = ellipsometry_rho(psi, delta, angle_unit='deg')
assert jp.allclose(rho, jp.array([1., 1j]), atol=1e-6)
```

[Usage and pitfalls](../references/retrieval.md#common-pitfalls)
