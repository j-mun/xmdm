# Python style guide

Applies to all Python code, including tests, demos, benchmark scripts and notebook
code cells. Third-party and generated code (`thirdparty/`, `build/`) is exempt.

## Rules

- **Indentation:** two spaces, no tabs.
- **Docstrings:** `""" ... """` for modules; `''' ... '''` for classes, functions
  and methods.
- **Docstring sections:** `Args:` and `Returns:` for functions and methods,
  `Attributes:` for class fields, each followed by indented `name: description`
  entries.
- **Annotations and defaults:** no spaces around `:` or `=` for function parameters
  and class fields: `arg:type=default`. Spacing inside the type or value, and around
  `->`, is unchanged.
- **Strings:** single quotes. Use double quotes only where the text contains a
  single quote, and `"""` for module docstrings.
- **Instance argument:** name it `c`, not `self`; class methods use `cls`. Keep
  `self` only where `c` already means something else inside the method.
- **Imports:** `import jax.numpy as jp`.

## Common practice

Habits found across the packages. Follow them in new code; where a file already
does otherwise, match the file.

- `import numpy as np`, `import matplotlib.pyplot as plt`.
- `from __future__ import annotations` in package sources.
- f-strings for formatting.
- `X | None` rather than `Optional[X]`.
- Lines mostly fit in 88 columns.

## Example

```python
"""Module docstring."""

from __future__ import annotations

from dataclasses import dataclass

import jax.numpy as jp


@dataclass
class Grid:
  '''Uniform grid.

  Attributes:
    spacing: cell size.
    origin: (x, y) of the first cell corner.
    name: optional label.
  '''
  spacing:float=0.02
  origin:tuple[float, float]=(0.0, 0.0)
  name:str | None=None

  def coords(c, n:int, axis:int=0) -> jp.ndarray:
    '''Cell-center coordinates along one axis.

    Args:
      n: number of cells.
      axis: 0 for x, 1 for y.

    Returns:
      Array of shape (n,).
    '''
    return c.origin[axis] + c.spacing * (jp.arange(n) + 0.5)
```
