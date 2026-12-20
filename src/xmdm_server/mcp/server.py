"""MCP tool adapter over the shared XMDM database service."""

from __future__ import annotations

import json
import os
from contextvars import ContextVar
from typing import Any

from ..errors import AuthenticationRequired
from ..services import DatabaseService

HTTP_MCP_AUTHORIZATION: ContextVar[str | None] = ContextVar(
  'xmdm_http_mcp_authorization', default=None,
)

INSTRUCTIONS = '''\
XMDM material database: optical constants (physics="optics": complex
refractive index or permittivity models) and nonlinear coefficients
(physics="nlo": tabulated n2) of materials. Each record belongs to a material,
has a stable UUID (record_id) and immutable integer revisions, and can also be
selected by material_id + record_name + model.

Workflow: find materials with list_materials (or read xmdm://materials), find
their records with list_records(material_id=...) or get_material, then call
evaluate_record at the coordinates you need. Pass record_id and revision when
the result must be reproducible. resample_record returns a tabulated copy on a
new grid without storing it; validate_record checks a stored revision.

Units: m, nm, um, Hz, GHz, THz, cm-1, eV. Parameters: n (complex refractive
index), e (complex relative permittivity), k (extinction coefficient), n2
(nonlinear index; tabulated nlo records only). Find nonlinear records with
physics="nlo". List pages hold at most 1000 items; evaluation accepts at most
10000 coordinates.

Resources are path-style URIs without query strings: xmdm://materials and
xmdm://records (first 100 items), xmdm://materials/page/{limit}/{offset},
xmdm://records/page/{limit}/{offset}, xmdm://materials/{material_id},
xmdm://records/{record_id} (current revision) and
xmdm://records/{record_id}/revisions/{revision} (fixed revision); append /data,
/metadata or /provenance to either record URI for that part only. Use tools
for filtered search and numerical evaluation.

submit_record, when listed, stages a record for administrator review; it never
publishes directly. Never pass tokens as tool arguments.
'''


