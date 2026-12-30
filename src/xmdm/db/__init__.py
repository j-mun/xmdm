"""Read-only lookup and validation helpers for material databases."""

from .database import (
  VENDOR,
  AmbiguousMaterial,
  DatabasePaths,
  MaterialNotFound,
  available_materials,
  available_model_materials,
  available_records,
  database_paths,
  load_catalog,
  load_index,
  load_physics_catalog,
  load_record,
  overridden_records,
  resolve_material,
  tabulated_arrays,
)
from .paths import VENDOR_DATABASE, VENDOR_SOURCE
from .validation import numeric_parameter, validate_record_data
from .verify import verify_database

__all__ = [
  'VENDOR',
  'VENDOR_DATABASE',
  'VENDOR_SOURCE',
  'AmbiguousMaterial',
  'DatabasePaths',
  'MaterialNotFound',
  'available_materials',
  'available_model_materials',
  'available_records',
  'database_paths',
  'load_catalog',
  'load_index',
  'load_physics_catalog',
  'load_record',
  'numeric_parameter',
  'overridden_records',
  'resolve_material',
  'tabulated_arrays',
  'validate_record_data',
  'verify_database',
]
