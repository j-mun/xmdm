"""JSON database format checks and the vendor SQLite builder.

This module uses only the standard library and never imports ``xmdm``:
``setup.py`` loads it by file path inside pip's isolated build environment,
where xmdm's runtime dependencies (JAX) are not installed. Run it directly to
rebuild the vendor database from its JSON source::

  python src/xmdm/db/_store.py [--check]
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import sqlite3
import sys
import unicodedata
import uuid
from pathlib import Path
from typing import Any, Sequence

SCHEMA_VERSION = '1'
INDEX_VERSION = '2'
VENDOR_FORMAT = '2'
PHYSICS = ('optics', 'nlo', 'thermal', 'mechanical')
REFERENCE_PROPERTIES = {
  'pockels_coefficient': ('nlo', 'pm/V', 'r'),
  'second_order_nonlinear_coefficient': ('nlo', 'pm/V', 'd'),
  'second_order_susceptibility': ('nlo', 'pm/V', None),
  'nonlinear_refractive_index': ('nlo', 'm^2/W', None),
  'photoelastic_coefficient': ('optics', '1', 'p'),
  'thermal_conductivity': ('thermal', 'W/(m K)', None),
  'thermal_diffusivity': ('thermal', 'm^2/s', None),
  'linear_thermal_expansion': ('thermal', '1/K', None),
  'specific_heat_capacity': ('thermal', 'J/(kg K)', None),
  'mass_density': ('mechanical', 'kg/m^3', None),
  'youngs_modulus': ('mechanical', 'GPa', None),
  'poisson_ratio': ('mechanical', '1', None),
}
VENDOR_SOURCE = Path(__file__).resolve().with_name('_data')
VENDOR_DATABASE = Path(__file__).resolve().with_name('vendor.sqlite')

_VENDOR_SCHEMA = '''
  CREATE TABLE meta (key TEXT PRIMARY KEY, value TEXT NOT NULL);
  CREATE TABLE materials (
    position INTEGER PRIMARY KEY,
    id TEXT NOT NULL UNIQUE,
    entry TEXT NOT NULL
  );
  CREATE TABLE records (
    position INTEGER PRIMARY KEY,
    id TEXT NOT NULL UNIQUE,
    material_id TEXT NOT NULL REFERENCES materials(id),
    name TEXT NOT NULL,
    physics TEXT NOT NULL,
    model TEXT NOT NULL,
    reference TEXT NOT NULL,
    payload TEXT NOT NULL
  );
  CREATE INDEX records_physics_idx ON records(physics, material_id, model);
'''


def normalized(value:str) -> str:
  '''Case- and accent-insensitive form used to match names and aliases.'''
  return ''.join(
    character
    for character in unicodedata.normalize('NFKD', value).casefold()
    if not unicodedata.combining(character)
  )


def read_json(path:Path) -> dict[str, Any]:
  '''Read a JSON object from a database file.'''
  if not path.is_file():
    raise ValueError(f'database file does not exist: {str(path)!r}')
  try:
    with path.open(encoding='utf-8') as stream:
      value = json.load(stream)
  except json.JSONDecodeError as error:
    raise ValueError(f'invalid JSON database file: {str(path)!r}') from error
  except OSError as error:
    raise ValueError(f'could not read database file: {str(path)!r}') from error
  if not isinstance(value, dict):
    raise ValueError(f'expected a JSON object in database file: {str(path)!r}')
  return value


def read_index(root:Path) -> dict[str, Any]:
  '''Read and check the ``index.json`` of a JSON database directory.'''
  index_path = root / 'index.json'
  if not root.is_dir():
    raise ValueError(f'material database directory does not exist: {str(root)!r}')
  if not index_path.is_file():
    raise ValueError(f'material database index does not exist: {str(index_path)!r}')
  index = read_json(index_path)
  version = index.get('schema_version')
  if version not in (SCHEMA_VERSION, INDEX_VERSION):
    raise ValueError(
      f'unsupported database schema version in {str(index_path)!r}: '
      f'{index.get("schema_version")!r}'
    )
  materials = index.get('materials')
  if not isinstance(materials, dict):
    raise ValueError(f'invalid material catalog in {str(index_path)!r}')
  for material_id, entry in materials.items():
    if (
      not isinstance(material_id, str)
      or not material_id
      or not isinstance(entry, dict)
    ):
      raise ValueError(f'invalid material entry in {str(index_path)!r}')
    aliases = entry.get('aliases', [])
    if (
      not isinstance(entry.get('name'), str)
      or not entry['name']
      or not isinstance(aliases, list)
      or not all(isinstance(alias, str) for alias in aliases)
    ):
      raise ValueError(f'invalid material entry in {str(index_path)!r}')
    if version == SCHEMA_VERSION:
      _check_references(entry.get('records', []), index_path)
    elif 'records' in entry or not _path_component(material_id):
      raise ValueError(f'invalid material entry in {str(index_path)!r}')
  if version == INDEX_VERSION:
    groups = index.get('physics')
    if not isinstance(groups, dict):
      raise ValueError(f'invalid physics catalog in {str(index_path)!r}')
    for physics, group in groups.items():
      if physics not in PHYSICS or not isinstance(group, dict):
        raise ValueError(f'invalid physics group {physics!r} in {str(index_path)!r}')
      for material_id, references in group.items():
        if material_id not in materials:
          raise ValueError(f'unknown material {material_id!r} in physics group {physics!r}')
        _check_references(references, index_path)
        for reference in references:
          if (
            reference.get('physics', physics) != physics
            or reference.get('path') != f'{physics}/{material_id}/{reference["id"]}.json'
            or not isinstance(reference.get('property'), str)
            or 'value_unit' not in reference
            or (
              reference['value_unit'] is not None
              and not isinstance(reference['value_unit'], str)
            )
          ):
            raise ValueError(f'invalid {physics} record reference in {str(index_path)!r}')
  return index


def _path_component(value:str) -> bool:
  return value not in ('', '.', '..') and '/' not in value and '\\' not in value


def _check_references(references:Any, path:Path) -> None:
  if not isinstance(references, list) or any(
    not isinstance(reference, dict)
    or not all(
      isinstance(reference.get(field), str) and reference[field]
      for field in ('id', 'model', 'name', 'path')
    )
    or not isinstance(reference.get('physics', 'optics'), str)
    for reference in references
  ):
    raise ValueError(f'invalid record references in {str(path)!r}')
  for reference in references:
    try:
      uuid.UUID(reference['id'])
    except ValueError as error:
      raise ValueError(f'invalid record ID in {str(path)!r}') from error


def index_materials(index:dict[str, Any]) -> dict[str, Any]:
  '''Project either index version onto the shared material catalog.'''
  if index['schema_version'] == SCHEMA_VERSION:
    return {
      material_id: {'records': [], **entry}
      for material_id, entry in index['materials'].items()
    }
  materials = {
    material_id: {**entry, 'records': []}
    for material_id, entry in index['materials'].items()
  }
  for physics, group in index['physics'].items():
    for material_id, references in group.items():
      materials[material_id]['records'].extend(
        {**reference, 'physics': physics} for reference in references
      )
  return materials


def record_property(record:dict[str, Any]) -> tuple[str, str | None]:
  '''Identify the native property and its unit for existing record models.'''
  model = record['model']
  if model == 'reference_value':
    return record['data'].get('property'), record['data'].get('unit')
  if model == 'tabulated':
    kind = record['data'].get('type')
    if kind == 'n2':
      return 'nonlinear_refractive_index', record['data'].get('value_unit')
    if kind == 'k':
      return 'extinction_coefficient', '1'
    if kind in ('e', 'eps'):
      return 'relative_permittivity', '1'
  elif model in ('drude', 'lorentz', 'sellmeier'):
    return 'relative_permittivity', '1'
  return 'refractive_index', '1'


def record_path(root:Path, reference:dict[str, Any], label:str) -> Path:
  '''Resolve a record file path, refusing paths outside the database root.'''
  relative_path = reference.get('path')
  if not isinstance(relative_path, str):
    raise ValueError(f'invalid record path for {label!r}')
  path = (root / relative_path).resolve()
  try:
    path.relative_to(root.resolve())
  except ValueError as error:
    raise ValueError(f'record path escapes database root for {label!r}') from error
  return path


def check_record(
    record:dict[str, Any],
    reference:dict[str, Any],
    material_id:str,
    label:str,
    path:Path | None=None,
) -> None:
  '''Check a record payload against its index reference.'''
  where = repr(str(path)) if path is not None else repr(label)
  if record.get('schema_version') != SCHEMA_VERSION:
    raise ValueError(
      f'unsupported record schema version in {where}: '
      f'{record.get("schema_version")!r}'
    )
  if record.get('id') != reference.get('id'):
    raise ValueError(f'record ID does not match index entry for {label!r}')
  if path is not None and (
    path.stem != record.get('id') or path.parent.name != material_id
  ):
    raise ValueError(f'record path does not match its identity for {label!r}')
  if (
    record.get('model') != reference.get('model')
    or record.get('name') != reference.get('name')
    or record.get('physics', 'optics') != reference.get('physics', 'optics')
  ):
    raise ValueError(f'record metadata does not match index entry for {label!r}')
  try:
    uuid.UUID(record['id'])
  except (KeyError, TypeError, ValueError, AttributeError) as error:
    raise ValueError(f'invalid record ID in {where}') from error
  if not isinstance(record.get('data'), dict):
    raise ValueError(f'invalid model data in {where}')
  if not isinstance(record.get('metadata'), dict):
    raise ValueError(f'invalid record metadata in {where}')
  if 'property' in reference and (
    reference['property'], reference.get('value_unit'),
  ) != record_property(record):
    raise ValueError(f'record property does not match index entry for {label!r}')


def check_database(
    root:Path,
    *,
    index:dict[str, Any] | None=None,
) -> tuple[list[tuple[str, dict[str, Any], dict[str, Any]]], list[str]]:
  '''Read every record of a JSON database and collect format problems.

  Args:
    root: database directory containing ``index.json``.

  Returns:
    ``(records, problems)``: ``(material_id, reference, record)`` for each
    record that passed, and one message per problem found. An unreadable
    index raises ``ValueError`` instead.
  '''
  index = read_index(root) if index is None else index
  records = []
  problems = []
  paths = set()
  ids = set()
  selectors = set()
  for material_id, entry in index_materials(index).items():
    for reference in entry['records']:
      label = f'{material_id}/{reference.get("name")}'
      selector = (
        reference.get('physics', 'optics'),
        normalized(material_id), reference.get('model'),
        normalized(str(reference.get('name', ''))),
      )
      if selector in selectors:
        problems.append(f'duplicate {reference.get("model")} record {label!r}')
      selectors.add(selector)
      record_id = uuid.UUID(reference['id'])
      if record_id in ids:
        problems.append(f'duplicate record ID {reference.get("id")!r}')
      ids.add(record_id)
      try:
        path = record_path(root, reference, label)
        paths.add(path)
        record = read_json(path)
        check_record(record, reference, material_id, label, path)
      except ValueError as error:
        problems.append(str(error))
        continue
      records.append((material_id, reference, record))
  root = root.resolve()
  for path in sorted(root.rglob('*.json')):
    if path.parent == root:
      continue
    if path not in paths:
      problems.append(f'record file is not in the index: {str(path)!r}')
  return records, problems


def source_digest(root:Path) -> str:
  '''SHA-256 over the relative paths and bytes of a database's JSON files.'''
  digest = hashlib.sha256()
  for path in sorted(root.rglob('*.json'), key=lambda item: item.as_posix()):
    digest.update(path.relative_to(root).as_posix().encode('utf-8') + b'\0')
    digest.update(path.read_bytes() + b'\0')
  return digest.hexdigest()


def _compact(value:Any) -> str:
  return json.dumps(value, ensure_ascii=False, separators=(',', ':'))


def build_vendor(source:Path, target:Path) -> dict[str, Any]:
  '''Pack a checked JSON database into a read-only vendor SQLite file.

  Args:
    source: JSON database directory.
    target: SQLite file to write; replaced atomically.

  Returns:
    Summary with the material and record counts and the source digest.
  '''
  index = read_index(source)
  records, problems = check_database(source, index=index)
  if problems:
    raise ValueError(
      f'cannot build the vendor database from {str(source)!r}:\n  '
      + '\n  '.join(problems)
    )
  digest = source_digest(source)
  temporary = target.with_name(target.name + '.tmp')
  temporary.unlink(missing_ok=True)
  connection = sqlite3.connect(temporary)
  try:
    connection.executescript(_VENDOR_SCHEMA)
    for position, (material_id, entry) in enumerate(index['materials'].items()):
      connection.execute(
        'INSERT INTO materials (position, id, entry) VALUES (?, ?, ?)',
        (
          position, material_id,
          _compact({k: v for k, v in entry.items() if k != 'records'}),
        ),
      )
    for position, (material_id, reference, record) in enumerate(records):
      connection.execute(
        '''
        INSERT INTO records
          (position, id, material_id, name, physics, model, reference, payload)
        VALUES (?, ?, ?, ?, ?, ?, ?, ?)
        ''',
        (
          position, record['id'], material_id, record['name'],
          record.get('physics', 'optics'), record['model'],
          _compact({k: v for k, v in reference.items() if k != 'path'}),
          _compact(record),
        ),
      )
    summary = {
      'format': VENDOR_FORMAT,
      'schema_version': SCHEMA_VERSION,
      'source_sha256': digest,
      'materials': len(index['materials']),
      'records': len(records),
    }
    connection.executemany(
      'INSERT INTO meta (key, value) VALUES (?, ?)',
      [(key, str(value)) for key, value in summary.items()],
    )
    connection.commit()
    connection.execute('VACUUM')
  finally:
    connection.close()
  os.replace(temporary, target)
  return summary


def vendor_meta(path:Path) -> dict[str, str]:
  '''Read the metadata table of a vendor SQLite file.'''
  connection = sqlite3.connect(f'{path.resolve().as_uri()}?mode=ro', uri=True)
  try:
    return dict(connection.execute('SELECT key, value FROM meta'))
  except sqlite3.DatabaseError as error:
    raise ValueError(f'invalid vendor database: {str(path)!r}') from error
  finally:
    connection.close()


def is_current(source:Path, target:Path) -> bool:
  '''Whether ``target`` was built from the current contents of ``source``.'''
  if not target.is_file():
    return False
  try:
    meta = vendor_meta(target)
  except ValueError:
    return False
  return (
    meta.get('format') == VENDOR_FORMAT
    and meta.get('source_sha256') == source_digest(source)
  )


def main(argv:Sequence[str] | None=None) -> int:
  parser = argparse.ArgumentParser(
    description='Build the xmdm vendor SQLite database from its JSON source.',
  )
  parser.add_argument('--source', type=Path, default=VENDOR_SOURCE)
  parser.add_argument('--output', type=Path, default=VENDOR_DATABASE)
  parser.add_argument(
    '--check', action='store_true',
    help='only report whether the output is up to date (exit 1 if not)',
  )
  parser.add_argument(
    '--force', action='store_true', help='rebuild even when up to date',
  )
  args = parser.parse_args(argv)
  current = is_current(args.source, args.output)
  if args.check:
    print(f'{args.output}: {"up to date" if current else "out of date"}')
    return 0 if current else 1
  if current and not args.force:
    print(f'{args.output}: up to date')
    return 0
  try:
    summary = build_vendor(args.source, args.output)
  except ValueError as error:
    print(error, file=sys.stderr)
    return 1
  print(
    f'{args.output}: {summary["records"]} records, '
    f'{summary["materials"]} materials'
  )
  return 0


if __name__ == '__main__':
  raise SystemExit(main())
