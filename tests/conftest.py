from xmdm.db import VENDOR_DATABASE, VENDOR_SOURCE, _store


def pytest_configure(config):
  # In a source checkout, rebuild the vendor database if its JSON changed.
  if VENDOR_SOURCE.is_dir() and not _store.is_current(VENDOR_SOURCE, VENDOR_DATABASE):
    _store.build_vendor(VENDOR_SOURCE, VENDOR_DATABASE)
