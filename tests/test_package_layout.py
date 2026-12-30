import json
import sqlite3
from collections import Counter

import pytest

import xmdm
from xmdm import (
  Material,
  available_materials,
  load_catalog,
  load_index,
  load_record,
  validate_record_data,
)
from xmdm.db import VENDOR, VENDOR_DATABASE, VENDOR_SOURCE, _store

needs_source = pytest.mark.skipif(
  not VENDOR_SOURCE.is_dir(), reason='vendor JSON source is not installed',
)


def test_public_material_alias_and_vendor_database():
  assert Material is Material
  assert 'a-Si' not in available_materials()
  assert 'Si' in available_materials()
  assert VENDOR_DATABASE.name == 'vendor.sqlite' and VENDOR_DATABASE.is_file()
  assert _store.SCHEMA_VERSION == xmdm.__schema_version__

  material = Material.from_db('optics/Si/a-Si-H', verbose=False)
  assert material.name == 'silicon'
  assert material.f.size > 0


def test_all_vendor_records_load_and_validate():
  catalog = load_catalog()
  assert len(catalog) == 277
  for material_id, entry in catalog.items():
    for reference in entry['records']:
      assert reference['database'] == VENDOR
      record, _ = load_record(
        f'{reference["physics"]}/{material_id}/{reference["name"]}',
        reference['model'],
      )
      assert record['physics'] == reference['physics']
      validate_record_data(record)


@needs_source
def test_vendor_database_matches_its_json_source():
  assert _store.is_current(VENDOR_SOURCE, VENDOR_DATABASE)
  root, index = load_index(VENDOR_SOURCE)
  connection = sqlite3.connect(f'{VENDOR_DATABASE.as_uri()}?mode=ro', uri=True)
  try:
    payloads = dict(connection.execute('SELECT id, payload FROM records'))
    materials = [row[0] for row in connection.execute(
      'SELECT id FROM materials ORDER BY position',
    )]
  finally:
    connection.close()
  assert materials == list(index['materials'])
  catalog = load_catalog()
  for material_id, entry in index['materials'].items():
    vendor_entry = catalog[material_id]
    assert vendor_entry['name'] == entry['name']
    assert vendor_entry['aliases'] == entry.get('aliases', [])
    assert [
      {k: v for k, v in reference.items() if k != 'database'}
      for reference in vendor_entry['records']
    ] == [
      {k: v for k, v in reference.items() if k != 'path'}
      for reference in entry['records']
    ]
    for reference in entry['records']:
      source = json.loads((root / reference['path']).read_text(encoding='utf-8'))
      assert json.loads(payloads.pop(reference['id'])) == source
  assert not payloads


@needs_source
def test_vendor_source_files_have_matching_physics():
  for path in VENDOR_SOURCE.glob('*/*/*.json'):
    record = json.loads(path.read_text(encoding='utf-8'))
    assert record['physics'] == path.parent.parent.name, str(path)
    if record['model'] != 'reference_value':
      expected = 'nlo' if record['data'].get('type') == 'n2' else 'optics'
      assert record['physics'] == expected, str(path)


def test_ambiguous_physics_selector_accepts_model_or_uuid():
  with pytest.raises(ValueError, match='ambiguous'):
    load_record('optics/Ag/Rakic')
  record, _ = load_record('optics/Ag/Rakic', 'lorentz')
  assert load_record(record['id'])[0] == record


@needs_source
def test_refractiveindex_records_have_trimmed_metadata():
  root, index = load_index(VENDOR_SOURCE)
  checked = 0
  for material in index['materials'].values():
    for reference in material['records']:
      record = json.loads((root / reference['path']).read_text(encoding='utf-8'))
      metadata = record['metadata']
      if 'downloaded from refractiveindex.info' not in metadata.get('source', ''):
        continue
      assert not {
        'refractiveindex_entry_type', 'database', 'source_reference',
      }.intersection(metadata)
      assert not any(key.startswith('database_') for key in metadata)
      assert not any(key.startswith('database_') for key in reference)
      assert 'legacy_path' not in metadata
      checked += 1
  assert checked == 1384


