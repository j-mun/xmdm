# Interpolate the complex index of silver

Keywords: optical constants, metal, Ag, cubic

APIs: xmdm.Material.from_db, Material.interp

Use the Johnson record at three visible wavelengths in nm.

```python
import jax.numpy as jp
from xmdm import Material

silver = Material.from_db('Ag/Johnson', unit='nm', kind='n', verbose=False)
wl = jp.array([450., 550., 650.])
index = silver.interp(wl, unit='nm', kind='n', interp='cubic')
assert index.shape == wl.shape and jp.isfinite(index).all()
```

[Usage and pitfalls](../references/material.md#common-pitfalls)
