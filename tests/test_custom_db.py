import json
import shutil
from pathlib import Path

import numpy as np
import pytest

from xmdm import (
  Cauchy,
  Drude,
  Material,
  available_materials,
  available_model_materials,
  available_records,
  load_catalog,
  load_index,
  load_physics_catalog,
  load_record,
  validate_record_data,
  verify_database,
)
from xmdm.cli import main as cli
from xmdm.db import VENDOR, overridden_records


CUSTOM_DB = Path(__file__).resolve().parent / 'custom-db'
SILVER_JOHNSON = '8d9ba5e4-0a4f-4a0c-9d61-6f3b1b2cb8a1'


def _write_record(root:Path, material_id:str, record:dict, entry:dict) -> None:
  index_path = root / 'index.json'
  index = json.loads(index_path.read_text(encoding='utf-8'))
  material = index['materials'].setdefault(material_id, {**entry, 'records': []})
  path = f'{material_id}/{record["id"]}.json'
  material['records'].append({
    'id': record['id'], 'physics': record['physics'], 'model': record['model'],
    'name': record['name'], 'path': path,
  })
  (root / material_id).mkdir(exist_ok=True)
  (root / path).write_text(json.dumps(record), encoding='utf-8')
  index_path.write_text(json.dumps(index), encoding='utf-8')


def _tabulated(record_id:str, name:str, values:list[float]) -> dict:
  return {
    'schema_version': '1', 'physics': 'optics', 'model': 'tabulated',
    'name': name, 'id': record_id,
    'data': {
      'unit': 'nm', 'type': 'n', 'f': [400, 800],
      're': values, 'im': [0.0, 0.0],
    },
    'metadata': {'source': 'Custom test measurement'},
  }


@pytest.fixture
def empty_db(tmp_path:Path) -> Path:
  assert cli(['init', '--legacy', str(tmp_path / 'db')]) == 0
  return tmp_path / 'db'


def test_custom_database_catalog_and_model_availability():
  root, index = load_index(CUSTOM_DB)
  assert root == CUSTOM_DB
  assert index['schema_version'] == '1'
  assert available_materials(CUSTOM_DB, vendor=False) == ['ColorFilter', 'Example']
  assert available_model_materials(
    'tabulated', CUSTOM_DB, vendor=False,
  ) == ['ColorFilter', 'Example']
  assert available_model_materials('cauchy', CUSTOM_DB, vendor=False) == ['Example']
  assert available_records('Example', 'drude', db=CUSTOM_DB) == []
  assert Material.avail('Example', db=CUSTOM_DB) == ['linear']
  assert Material.avail('CF', db=CUSTOM_DB) == [
    'Model-Blue', 'Model-Green', 'Model-Red',
  ]
  assert Cauchy.avail('Example', db=CUSTOM_DB) == ['cauchy']
  assert Material.avail('missing', db=CUSTOM_DB) == []


def test_custom_database_adds_to_the_vendor_database():
  merged = available_materials(db=CUSTOM_DB)
  assert set(merged) == set(available_materials()) | {'ColorFilter', 'Example'}
  assert set(Material.avail(db=CUSTOM_DB)) == set(Material.avail()) | {
    'ColorFilter', 'Example',
  }
  assert Drude.avail(db=CUSTOM_DB) == Drude.avail()
  assert Material.avail('Ag', db=CUSTOM_DB) == Material.avail('Ag')
  catalog = load_catalog(CUSTOM_DB)
  assert {r['database'] for r in catalog['Example']['records']} == {str(CUSTOM_DB)}
  assert {r['database'] for r in catalog['Ag']['records']} == {VENDOR}


@pytest.mark.parametrize('selector', [
  'Example/linear',
  'example/LINEAR',
  'demo/linear',
  'Synthetic optical material/linear',
])
def test_import_custom_tabulated_data(selector):
  material = Material.from_db(selector, db=CUSTOM_DB, verbose=False)

  assert material.name == 'Synthetic optical material'
  assert material.unit == 'nm'
  assert material.kind == 'n'
  np.testing.assert_allclose(material.f, [400, 500, 600, 700])
  np.testing.assert_allclose(
    material.complex, [2 + 0.1j, 3 + 0.2j, 4 + 0.3j, 5 + 0.4j],
    rtol=1e-6,
  )
  assert Material.avail('DEMO', db=CUSTOM_DB) == ['linear']
  assert available_records('demo', 'cauchy', db=CUSTOM_DB) == ['cauchy']


