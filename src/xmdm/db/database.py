"""Look up material records in the vendor database and custom JSON databases.

The vendor database is a read-only SQLite file shipped with xmdm. Custom
databases are JSON directories selected with ``db=``. They are
searched first, in the order given, and the vendor database is the fallback:
a custom record replaces a vendor record with the same physics, material, model, and
name (or the same UUID). Only a record that is not found falls back; a missing
or invalid custom database is an error.
"""

from __future__ import annotations

import json
import math
import os
import sqlite3
from uuid import UUID
from pathlib import Path
from typing import Any, Callable, Literal, Sequence

from . import _store
from ._store import normalized as _normalized
from .paths import VENDOR_DATABASE, VENDOR_SOURCE

DatabasePaths = str | os.PathLike[str] | Sequence[str | os.PathLike[str]] | None
VENDOR = 'vendor'
OpticalPhysics = Literal['optics', 'nlo']


class MaterialNotFound(ValueError):
  '''No material matches a catalog lookup.'''


class AmbiguousMaterial(ValueError):
  '''Multiple materials match a catalog lookup.'''


class _JSONSource:
  '''A custom JSON database directory in either supported index format.'''

  def __init__(c, root:Path, key:tuple):
    c.root = root
    c.key = key
    c.label = str(root)
    c.materials = _store.index_materials(_store.read_index(root))

  def read(c, material_id:str, reference:dict[str, Any], label:str) -> dict:
    path = _store.record_path(c.root, reference, label)
    record = _store.read_json(path)
    _store.check_record(record, reference, material_id, label, path)
    return record


class _VendorSource:
  '''The read-only vendor SQLite database.'''

  label = VENDOR

  def __init__(c, path:Path, key:tuple):
    c.path = path
    c.key = key
    c.materials: dict[str, dict[str, Any]] = {}
    connection = c._connect()
    try:
      meta = dict(connection.execute('SELECT key, value FROM meta'))
      if meta.get('format') != _store.VENDOR_FORMAT:
        raise ValueError(f'unsupported vendor database format: {str(path)!r}')
      for material_id, entry in connection.execute(
        'SELECT id, entry FROM materials ORDER BY position',
      ):
        c.materials[material_id] = {**json.loads(entry), 'records': []}
      for material_id, reference in connection.execute(
        'SELECT material_id, reference FROM records ORDER BY position',
      ):
        c.materials[material_id]['records'].append(json.loads(reference))
    except sqlite3.DatabaseError as error:
      raise ValueError(f'invalid vendor database: {str(path)!r}') from error
    finally:
      connection.close()

  def _connect(c) -> sqlite3.Connection:
    return sqlite3.connect(f'{c.path.as_uri()}?mode=ro', uri=True)

  def read(c, material_id:str, reference:dict[str, Any], label:str) -> dict:
    connection = c._connect()
    try:
      row = connection.execute(
        'SELECT payload FROM records WHERE id = ?', (reference['id'],),
      ).fetchone()
    finally:
      connection.close()
    if row is None:
      raise ValueError(f'vendor record {label!r} is missing its payload')
    record = json.loads(row[0])
    _store.check_record(record, reference, material_id, label)
    return record


_Source = _JSONSource | _VendorSource