@needs_source
def test_vendor_catalog_has_consistent_provenance_and_no_orphan_files():
  records, problems = _store.check_database(VENDOR_SOURCE)
  assert problems == []
  counts = Counter()
  for _, reference, record in records:
    metadata = record['metadata']
    source = metadata.get('source', '')
    assert reference.get('source', '') == source
    counts[record['physics']] += 1
    if 'downloaded from Lumerical' in source:
      counts['lumerical'] += 1
      assert 'refractive' not in json.dumps(metadata).lower()
    if 'measured at POSTECH' in source:
      counts['postech'] += 1
      assert 'Measured by' in source
      assert 'refractive' not in json.dumps(metadata).lower()
      assert 'Lumerical' not in source
    assert not source.startswith('Model, not measured')
  assert len(records) == 1501
  assert counts == {
    'optics': 1266, 'nlo': 223, 'thermal': 8, 'mechanical': 4,
    'lumerical': 62, 'postech': 5,
  }


def test_reference_values_require_their_declared_units_and_components():
  record, _ = load_record('nlo/LiNbO3/Weis-Pockels-clamped')
  assert record['data']['value']['r33'] == 30.8
  record['data']['value']['r39'] = 1
  with pytest.raises(ValueError, match='tensor component'):
    validate_record_data(record)
  record, _ = load_record('thermal/Si/Ioffe-Thermal-conductivity')
  assert record['data']['value'] == 130
  record['data']['unit'] = 'W/(cm K)'
  with pytest.raises(ValueError, match='requires physics'):
    validate_record_data(record)


def test_pic_coefficients_preserve_representation_and_crystal_basis():
  algaas, _ = load_record('nlo/AlGaAs/Carletti-Al018-SHG-1550')
  assert algaas['data']['value'] == {'d14': 100}
  assert algaas['metadata']['conditions']['al_mole_fraction'] == 0.18
  assert algaas['metadata']['conditions']['axes']['x'] == '[100]'
  algaas['data']['value'] = {'d46': 100}
  with pytest.raises(ValueError, match='invalid tensor component'):
    validate_record_data(algaas)

  aln, _ = load_record('nlo/AlN/Pernice-SHG-1550')
  assert aln['data'] == {
    'property': 'second_order_susceptibility', 'unit': 'pm/V', 'value': 4.7,
  }
  ln, _ = load_record('nlo/LiNbO3/Shams-Ansari-TFLN-1550-TM')
  assert ln['data']['value'] == 1.74e-19
  assert ln['metadata']['conditions']['optical_axis'] == 'extraordinary'


def test_upstream_records_replace_legacy_equivalent_formats():
  silver, _ = load_record('Ag/Johnson', 'tabulated')
  assert silver['data']['unit'] == 'um'
  assert silver['data']['type'] == 'nk'
  assert silver['data']['f'][0] == 0.1879
  assert silver['data']['re'][0] == 1.07
  assert silver['data']['im'][0] == 1.212

  for selector, model in [
    ('CdSe/Bond-o', 'tabulated'),
    ('CdS/Ninomiya-e', 'tabulated'),
    ('GaN/Kawashima', 'tabulated'),
    ('ZnO/Bond-o', 'rii_formula'),
    ('Si3N4/Luke', 'rii_formula'),
    ('Si/Pierce', 'tabulated'),
    ('PDMS/Zhang-10-1', 'tabulated'),
  ]:
    record, _ = load_record(selector, model)
    assert 'downloaded from refractiveindex.info' in record['metadata']['source']
    assert 'legacy_path' not in record['metadata']


def test_vendor_database_has_no_custom_model_records():
  assert 'ColorFilter' not in available_materials()