@pytest.mark.parametrize('interpolation', ['linear', 'cubic'])
def test_interpolate_custom_data_and_convert_to_permittivity(interpolation):
  material = Material.from_db('Example/linear', db=CUSTOM_DB, verbose=False)
  wavelengths = np.array([450.0, 550.0, 650.0])
  expected = np.array([2.5 + 0.15j, 3.5 + 0.25j, 4.5 + 0.35j])

  np.testing.assert_allclose(
    material.interp(wavelengths, unit='nm', kind='n', interp=interpolation),
    expected, rtol=1e-6,
  )
  np.testing.assert_allclose(
    material.eps(wavelengths, unit='nm', interp=interpolation),
    expected**2, rtol=1e-6,
  )


def test_import_custom_data_with_unit_and_property_conversion():
  material = Material.from_db(
    'Example/linear', db=str(CUSTOM_DB), unit='THz', kind='e', verbose=False,
  )
  indices = np.array([5 + 0.4j, 4 + 0.3j, 3 + 0.2j, 2 + 0.1j])

  assert material.unit == 'THz'
  assert material.kind == 'e'
  np.testing.assert_allclose(
    material.f, 299_792.458 / np.array([700, 600, 500, 400]), rtol=1e-6,
  )
  np.testing.assert_allclose(material.complex, indices**2, rtol=1e-6)


def test_import_custom_cauchy_model():
  model = Cauchy.from_db('demo/cauchy', db=CUSTOM_DB)
  wavelengths_um = np.array([0.5, 1.0])
  expected = 1.5 + 0.01 / wavelengths_um**2 + 0.001 / wavelengths_um**4

  assert model.unit == 'um'
  np.testing.assert_allclose(model.n(wavelengths_um, unit='um'), expected)
  np.testing.assert_allclose(model.eps(wavelengths_um * 1000, unit='nm'), expected**2)


def test_custom_records_preserve_physics_and_validate():
  _, index = load_index(CUSTOM_DB)
  for reference in index['materials']['Example']['records']:
    record, name = load_record(
      f'Example/{reference["name"]}', reference['model'], db=CUSTOM_DB,
    )
    assert name == 'Synthetic optical material'
    assert record['id'] == reference['id']
    assert record['physics'] == reference['physics'] == 'optics'
    assert record['metadata']['source'].startswith('Synthetic test')
    validate_record_data(record)


def test_color_filter_model_records_are_band_filters():
  wavelengths = np.array([450.0, 540.0, 620.0])
  thickness = 1e3  # nm, the records' reference thickness
  expected = {
    'Model-Red': [False, False, True],
    'Model-Green': [False, True, False],
    'Model-Blue': [True, False, False],
  }
  for name, passband in expected.items():
    record, _ = load_record(f'ColorFilter/{name}', 'tabulated', CUSTOM_DB)
    assert record['metadata']['source'].startswith('Model, not measured')
    material = Material.from_db(f'ColorFilter/{name}', db=CUSTOM_DB, verbose=False)
    n = np.asarray(material.n(wavelengths, unit='nm'))
    transmittance = np.exp(-4 * np.pi * n.imag * thickness / wavelengths)
    np.testing.assert_array_less(1.25, n.real)
    assert np.all((transmittance > 0.8) == np.array(passband))
    assert np.all(transmittance[~np.array(passband)] < 0.2)


@pytest.mark.parametrize(('selector', 'model'), [
  ('missing/linear', Material),
  ('Example/missing', Material),
  ('Example/cauchy', Material),
  ('Example/linear', Cauchy),
  ('ColorFilter/Model-Red', Material),
])
def test_missing_records_are_not_found(selector, model):
  db = None if selector.startswith('ColorFilter') else CUSTOM_DB
  with pytest.raises(ValueError, match='not found'):
    model.from_db(selector, db=db)


def test_records_missing_from_a_custom_database_fall_back_to_vendor():
  record, name = load_record('Ag/Johnson', 'tabulated', CUSTOM_DB)
  assert name == 'silver'
  assert record == load_record('Ag/Johnson', 'tabulated')[0]
  material = Material.from_db('Ag/Johnson', db=CUSTOM_DB, verbose=False)
  assert material.f.size == Material.from_db('Ag/Johnson', verbose=False).f.size
  with pytest.raises(ValueError, match='not found'):
    load_record('Ag/Johnson', 'tabulated', CUSTOM_DB, vendor=False)