class _Catalog:
  '''Materials of several sources merged in priority order.'''

  def __init__(c, sources:list[_Source]):
    c.sources = sources
    c.entries: dict[str, dict[str, Any]] = {}
    c.overrides: list[tuple[str, dict[str, Any]]] = []
    material_ids: dict[str, str] = {}
    c.by_id: dict[UUID, tuple[_Source, str, dict[str, Any], str]] = {}
    uuid_physics: dict[UUID, str] = {}
    selectors: set[tuple[str, str, str, str]] = set()
    for rank, source in enumerate(sources):
      for material_id, entry in source.materials.items():
        key = _normalized(material_id)
        if key not in material_ids:
          material_ids[key] = material_id
          c.entries[material_id] = {
            **{k: v for k, v in entry.items() if k != 'records'},
            'aliases': list(entry.get('aliases', [])),
            'records': [],
            'rank': rank,
          }
        merged = c.entries[material_ids[key]]
        for alias in entry.get('aliases', []):
          if alias not in merged['aliases']:
            merged['aliases'].append(alias)
        for reference in entry['records']:
          physics = reference.get('physics', 'optics')
          selector = (
            physics, key, reference['model'], _normalized(reference['name']),
          )
          record_id = UUID(reference['id'])
          if uuid_physics.setdefault(record_id, physics) != physics:
            raise ValueError(f'record UUID {str(record_id)!r} is shared across physics')
          if record_id in c.by_id or selector in selectors:
            c.overrides.append((material_ids[key], {
              **reference, 'database': source.label,
            }))
            continue
          c.by_id[record_id] = (source, material_id, reference, material_ids[key])
          selectors.add(selector)
          merged['records'].append((source, material_id, reference))
    c._lookup: dict[str, list[str]] = {}
    for material_id, entry in c.entries.items():
      names = {material_id, entry['name'], *entry['aliases']}
      for name in {_normalized(name) for name in names if isinstance(name, str)}:
        c._lookup.setdefault(name, []).append(material_id)

  def resolve(c, query:str, physics:str | None=None) -> tuple[str, dict[str, Any]]:
    '''Find a material by ID, name, or alias; higher-priority sources win.'''
    matches = c._lookup.get(_normalized(query), [])
    if physics is not None:
      matches = [
        material_id for material_id in matches
        if any(
          _matches(reference, physics)
          for *_, reference in c.entries[material_id]['records']
        )
      ]
    if not matches:
      raise MaterialNotFound(f'material {query!r} not found in database')
    best = min(c.entries[material_id]['rank'] for material_id in matches)
    matches = [m for m in matches if c.entries[m]['rank'] == best]
    if len(matches) > 1:
      raise AmbiguousMaterial(f'material name {query!r} is ambiguous in database')
    return matches[0], c.entries[matches[0]]

  def materials(c, physics:str | None=None) -> dict[str, dict[str, Any]]:
    '''Index-shaped copy; each record reference names its ``database``.'''
    materials = {}
    for material_id, entry in c.entries.items():
      records = [
        {**reference, 'database': source.label}
        for source, _, reference in entry['records']
        if _matches(reference, physics)
      ]
      if physics is not None and not records:
        continue
      materials[material_id] = {
        **{k: v for k, v in entry.items() if k not in ('records', 'rank')},
        'aliases': list(entry['aliases']),
        'records': records,
      }
    return materials


def _matches(
    reference:dict[str, Any], physics:str | None, model:str | None=None,
) -> bool:
  return (
    (physics is None or reference.get('physics', 'optics') == physics)
    and (model is None or reference['model'] == model)
  )


_SOURCES: dict[tuple, _Source] = {}
_CATALOGS: dict[tuple, _Catalog] = {}
_VENDOR_CURRENT: dict[tuple, bool] = {}
_CACHE_SIZE = 16


def _file_key(path:Path) -> tuple:
  stat = path.stat()
  return (str(path), stat.st_mtime_ns, stat.st_size)


def _cached(cache:dict, key:tuple, factory:Callable[[], Any]) -> Any:
  if key not in cache:
    if len(cache) >= _CACHE_SIZE:
      cache.pop(next(iter(cache)))
    cache[key] = factory()
  return cache[key]


def _json_source(db:str | os.PathLike[str]) -> _JSONSource:
  root = Path(db).expanduser().resolve()
  index_path = root / 'index.json'
  if not index_path.is_file():
    _store.read_index(root)
  key = ('json', *_file_key(index_path))
  return _cached(_SOURCES, key, lambda: _JSONSource(root, key))


def _vendor_source() -> _VendorSource:
  if VENDOR_SOURCE.is_dir():
    # Source checkout: the vendor database must match its JSON source.
    hint = (
      'run ./build.sh in the xmdm checkout to rebuild it from '
      f'{str(VENDOR_SOURCE)!r}'
    )
    if not VENDOR_DATABASE.is_file():
      raise ValueError(f'vendor database has not been built; {hint}')
    key = ('vendor', *_file_key(VENDOR_DATABASE))
    current = _cached(
      _VENDOR_CURRENT, key,
      lambda: _store.is_current(VENDOR_SOURCE, VENDOR_DATABASE),
    )
    if not current:
      del _VENDOR_CURRENT[key]
      raise ValueError(f'vendor database is out of date; {hint}')
  elif not VENDOR_DATABASE.is_file():
    raise ValueError(
      f'vendor database does not exist: {str(VENDOR_DATABASE)!r}; '
      'reinstall xmdm',
    )
  key = ('vendor', *_file_key(VENDOR_DATABASE))
  return _cached(_SOURCES, key, lambda: _VendorSource(VENDOR_DATABASE, key))


