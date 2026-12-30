"""Model payload validation without allocating numerical device arrays."""

from __future__ import annotations

import math
from typing import Any

from ._store import REFERENCE_PROPERTIES
from .database import tabulated_arrays


# Parameter definitions for record schema 1. "wavelength" denotes the unit
# selected by the record, or micrometers when it is omitted.
_MODEL_PARAMETERS = {
  'drude': {
    'eps_inf': ('1', False), 'omega_p': ('eV', False), 'gamma': ('eV', False),
  },
  'lorentz': {
    'eps_inf': ('1', False), 'omega_p': ('eV', False), 'f': ('1', True),
    'gamma': ('eV', True), 'omega_0': ('eV', True),
  },
  'sellmeier': {'B': ('1', True), 'C': ('wavelength^2', True)},
  'cauchy': {
    'A': ('1', False), 'B': ('wavelength^2', False), 'C': ('wavelength^4', False),
  },
  'rii_formula': {'coefficients': ('formula-dependent', True)},
}
_WAVELENGTH_MODELS = ('sellmeier', 'cauchy', 'rii_formula')


def numeric_parameter(value:Any, name:str, *, array:bool=False) -> Any:
  if array and (not isinstance(value, list) or not value):
    raise ValueError(f'{name} must be a non-empty numeric array')
  values = value if array else [value]
  if any(
    isinstance(item, bool)
    or not isinstance(item, (int, float))
    or not math.isfinite(item)
    for item in values
  ):
    raise ValueError(f'{name} must contain finite numeric values')
  return value


def model_parameters(record:dict[str, Any]) -> dict[str, Any]:
  '''Validate an analytic record and return its numerical model parameters.'''
  model = record['model']
  data = record['data']
  definition = _MODEL_PARAMETERS.get(model)
  if definition is None:
    raise ValueError(f'unsupported model: {model!r}')
  if model == 'rii_formula':
    formula = data.get('formula')
    if isinstance(formula, bool) or not isinstance(formula, int) or not 1 <= formula <= 9:
      raise ValueError('RefractiveIndex.INFO formula must be an integer from 1 to 9')
    wavelength_range = data.get('wavelength_range')
    if wavelength_range is not None:
      if (
        not isinstance(wavelength_range, list)
        or len(wavelength_range) != 2
        or any(
          isinstance(value, bool)
          or not isinstance(value, (int, float))
          or not math.isfinite(value)
          for value in wavelength_range
        )
        or wavelength_range[0] <= 0
        or wavelength_range[1] <= wavelength_range[0]
      ):
        raise ValueError('wavelength_range must be two increasing positive values')
  parameters = {
    field: numeric_parameter(data.get(field), field, array=array)
    for field, (_, array) in definition.items()
  }
  array_lengths = {
    len(parameters[field]) for field, (_, array) in definition.items() if array
  }
  if len(array_lengths) > 1:
    raise ValueError(f'{model} coefficient array lengths differ')
  if model in _WAVELENGTH_MODELS and data.get('unit', 'um') not in (
    'm', 'nm', 'um',
  ):
    raise ValueError(f'unsupported {model} wavelength unit')
  return parameters


def validate_record_data(record:dict[str, Any]) -> None:
  '''Validate the payload used by the numerical loaders and server writes.'''
  if record['model'] == 'tabulated':
    tabulated_arrays(record)
    return
  if record['model'] == 'reference_value':
    _validate_reference_value(record)
    return
  model_parameters(record)


def _validate_reference_value(record:dict[str, Any]) -> None:
  data = record['data']
  name = data.get('property')
  if not isinstance(name, str) or name not in REFERENCE_PROPERTIES:
    raise ValueError(f'unsupported reference property: {name!r}')
  physics, unit, component = REFERENCE_PROPERTIES[name]
  if record.get('physics') != physics or data.get('unit') != unit:
    raise ValueError(f'{name} requires physics {physics!r} and unit {unit!r}')
  value = data.get('value')
  if component is None:
    numeric_parameter(value, name)
    return
  if not isinstance(value, dict) or not value:
    raise ValueError(f'{name} requires named tensor components')
  rows = '123' if component == 'd' else '123456'
  columns = '123' if component == 'r' else '123456'
  for key, coefficient in value.items():
    if (
      not isinstance(key, str) or len(key) != 3 or key[0] != component
      or key[1] not in rows or key[2] not in columns
    ):
      raise ValueError(f'invalid tensor component {key!r} for {name}')
    numeric_parameter(coefficient, key)