def test_custom_records_override_vendor_records(empty_db:Path):
  vendor_johnson, _ = load_record('Ag/Johnson', 'tabulated')
  _write_record(
    empty_db, 'Ag', _tabulated(SILVER_JOHNSON, 'Johnson', [1.0, 2.0]),
    {'name': 'my silver'},
  )
  record, name = load_record('silver/johnson', 'tabulated', empty_db)
  assert record['id'] == SILVER_JOHNSON
  assert name == 'my silver'
  assert load_record('Ag/Johnson', 'tabulated')[0] == vendor_johnson
  assert available_records('Ag', 'tabulated', empty_db) == (
    available_records('Ag', 'tabulated')
  )
  hidden = overridden_records(empty_db)
  assert [(item['material_id'], item['id'], item['database']) for item in hidden] == [
    ('Ag', vendor_johnson['id'], VENDOR),
  ]
  report = verify_database(empty_db)
  assert report['valid']
  assert report['overrides'] == [
    {'record': 'Ag/Johnson', 'model': 'tabulated', 'database': VENDOR},
  ]


def test_custom_record_with_a_vendor_uuid_hides_the_vendor_record(empty_db:Path):
  vendor_johnson, _ = load_record('Ag/Johnson', 'tabulated')
  _write_record(
    empty_db, 'Ag', _tabulated(vendor_johnson['id'], 'Remeasured', [1.0, 2.0]),
    {'name': 'silver'},
  )
  assert 'Johnson' not in available_records('Ag', 'tabulated', empty_db)
  assert 'Remeasured' in available_records('Ag', 'tabulated', empty_db)
  with pytest.raises(ValueError, match='not found'):
    load_record('Ag/Johnson', 'tabulated', empty_db)


def test_custom_material_names_take_priority_over_vendor_aliases(empty_db:Path):
  _write_record(
    empty_db, 'MySilver', _tabulated(SILVER_JOHNSON, 'Johnson', [1.0, 2.0]),
    {'name': 'custom silver', 'aliases': ['silver']},
  )
  record, name = load_record('silver/Johnson', 'tabulated', empty_db)
  assert (record['id'], name) == (SILVER_JOHNSON, 'custom silver')
  assert load_record('Ag/Johnson', 'tabulated', empty_db)[1] == 'silver'


def test_earlier_custom_databases_take_priority(tmp_path:Path):
  first, second = tmp_path / 'first', tmp_path / 'second'
  for root, value in ((first, 1.0), (second, 2.0)):
    assert cli(['init', '--legacy', str(root)]) == 0
    _write_record(
      root, 'Glass', _tabulated(
        f'00000000-0000-4000-8000-00000000000{int(value)}', 'test', [value, value],
      ),
      {'name': 'glass'},
    )
  record, _ = load_record('Glass/test', 'tabulated', [first, second])
  assert record['data']['re'] == [1.0, 1.0]
  record, _ = load_record('Glass/test', 'tabulated', [second, first])
  assert record['data']['re'] == [2.0, 2.0]
  material = Material.from_db('Glass/test', db=[second, first], verbose=False)
  np.testing.assert_allclose(material.re, [2.0, 2.0])


def test_invalid_custom_records_do_not_fall_back(empty_db:Path):
  _write_record(
    empty_db, 'Ag', _tabulated(SILVER_JOHNSON, 'Johnson', [1.0, 2.0]),
    {'name': 'silver'},
  )
  record_path = empty_db / 'Ag' / f'{SILVER_JOHNSON}.json'
  record_path.write_text('{"broken": ', encoding='utf-8')
  with pytest.raises(ValueError, match='invalid JSON'):
    load_record('Ag/Johnson', 'tabulated', empty_db)
  report = verify_database(empty_db, vendor=False)
  assert not report['valid']
  assert 'invalid JSON' in report['errors'][0]['error']


def test_missing_custom_database_is_an_error(tmp_path:Path):
  with pytest.raises(ValueError, match='does not exist'):
    load_record('Ag/Johnson', 'tabulated', tmp_path / 'missing')
  with pytest.raises(ValueError, match='no database selected'):
    available_materials(vendor=False)


def test_verify_reports_format_problems(tmp_path:Path):
  database = tmp_path / 'db'
  shutil.copytree(CUSTOM_DB, database)
  (database / 'Example' / 'stray.json').write_text('{}', encoding='utf-8')
  report = verify_database(database, vendor=False)
  assert not report['valid']
  assert report['checked'] == 5
  assert ['not in the index' in error['error'] for error in report['errors']] == [True]


