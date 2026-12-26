import type { HAEntityState, HAServiceCallResponse } from './types.js';

const SUPERVISOR_TOKEN = process.env.SUPERVISOR_TOKEN || '';
const HA_BASE_URL = 'http://supervisor/core/api';

async function haFetch<T>(path: string, options: RequestInit = {}): Promise<T> {
  const url = `${HA_BASE_URL}${path}`;
  const res = await fetch(url, {
    ...options,
    headers: {
      Authorization: `Bearer ${SUPERVISOR_TOKEN}`,
      'Content-Type': 'application/json',
      ...options.headers,
    },
  });

  if (!res.ok) {
    const text = await res.text();
    throw new Error(`HA API ${res.status}: ${text}`);
  }

  return res.json() as Promise<T>;
}

// One segment of a request path. encodeURIComponent() leaves "." and ".."
// alone, and fetch() would resolve them to another path of the API.
function pathSegment(value: string): string {
  if (value === '.' || value === '..') throw new Error(`Invalid name: ${value}`);
  return encodeURIComponent(value);
}

interface HAAreaEntities {
  id: string;
  name: string;
  entities: string[];
}

// Entity states carry no area. Home Assistant's template functions know them,
// including the entities that get their area only from their device, and
// area_id() also resolves an area name or alias. One render returns every area
// with its entities, much less data than the entity and device registries.
// The search term goes in as a variable, never into the template text.
const AREAS_TEMPLATE = `{%- set ns = namespace(areas=[]) -%}
{%- for a in areas() -%}
{%- set ns.areas = ns.areas + [{"id": a, "name": area_name(a), "entities": area_entities(a)}] -%}
{%- endfor -%}
{{ {"areas": ns.areas, "lookup": area_id(lookup) if lookup else none} | tojson }}`;

async function getAreaEntities(lookup: string): Promise<{ areas: HAAreaEntities[]; lookup: string | null }> {
  const res = await fetch(`${HA_BASE_URL}/template`, {
    method: 'POST',
    headers: {
      Authorization: `Bearer ${SUPERVISOR_TOKEN}`,
      'Content-Type': 'application/json',
    },
    body: JSON.stringify({ template: AREAS_TEMPLATE, variables: { lookup } }),
  });
  const text = await res.text();
  if (!res.ok) {
    throw new Error(`HA API ${res.status} while resolving areas: ${text}`);
  }
  return JSON.parse(text);
}

export interface EntitySearchResult {
  state: HAEntityState;
  area_id: string | null;
}

export async function searchEntities(args: {
  query?: string;
  domain?: string;
  area?: string;
  limit?: number;
}): Promise<EntitySearchResult[]> {
  const states = await haFetch<HAEntityState[]>('/states');

  let filtered = states;

  if (args.domain) {
    filtered = filtered.filter(s => s.entity_id.startsWith(args.domain + '.'));
  }

  if (args.query) {
    const q = args.query.toLowerCase();
    filtered = filtered.filter(s =>
      s.entity_id.toLowerCase().includes(q) ||
      (s.attributes.friendly_name as string || '').toLowerCase().includes(q)
    );
  }

  const entityArea = new Map<string, string>();
  if (args.area) {
    // Filtering by area needs the areas, so a failure here is the tool's error
    const { areas, lookup } = await getAreaEntities(args.area);
    areas.forEach(area => area.entities.forEach(e => entityArea.set(e, area.id)));
    // Part of the area id or name, or an exact name, id or alias (area_id())
    const a = args.area.toLowerCase();
    const matching = new Set(
      areas
        .filter(area => area.id.toLowerCase().includes(a) || area.name.toLowerCase().includes(a) || area.id === lookup)
        .map(area => area.id),
    );
    filtered = filtered.filter(s => matching.has(entityArea.get(s.entity_id) ?? ''));
  } else {
    // Without the filter the area is only extra information: on an error it
    // stays empty instead of failing the search
    try {
      const { areas } = await getAreaEntities('');
      areas.forEach(area => area.entities.forEach(e => entityArea.set(e, area.id)));
    } catch (err) {
      console.error(`Warning: areas unavailable for search_entities: ${err}`);
    }
  }

  const limit = args.limit || 50;
  return filtered.slice(0, limit).map(state => ({
    state,
    area_id: entityArea.get(state.entity_id) ?? null,
  }));
}

export async function getEntityState(entityId: string): Promise<HAEntityState> {
  return haFetch<HAEntityState>(`/states/${pathSegment(entityId)}`);
}

export async function callService(
  domain: string,
  service: string,
  data?: Record<string, unknown>,
): Promise<HAServiceCallResponse[]> {
  return haFetch<HAServiceCallResponse[]>(`/services/${pathSegment(domain)}/${pathSegment(service)}`, {
    method: 'POST',
    body: JSON.stringify(data || {}),
  });
}

export async function searchAutomations(query?: string): Promise<HAEntityState[]> {
  const states = await haFetch<HAEntityState[]>('/states');
  let automations = states.filter(s => s.entity_id.startsWith('automation.'));

  if (query) {
    const q = query.toLowerCase();
    automations = automations.filter(s =>
      s.entity_id.toLowerCase().includes(q) ||
      (s.attributes.friendly_name as string || '').toLowerCase().includes(q)
    );
  }

  return automations;
}

export async function getConfig(): Promise<Record<string, unknown>> {
  return haFetch<Record<string, unknown>>('/config');
}
