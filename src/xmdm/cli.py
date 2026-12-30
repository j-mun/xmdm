"""Developer command line for xmdm material databases."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any, Sequence

from . import __schema_version__, __version__


def _parser() -> argparse.ArgumentParser:
  parser = argparse.ArgumentParser(
    prog='xmdm', description='Check and create xmdm material databases.',
  )
  parser.add_argument('--version', action='version', version=f'xmdm {__version__}')
  commands = parser.add_subparsers(dest='command')

  verify = commands.add_parser(
    'verify',
    help='validate the vendor database and custom JSON databases',
    description=(
      'Validate custom JSON databases (format, identity, duplicates, '
      'unindexed files, model payloads) and the vendor database, and list '
      'vendor records that custom records override.'
    ),
  )
  verify.add_argument(
    '--db', action='append', metavar='DIR',
    help='custom JSON database; repeat for several, highest priority first',
  )
  verify.add_argument(
    '--no-vendor', dest='vendor', action='store_false',
    help='check only the custom databases',
  )
  verify.add_argument('--json', action='store_true', help='print a JSON report')

  init = commands.add_parser(
    'init', help='create an empty custom JSON database',
  )
  init.add_argument('directory', type=Path)
  init.add_argument('--legacy', action='store_true', help='create a v1 material-first index')

  migrate = commands.add_parser(
    'migrate', help='copy a v1 JSON database to a new physics-first directory',
  )
  migrate.add_argument('source', type=Path)
  migrate.add_argument('destination', type=Path)
  return parser


def _print_report(report:dict[str, Any]) -> None:
  for error in report['errors']:
    where = error['database']
    if 'record' in error:
      where += f': {error["record"]} ({error["model"]})'
    print(f'error: {where}: {error["error"]}')
  for item in report['overrides']:
    print(f'override: {item["record"]} ({item["model"]}) from {item["database"]}')
  status = 'valid' if report['valid'] else f'{len(report["errors"])} error(s)'
  print(f'{report["checked"]} records checked: {status}')


def _verify(args:argparse.Namespace) -> int:
  from .db import verify_database

  if not args.vendor and not args.db:
    raise ValueError('--no-vendor needs at least one --db')
  report = verify_database(args.db, vendor=args.vendor)
  if args.json:
    print(json.dumps(report, indent=2))
  else:
    _print_report(report)
  return 0 if report['valid'] else 1


def _init(args:argparse.Namespace) -> int:
  from .db._store import INDEX_VERSION

  root = args.directory
  if root.exists() and (not root.is_dir() or any(root.iterdir())):
    raise ValueError(f'refusing to initialize a non-empty path: {str(root)!r}')
  root.mkdir(parents=True, exist_ok=True)
  index = {'schema_version': __schema_version__, 'materials': {}}
  if not args.legacy:
    index.update(schema_version=INDEX_VERSION, physics={})
  (root / 'index.json').write_text(json.dumps(index, indent=2) + '\n', encoding='utf-8')
  print(f'initialized {root}')
  return 0


def main(argv:Sequence[str] | None=None) -> int:
  parser = _parser()
  args = parser.parse_args(argv)
  if args.command is None:
    parser.print_help()
    return 0
  try:
    if args.command == 'verify':
      return _verify(args)
    if args.command == 'migrate':
      from .db.migrate import migrate_database

      count = migrate_database(args.source, args.destination)
      print(f'migrated {count} records to {args.destination}')
      return 0
    return _init(args)
  except (OSError, ValueError) as error:
    print(f'xmdm: error: {error}', file=sys.stderr)
    return 2


if __name__ == '__main__':
  raise SystemExit(main())