def test_cli_init_and_verify(tmp_path:Path, capsys):
  assert cli(['verify', '--db', str(CUSTOM_DB), '--no-vendor']) == 0
  assert '5 records checked: valid' in capsys.readouterr().out
  database = tmp_path / 'db'
  assert cli(['init', str(database)]) == 0
  assert json.loads((database / 'index.json').read_text(encoding='utf-8')) == {
    'schema_version': '2', 'materials': {}, 'physics': {},
  }
  assert cli(['init', str(database)]) == 2
  assert 'non-empty' in capsys.readouterr().err
  (database / 'stray').mkdir()
  (database / 'stray' / 'x.json').write_text('{}', encoding='utf-8')
  assert cli(['verify', '--db', str(database), '--no-vendor', '--json']) == 1
  report = json.loads(capsys.readouterr().out)
  assert report['valid'] is False
  assert cli(['verify', '--no-vendor']) == 2


def test_migrate_custom_database(tmp_path:Path):
  destination = tmp_path / 'v2'
  assert cli(['migrate', str(CUSTOM_DB), str(destination)]) == 0
  root, index = load_index(destination, raw=True)
  assert index['schema_version'] == '2'
  assert 'records' not in index['materials']['Example']
  assert verify_database(destination, vendor=False)['checked'] == 5
  assert verify_database(destination, vendor=False)['valid']
  group = load_physics_catalog(destination, vendor=False)['optics']
  for material_id, entry in group.items():
    for reference in entry['records']:
      assert reference['path'] == f'optics/{material_id}/{reference["id"]}.json'
      assert (root / reference['path']).is_file()
      assert load_record(reference['id'], db=destination, vendor=False) == load_record(
        f'{material_id}/{reference["name"]}', reference['model'], CUSTOM_DB, vendor=False,
      )
  assert cli(['migrate', str(CUSTOM_DB), str(destination)]) == 2


def test_physics_is_part_of_lookup_and_override_identity(empty_db:Path, tmp_path:Path):
  optics = _tabulated(SILVER_JOHNSON, 'Test', [1.0, 2.0])
  nonlinear = _tabulated('1d9ba5e4-0a4f-4a0c-9d61-6f3b1b2cb8a1', 'Test', [3.0, 4.0])
  nonlinear['physics'] = 'nlo'
  nonlinear['data']['type'] = 'n2'
  _write_record(empty_db, 'Glass', optics, {'name': 'glass', 'aliases': ['glass alias']})
  _write_record(empty_db, 'Glass', nonlinear, {'name': 'glass'})
  destination = tmp_path / 'v2'
  assert cli(['migrate', str(empty_db), str(destination)]) == 0
  assert verify_database(destination, vendor=False)['valid']
  assert available_records('glass alias', db=destination, physics='nlo') == ['Test']
  assert load_record('nlo/glass alias/Test', db=destination)[0] == nonlinear
  assert load_record('optics/Glass/Test', db=destination)[0] == optics
  linear = Material.from_db('Glass/Test', db=destination, verbose=False)
  kerr = Material.from_db('Glass/Test', db=destination, physics='nlo', verbose=False)
  assert linear.kind == 'n'
  assert kerr.kind == 'n2'
  assert Material.from_db('nlo/Glass/Test', db=destination, verbose=False).kind == 'n2'
  assert Material.from_db(nonlinear['id'], db=destination, verbose=False).kind == 'n2'
  with pytest.raises(ValueError, match='ambiguous'):
    load_record('Glass/Test', 'tabulated', destination)

  override = tmp_path / 'override'
  assert cli(['init', '--legacy', str(override)]) == 0
  optics['data']['re'] = [5.0, 6.0]
  _write_record(override, 'Glass', optics, {'name': 'glass'})
  assert load_record('optics/Glass/Test', db=[override, destination])[0] == optics
  assert load_record('nlo/Glass/Test', db=[override, destination])[0] == nonlinear
  optics['physics'] = 'nlo'
  _write_record(override, 'Other', optics, {'name': 'other'})
  # Keep each database valid on its own and trigger the conflict across sources.
  (override / 'Glass' / f'{optics["id"]}.json').unlink()
  index_path = override / 'index.json'
  index = json.loads(index_path.read_text(encoding='utf-8'))
  del index['materials']['Glass']
  index_path.write_text(json.dumps(index), encoding='utf-8')
  report = verify_database([override, destination], vendor=False)
  assert 'shared across physics' in report['errors'][0]['error']
