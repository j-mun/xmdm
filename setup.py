"""Build hook: pack the vendor JSON database into SQLite before packaging."""

import importlib.util
from pathlib import Path

from setuptools import setup
from setuptools.command.build_py import build_py

_STORE = Path(__file__).resolve().parent / 'src' / 'xmdm' / 'db' / '_store.py'


def _load_store():
  # Loaded by path: importing xmdm would need JAX, which the isolated build
  # environment does not have.
  spec = importlib.util.spec_from_file_location('_xmdm_store', _STORE)
  module = importlib.util.module_from_spec(spec)
  spec.loader.exec_module(module)
  return module


class BuildPy(build_py):
  '''Build ``xmdm/db/vendor.sqlite`` from ``xmdm/db/_data`` first.'''

  def run(c):
    store = _load_store()
    if not (store.VENDOR_SOURCE / 'index.json').is_file():
      raise RuntimeError(
        f'vendor JSON source is missing: {store.VENDOR_SOURCE}; build from a '
        'git checkout or an sdist that includes src/xmdm/db/_data',
      )
    if not store.is_current(store.VENDOR_SOURCE, store.VENDOR_DATABASE):
      summary = store.build_vendor(store.VENDOR_SOURCE, store.VENDOR_DATABASE)
      print(
        f'built {store.VENDOR_DATABASE}: {summary["records"]} records, '
        f'{summary["materials"]} materials',
      )
    super().run()


setup(cmdclass={'build_py': BuildPy})
