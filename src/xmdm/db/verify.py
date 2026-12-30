"""Check custom JSON databases and the vendor database."""

from __future__ import annotations

import json
from typing import Any

from . import _store
from .database import (
  VENDOR,
  DatabasePaths,
  _catalog,
  _vendor_source,
  database_paths,
  overridden_records,
)
from .validation import validate_record_data


def _check_payload(record:dict[str, Any]) -> None:
  validate_record_data(record)
  json.dumps(record, allow_nan=False)


def verify_database(
    db:DatabasePaths=None,
    *,
    vendor:bool=True,
) -> dict[str, Any]:
  '''Validate every record of the selected databases.

  Custom databases get format checks (index, record identity, duplicate
  selectors, unindexed files) and model-payload validation. The vendor
  database gets payload validation and, in a source checkout, a check that it
  matches its JSON source.

  Args:
    db: custom JSON database directory, or several in priority order.
    vendor: also check the vendor database and report the vendor records
      that custom records override.

  Returns:
    ``valid``, ``checked`` (records), ``errors`` (each with ``database`` and
    ``error``, plus ``record`` and ``model`` for record errors), and
    ``overrides`` (vendor or lower-priority records hidden by custom ones).
  '''
  errors: list[dict[str, Any]] = []
  checked = 0
  for root in database_paths(db):
    try:
      records, problems = _store.check_database(root)
    except ValueError as error:
      errors.append({'database': str(root), 'error': str(error)})
      continue
    errors.extend({'database': str(root), 'error': problem} for problem in problems)
    for material_id, reference, record in records:
      checked += 1
      try:
        _check_payload(record)
      except (KeyError, TypeError, ValueError) as error:
        errors.append({
          'database': str(root),
          'record': f'{material_id}/{reference["name"]}',
          'model': reference.get('model'),
          'error': str(error),
        })
  overrides: list[dict[str, Any]] = []
  if vendor:
    try:
      source = _vendor_source()
    except ValueError as error:
      errors.append({'database': VENDOR, 'error': str(error)})
    else:
      for material_id, entry in source.materials.items():
        for reference in entry['records']:
          checked += 1
          label = f'{material_id}/{reference["name"]}'
          try:
            _check_payload(source.read(material_id, reference, label))
          except (KeyError, TypeError, ValueError) as error:
            errors.append({
              'database': VENDOR,
              'record': label,
              'model': reference.get('model'),
              'error': str(error),
            })
  if db is not None and not errors:
    try:
      _catalog(db, vendor)
    except ValueError as error:
      errors.append({'database': 'catalog', 'error': str(error)})
    else:
      if vendor:
        overrides = [
          {
            'record': f'{item["material_id"]}/{item["name"]}',
            'model': item.get('model'),
            'database': item['database'],
          }
          for item in overridden_records(db)
        ]
  return {
    'valid': not errors,
    'checked': checked,
    'errors': errors,
    'overrides': overrides,
  }


__all__ = ['verify_database']