def create_server(
    service:DatabaseService | None=None,
    *,
    http_transport:bool=False,
    host:str='127.0.0.1',
):
  from mcp.server.fastmcp import FastMCP

  database = service if service is not None else DatabaseService()
  server_options: dict[str, Any] = {
    'streamable_http_path': '/',
    'stateless_http': True,
  }
  if http_transport:
    from mcp.server.transport_security import TransportSecuritySettings

    configured_hosts = [
      value.strip()
      for value in os.environ.get('XMDM_MCP_ALLOWED_HOSTS', '').split(',')
      if value.strip()
    ]
    configured_origins = [
      value.strip()
      for value in os.environ.get('XMDM_MCP_ALLOWED_ORIGINS', '').split(',')
      if value.strip()
    ]
    server_options.update({
      'host': host,
      'transport_security': TransportSecuritySettings(
        enable_dns_rebinding_protection=True,
        allowed_hosts=[
          '127.0.0.1:*', 'localhost:*', '[::1]:*', *configured_hosts,
        ],
        allowed_origins=[
          'http://127.0.0.1:*', 'http://localhost:*', 'http://[::1]:*',
          *configured_origins,
        ],
      ),
    })
  server = FastMCP(
    'xmdm-server', instructions=INSTRUCTIONS, **server_options,
  )
  server.tool(
    name='list_materials',
    description=(
      'Search materials by name, ID or alias (query) and page through them '
      '(limit 1-1000, default 100; offset). physics (optics or nlo) and model '
      'keep only materials with a current record of that kind. Returns items, '
      'total, limit and offset.'
    ),
  )(database.list_materials)
  server.tool(
    name='list_records',
    description=(
      'Search current records (query) and narrow by material_id, physics '
      '(optics or nlo) or model (tabulated, drude, lorentz, sellmeier, cauchy, '
      'rii_formula). Pages with limit (1-1000, default 100) and offset. Each '
      'item carries the record_id used by the other tools.'
    ),
  )(database.list_records)

  @server.tool(
    name='get_material',
    description=(
      'Read one material (ID or alias): name, aliases and summaries of its '
      'current records.'
    ),
  )
  def get_material(material_id:str) -> dict:
    return database.get_material(material_id)

  @server.tool(
    name='get_record',
    description=(
      'Read a full record payload. Select it either by record_id (with an '
      'optional revision; returns the revision envelope) or by material_id and '
      'record_name (with model when the name is ambiguous), not both.'
    ),
  )
  def get_record(
      record_id:str | None=None,
      revision:int | None=None,
      material_id:str | None=None,
      record_name:str | None=None,
      model:str | None=None,
  ) -> dict:
    if record_id is not None:
      if material_id is not None or record_name is not None:
        raise ValueError('use a record ID or a material/name selector')
      return database.get_record_envelope(record_id, revision)
    if material_id is None or record_name is None:
      raise ValueError('record_id or material_id and record_name are required')
    return database.get_record(material_id, record_name, model)

  @server.tool(
    name='evaluate_record',
    description=(
      'Evaluate a record at coordinates (1-10000 finite values) in unit '
      '(default nm) for parameter n, e, k or n2 (default n). Select the record '
      'by record_id (optional revision) or by material_id, record_name and '
      'model. interpolation is linear (default) or cubic for tabulated '
      'records. Returns complex values as real/imag pairs in input order.'
    ),
  )
  def evaluate_record(
      material_id:str | None=None,
      record_name:str | None=None,
      model:str | None=None,
      coordinates:list[float] | None=None,
      unit:str='nm',
      parameter:str='n',
      interpolation:str='linear',
      record_id:str | None=None,
      revision:int | None=None,
  ) -> dict:
    if coordinates is None:
      raise ValueError('coordinates are required')
    if record_id is not None:
      if material_id is not None or record_name is not None:
        raise ValueError('use a record ID or a material/name selector')
      return database.evaluate_record_by_id(
        record_id, coordinates, unit, parameter, interpolation, revision,
      )
    if material_id is None or record_name is None or model is None:
      raise ValueError('material_id, record_name, and model are required')
    return database.evaluate_record(
      material_id, record_name, model, coordinates, unit, parameter,
      interpolation,
    )

  @server.tool(
    name='resample_record',
    description=(
      'Return a transient tabulated record of parameter sampled at coordinates '
      'in unit, with source provenance; nothing is stored. range_policy for '
      'points outside tabulated data: clip (default), error or extrapolate.'
    ),
  )
  def resample_record(
      record_id:str,
      coordinates:list[float],
      unit:str,
      parameter:str,
      interpolation:str='linear',
      range_policy:str='clip',
      revision:int | None=None,
  ) -> dict:
    return database.resample_record(
      record_id, coordinates, unit, parameter, interpolation,
      range_policy, revision,
    )

  @server.tool(
    name='validate_record',
    description=(
      'Validate a stored record revision (current by default) without '
      'changing it. Returns valid, errors and warnings.'
    ),
  )
  def validate_record(record_id:str, revision:int | None=None) -> dict:
    return database.validate_record(record_id, revision)

  # The MCP SDK matches a URI by turning its template into a regular expression
  # without escaping it, so templates must not contain query strings ('?' would
  # act as a quantifier). Optional values are separate path-style templates.
  @server.resource(
    'xmdm://materials',
    description='First page (100 items) of material summaries.',
  )
  def materials_resource() -> str:
    return json.dumps(database.list_materials())

  @server.resource(
    'xmdm://materials/page/{limit}/{offset}',
    description='Page of material summaries: limit 1-1000 items from offset.',
  )
  def materials_page_resource(limit:int, offset:int) -> str:
    return json.dumps(database.list_materials(limit=limit, offset=offset))

  @server.resource(
    'xmdm://materials/{material_id}',
    description='Material metadata, aliases and current record summaries.',
  )
  def material_resource(material_id:str) -> str:
    return json.dumps(database.get_material(material_id))

  @server.resource(
    'xmdm://records',
    description='First page (100 items) of current record summaries.',
  )
  def records_resource() -> str:
    return json.dumps(database.list_records())

  @server.resource(
    'xmdm://records/page/{limit}/{offset}',
    description='Page of current record summaries: limit 1-1000 items from offset.',
  )
  def records_page_resource(limit:int, offset:int) -> str:
    return json.dumps(database.list_records(limit=limit, offset=offset))

  @server.resource(
    'xmdm://records/{record_id}',
    description='Current revision of a record: full payload and revision envelope.',
  )
  def record_resource(record_id:str) -> str:
    return json.dumps(database.get_record_envelope(record_id))

  @server.resource(
    'xmdm://records/{record_id}/revisions/{revision}',
    description='Immutable record revision: full payload and revision envelope.',
  )
  def revision_resource(record_id:str, revision:int) -> str:
    return json.dumps(database.get_record_envelope(record_id, revision))

  @server.resource(
    'xmdm://records/{record_id}/data',
    description="Model data of a record's current revision.",
  )
  def record_data_resource(record_id:str) -> str:
    return json.dumps(database.get_record_by_id(record_id)['data'])

  @server.resource(
    'xmdm://records/{record_id}/revisions/{revision}/data',
    description='Model data of a record revision.',
  )
  def revision_data_resource(record_id:str, revision:int) -> str:
    return json.dumps(database.get_record_by_id(record_id, revision)['data'])

  @server.resource(
    'xmdm://records/{record_id}/metadata',
    description="Source metadata of a record's current revision.",
  )
  def record_metadata_resource(record_id:str) -> str:
    return json.dumps(database.get_record_by_id(record_id)['metadata'])

  @server.resource(
    'xmdm://records/{record_id}/revisions/{revision}/metadata',
    description='Source metadata of a record revision.',
  )
  def revision_metadata_resource(record_id:str, revision:int) -> str:
    return json.dumps(
      database.get_record_by_id(record_id, revision)['metadata'],
    )

  @server.resource(
    'xmdm://records/{record_id}/provenance',
    description=(
      'Provenance (hash, import mapping, derivation) of the current revision.'
    ),
  )
  def record_provenance_resource(record_id:str) -> str:
    return json.dumps(database.get_provenance(record_id))

  @server.resource(
    'xmdm://records/{record_id}/revisions/{revision}/provenance',
    description='Provenance (hash, import mapping, derivation) of a record revision.',
  )
  def revision_provenance_resource(record_id:str, revision:int) -> str:
    return json.dumps(database.get_provenance(record_id, revision))

  mcp_token = os.environ.get('XMDM_MCP_TOKEN') if not http_transport else None
  principal: dict[str, Any] | None = None
  if mcp_token:
    principal = database.authenticate_token(mcp_token)
    if principal is None:
      raise AuthenticationRequired(
        'XMDM_MCP_TOKEN is invalid, revoked, or expired',
      )
    if 'records:write' not in principal['scopes']:
      raise AuthenticationRequired(
        'XMDM_MCP_TOKEN requires the records:write scope',
      )

  if http_transport or principal is not None:
    @server.tool(
      name='submit_record',
      description=(
        'Verify a complete XMDM record payload and stage it for administrator '
        'review under material_id; it is not published until approved. Give '
        'material_name to propose a new material. Requires a records:write '
        'token (stdio: XMDM_MCP_TOKEN at startup; HTTP: bearer header).'
      ),
    )
    def submit_record(
        material_id:str,
        payload:dict,
        derivation:dict | None=None,
        material_name:str | None=None,
    ) -> dict:
      upload_principal = principal
      if http_transport:
        authorization = HTTP_MCP_AUTHORIZATION.get() or ''
        scheme, separator, secret = authorization.partition(' ')
        if (
          not separator or scheme.casefold() != 'bearer' or not secret.strip()
        ):
          raise AuthenticationRequired(
            'a bearer token with the records:write scope is required',
          )
        upload_principal = database.authenticate_token(secret.strip())
        if upload_principal is None:
          raise AuthenticationRequired('invalid or expired bearer token')
        if 'records:write' not in upload_principal['scopes']:
          raise AuthenticationRequired('token requires the records:write scope')
      if upload_principal is None:
        raise AuthenticationRequired('a records:write token is required')
      return database.stage_submission(
        material_id,
        payload,
        material_name=material_name,
        derivation=derivation,
        actor_token_id=upload_principal['token_id'],
      )

  return server


def run(db:str | None=None, backend:str | None=None) -> None:
  create_server(DatabaseService(db, backend=backend)).run(transport='stdio')


class AuthorizationContextMiddleware:
  '''Make each Streamable HTTP request's bearer header available to tools.'''

  def __init__(c, app):
    c.app = app

  async def __call__(c, scope, receive, send):
    if scope['type'] != 'http':
      await c.app(scope, receive, send)
      return
    authorization = next(
      (
        value.decode('latin-1')
        for key, value in scope.get('headers', [])
        if key.lower() == b'authorization'
      ),
      None,
    )
    token = HTTP_MCP_AUTHORIZATION.set(authorization)
    try:
      await c.app(scope, receive, send)
    finally:
      HTTP_MCP_AUTHORIZATION.reset(token)