def database_paths(db:DatabasePaths) -> list[Path]:
  '''Normalize a ``db`` argument to a list of custom database directories.'''
  if db is None:
    return []
  if isinstance(db, (str, os.PathLike)):
    return [Path(db)]
  return [Path(path) for path in db]


def _catalog(db:DatabasePaths, vendor:bool) -> _Catalog:
  sources: list[_Source] = [_json_source(path) for path in database_paths(db)]
  if vendor:
    sources.append(_vendor_source())
  if not sources:
    raise ValueError('no database selected: give db= or keep vendor=True')
  key = tuple(source.key for source in sources)
  return _cached(_CATALOGS, key, lambda: _Catalog(sources))


def load_index(
    db:str | os.PathLike[str], *, raw:bool=False,
) -> tuple[Path, dict[str, Any]]:
  '''Read the index of one custom JSON database directory.

  Args:
    db: database directory containing ``index.json``.
    raw: return the on-disk index. By default, project references into each
      material's ``records`` list for both index versions.

  Returns:
    ``(root, index)``; the vendor database is not included.
  '''
  if db is None:
    raise ValueError(
      'load_index needs a JSON database directory; use load_catalog for the '
      'vendor database',
    )
  root = Path(db)
  index = _store.read_index(root)
  if not raw and index['schema_version'] == _store.INDEX_VERSION:
    index = {
      'schema_version': index['schema_version'],
      'materials': _store.index_materials(index),
    }
  return root, index


def load_catalog(
    db:DatabasePaths=None,
    *,
    vendor:bool=True,
    physics:str | None=None,
) -> dict[str, dict[str, Any]]:
  '''Materials of the custom databases and the vendor database, merged.

  Args:
    db: custom JSON database directory, or several in priority order.
    vendor: include the vendor database as the lowest-priority source.
    physics: select a single physics group, or include all groups.

  Returns:
    Material ID to entry with ``name``, ``aliases``, and ``records``; each
    record reference carries ``database``: ``'vendor'`` or the custom path.
  '''
  return _catalog(db, vendor).materials(physics)


def load_physics_catalog(
    db:DatabasePaths=None, *, vendor:bool=True,
) -> dict[str, dict[str, dict[str, Any]]]:
  '''Return the merged catalog grouped by physics, then by material ID.'''
  catalog = _catalog(db, vendor)
  groups = {
    reference.get('physics', 'optics')
    for entry in catalog.entries.values()
    for *_, reference in entry['records']
  }
  return {physics: catalog.materials(physics) for physics in sorted(groups)}


def overridden_records(db:DatabasePaths) -> list[dict[str, Any]]:
  '''Records hidden by higher-priority records with the same selector or UUID.

  Args:
    db: custom JSON database directory, or several in priority order.

  Returns:
    One reference per hidden record, with its ``material_id`` and the
    ``database`` it belongs to.
  '''
  return [
    {'material_id': material_id, **reference}
    for material_id, reference in _catalog(db, True).overrides
  ]


def resolve_material(
    query:str,
    db:DatabasePaths=None,
    *,
    vendor:bool=True,
    physics:str | None=None,
) -> str:
  '''Material ID for an ID, name, or alias; custom databases take priority.

  Raises:
    MaterialNotFound: nothing matches.
    AmbiguousMaterial: several materials of the same database match.
  '''
  return _catalog(db, vendor).resolve(query, physics)[0]


def available_materials(
    db:DatabasePaths=None,
    *,
    vendor:bool=True,
    physics:str | None=None,
) -> list[str]:
  '''List material IDs, optionally restricted to a physics group.'''
  catalog = _catalog(db, vendor)
  entries = catalog.entries if physics is None else catalog.materials(physics)
  return sorted(entries, key=str.casefold)


def available_model_materials(
    model:str,
    db:DatabasePaths=None,
    *,
    vendor:bool=True,
    physics:str | None=None,
) -> list[str]:
  '''List material IDs with records of a model and optional physics group.'''
  return sorted(
    (
      material_id
      for material_id, entry in _catalog(db, vendor).entries.items()
      if any(_matches(reference, physics, model) for *_, reference in entry['records'])
    ),
    key=str.casefold,
  )


def available_records(
    material:str,
    model:str | None=None,
    db:DatabasePaths=None,
    *,
    vendor:bool=True,
    physics:str | None=None,
) -> list[str]:
  '''List record names for a material, optionally filtered by model and physics.'''
  try:
    _, entry = _catalog(db, vendor).resolve(material, physics)
  except MaterialNotFound:
    return []
  names = {
    reference['name']
    for *_, reference in entry['records']
    if _matches(reference, physics, model)
  }
  return sorted(names, key=str.casefold)


