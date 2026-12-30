"""Copy a legacy custom JSON database into the physics-first layout."""

from __future__ import annotations

import json
import os
from pathlib import Path
from tempfile import TemporaryDirectory

from . import _store
from .validation import validate_record_data


def migrate_database(source:Path, destination:Path) -> int:
  '''Write a validated v2 copy of a v1 database and return its record count.'''
  source = source.resolve()
  if destination.resolve().is_relative_to(source):
    raise ValueError('the migration destination must be outside the source database')
  if destination.exists() or destination.is_symlink():
    raise ValueError(f'migration destination already exists: {str(destination)!r}')
  index = _store.read_index(source)
  if index['schema_version'] != _store.SCHEMA_VERSION:
    raise ValueError('the migration source must be a v1 database')
  records, problems = _store.check_database(source, index=index)
  if problems:
    raise ValueError('invalid migration source:\n  ' + '\n  '.join(problems))
  migrated = {
    **index,
    'schema_version': _store.INDEX_VERSION,
    'materials': {
      material_id: {key: value for key, value in entry.items() if key != 'records'}
      for material_id, entry in index['materials'].items()
    },
    'physics': {},
  }
  destination.parent.mkdir(parents=True, exist_ok=True)
  with TemporaryDirectory(dir=destination.parent) as temporary:
    staging = Path(temporary)
    for material_id, reference, record in records:
      validate_record_data(record)
      json.dumps(record, allow_nan=False)
      physics = record.get('physics', 'optics')
      if physics not in _store.PHYSICS or not _store._path_component(material_id):
        raise ValueError(f'cannot migrate record {record["id"]!r} in {physics}/{material_id}')
      relative_path = f'{physics}/{material_id}/{record["id"]}.json'
      property_name, value_unit = _store.record_property(record)
      group = migrated['physics'].setdefault(physics, {})
      group.setdefault(material_id, []).append({
        **{key: value for key, value in reference.items() if key != 'physics'},
        'path': relative_path,
        'property': property_name,
        'value_unit': value_unit,
      })
      path = staging / relative_path
      path.parent.mkdir(parents=True, exist_ok=True)
      payload = (source / reference['path']).read_bytes()
      if json.loads(payload) != record:
        raise ValueError(f'source record {record["id"]!r} changed during migration')
      path.write_bytes(payload)
    (staging / 'index.json').write_text(
      json.dumps(migrated, ensure_ascii=False, indent=2, allow_nan=False) + '\n',
      encoding='utf-8',
    )
    _, problems = _store.check_database(staging)
    if problems:
      raise ValueError('invalid migrated database:\n  ' + '\n  '.join(problems))
    destination.mkdir()
    try:
      os.replace(staging, destination)
    except OSError:
      destination.rmdir()
      raise
  return len(records)