def _list_model_entries(
    model:str, name:str | None, db:DatabasePaths, physics:OpticalPhysics, verbose:bool,
) -> list[str]:
  entries = (
    available_model_materials(model, db, physics=physics) if name is None
    else available_records(name, model, db, physics=physics)
  )
  if verbose and entries:
    print('\n'.join(entries))
  return entries


def load_record(
    query:str,
    model:str | None=None,
    db:DatabasePaths=None,
    *,
    vendor:bool=True,
    physics:str | None=None,
) -> tuple[dict[str, Any], str]:
  '''Load a record by physics, material and name, or by UUID.

  Args:
    query: ``physics/material/name``, a legacy ``material/name``, or a UUID.
    model: optional model filter, such as ``'tabulated'`` or ``'drude'``.
    db: custom JSON database directory, or several in priority order.
    vendor: fall back to the vendor database.
    physics: physics for unqualified material/name selectors. A qualified
      selector or UUID specifies its own physics.

  Returns:
    ``(record, material_name)``.
  '''
  catalog = _catalog(db, vendor)
  if '/' not in query:
    try:
      record_id = UUID(query)
    except ValueError as error:
      raise ValueError(
        'record selector must have the form physics/material/name, material/name, or UUID',
      ) from error
    match = catalog.by_id.get(record_id)
    if match is None or not _matches(match[2], None, model):
      raise ValueError(f'record UUID {query!r} not found in database')
    source, material_id, reference, canonical_id = match
    record = source.read(material_id, reference, query)
    return record, str(catalog.entries[canonical_id]['name'])

  parts = query.split('/', maxsplit=1)
  if parts[0] in _store.PHYSICS and '/' in parts[1]:
    physics, remainder = parts
    parts = remainder.split('/', maxsplit=1)
  if len(parts) != 2 or not all(parts):
    raise ValueError('record selector must be physics/material/name or material/name')
  material_query, name_query = parts
  _, entry = catalog.resolve(material_query, physics)
  matches = [
    (source, material_id, reference)
    for source, material_id, reference in entry['records']
    if _matches(reference, physics, model)
    and _normalized(reference['name']) == _normalized(name_query)
  ]
  if not matches:
    raise ValueError(f'record {query!r} not found in database')
  if len(matches) > 1:
    raise ValueError(f'record {query!r} is ambiguous; specify physics, model, or UUID')
  source, material_id, reference = matches[0]
  record = source.read(material_id, reference, query)
  return record, str(entry['name'])


def tabulated_arrays(
    record:dict[str, Any],
) -> tuple[list[float], list[float], list[float], str, str]:
  data = record['data']
  unit = data.get('unit')
  parm = data.get('type')
  if unit not in ('m', 'nm', 'um', 'Hz', 'GHz', 'THz', 'cm-1', 'eV'):
    raise ValueError(f'invalid tabulated unit in record {record["id"]!r}')
  if parm not in ('n', 'nk', 'e', 'eps', 'k', 'n2'):
    raise ValueError(f'invalid tabulated property type in record {record["id"]!r}')
  arrays: list[list[float]] = []
  for field in ('f', 're', 'im'):
    values = data.get(field)
    if not isinstance(values, list) or not values:
      raise ValueError(f'invalid tabulated {field!r} array in record {record["id"]!r}')
    try:
      if any(
        isinstance(value, bool) or not isinstance(value, (int, float))
        for value in values
      ):
        raise TypeError
      array = [float(value) for value in values]
    except (TypeError, ValueError) as error:
      raise ValueError(
        f'invalid tabulated {field!r} values in record {record["id"]!r}'
      ) from error
    if not all(map(math.isfinite, array)):
      raise ValueError(f'non-finite tabulated values in record {record["id"]!r}')
    arrays.append(array)
  if len({len(array) for array in arrays}) != 1:
    raise ValueError(f'tabulated array lengths differ in record {record["id"]!r}')
  return arrays[0], arrays[1], arrays[2], unit, parm


__all__ = [
  'AmbiguousMaterial',
  'DatabasePaths',
  'MaterialNotFound',
  'VENDOR',
  'available_materials',
  'available_model_materials',
  'available_records',
  'database_paths',
  'load_catalog',
  'load_index',
  'load_physics_catalog',
  'load_record',
  'overridden_records',
  'resolve_material',
  'tabulated_arrays',
]
