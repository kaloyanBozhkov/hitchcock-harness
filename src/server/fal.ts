// The fal.ai settings for the Settings page: whether FAL_KEY is set (never its value), the endpoints that are on, the
// default cap a Blender film gets and whether a covered job asks. The catalogue is the studio's
// tools/fal/endpoints.json; the settings are read from .env.local by envLocal, with the same warnings, word for word, as
// the studio's client (studio/tools/fal/fallib.py, settings()). Nothing here calls fal or reads more than the key's presence.
import { readFileSync } from 'node:fs';
import path from 'node:path';
import { harnessConfig } from './config';
import { envLocal } from './envLocal';
import type { ServiceFact } from './settings';

interface CatalogueEntry { label: string; kind: string; on?: boolean; default_for?: string; blocked?: string; price?: { usd?: number; checked?: string } }
interface Catalogue { default_budget_eur?: number; default_ask?: string; eur_per_usd?: { rate?: number; checked?: string }; endpoints?: Record<string, CatalogueEntry> }

export interface FalEndpoint { id: string; label: string; kind: string; isDefault: boolean; usd?: number; checked?: string }
export interface FalSettings {
  keySet: boolean;
  /** the endpoints that are on, in the setting's order (else the catalogue's) */
  endpoints: FalEndpoint[];
  budgetEur: number;
  budgetFrom: 'setting' | 'default';
  eurPerUsd: number;
  rateChecked: string;
  /** "uncovered": a job a go already covers runs at once, its card a record; "always": every job waits for its go */
  ask: 'uncovered' | 'always';
  warnings: string[];
}

const KINDS = ['3d-text', '3d-image', 'rig', 'image', 'voice', 'voice-clone', 'voice-change', 'sfx', 'list'];
const DEFAULT_SETTINGS: [string, string][] = [['3d-text', 'HARNESS_FAL_DEFAULT_3D_TEXT'], ['3d-image', 'HARNESS_FAL_DEFAULT_3D_IMAGE'], ['image', 'HARNESS_FAL_DEFAULT_IMAGE'], ['voice', 'HARNESS_FAL_DEFAULT_VOICE']];
const ASKS = ['uncovered', 'always'] as const;
const NUMBER = /^\d+(?:\.\d+)?$/;

/** A € or $ amount as fallib.money says it: whole numbers plain (10), else two places. */
const money = (x: number): string => (Number.isInteger(x) ? String(x) : x.toFixed(2));
const setting = (name: string): string | undefined => envLocal(name)?.trim() || undefined;

export function falSettings(catalogueFile = path.join(harnessConfig().filmRepo, 'tools', 'fal', 'endpoints.json')): FalSettings {
  const warnings: string[] = [];
  let cat: Catalogue = {};
  try {
    cat = JSON.parse(readFileSync(catalogueFile, 'utf8')) as Catalogue;
  } catch {
    warnings.push(`the catalogue ${catalogueFile} cannot be read`);
  }
  const eps = cat.endpoints ?? {};
  let on = Object.keys(eps).filter((id) => eps[id].on && !eps[id].blocked);
  const raw = setting('HARNESS_FAL_ENDPOINTS');
  if (raw) {
    const named: string[] = [];
    for (const id of raw.split(',').map((s) => s.trim()).filter(Boolean)) {
      if (!eps[id]) warnings.push(`HARNESS_FAL_ENDPOINTS: "${id}" is not in the catalogue (studio/tools/fal/endpoints.json); left out`);
      else if (eps[id].blocked) warnings.push(`HARNESS_FAL_ENDPOINTS: ${id} stays off: ${eps[id].blocked}`);
      else if (!named.includes(id)) named.push(id);
    }
    if (named.length) on = named;
    else warnings.push("HARNESS_FAL_ENDPOINTS: names no endpoint that can be used; the catalogue's are on");
  }
  // a list is on with the endpoint it lists for (Hyper3D's clips), and is no kind's default: it is read, never chosen
  const parent = (id: string) => (id.split('/').length > 2 ? id.slice(0, id.lastIndexOf('/')) : undefined);
  on = [...on, ...Object.keys(eps).filter((id) => eps[id].kind === 'list' && !eps[id].blocked && !on.includes(id) && on.includes(parent(id) ?? ''))];
  const defaults: Record<string, string | undefined> = {};
  for (const kind of KINDS.filter((k) => k !== 'list')) defaults[kind] = on.find((id) => eps[id].default_for === kind) ?? on.find((id) => eps[id].kind === kind);
  for (const [kind, name] of DEFAULT_SETTINGS) {
    const v = setting(name);
    if (!v) continue;
    const fallback = defaults[kind] ? `${defaults[kind]} is the default` : 'there is no default';
    if (!eps[v]) warnings.push(`${name}: "${v}" is not in the catalogue; ${fallback}`);
    else if (eps[v].blocked) warnings.push(`${name}: ${v} stays off: ${eps[v].blocked}; ${fallback}`);
    else if (eps[v].kind !== kind) warnings.push(`${name}: ${v} is not ${/^[aeiou]/.test(kind) ? 'an' : 'a'} ${kind} endpoint; ${fallback}`);
    else if (!on.includes(v)) warnings.push(`${name}: ${v} is not on (HARNESS_FAL_ENDPOINTS); ${fallback}`);
    else defaults[kind] = v;
  }
  let budgetEur = cat.default_budget_eur ?? 10;
  let budgetFrom: FalSettings['budgetFrom'] = 'default';
  const b = setting('HARNESS_FAL_BUDGET_EUR');
  if (b) {
    if (NUMBER.test(b) && Number(b) > 0) { budgetEur = Number(b); budgetFrom = 'setting'; }
    else warnings.push(`HARNESS_FAL_BUDGET_EUR: "${b}" is not a number above 0; €${money(budgetEur)} a film applies`);
  }
  let eurPerUsd = cat.eur_per_usd?.rate ?? 1;
  let rateChecked = cat.eur_per_usd?.checked ?? '';
  const r = setting('HARNESS_FAL_EUR_PER_USD');
  if (r) {
    if (NUMBER.test(r) && Number(r) > 0) { eurPerUsd = Number(r); rateChecked = 'HARNESS_FAL_EUR_PER_USD'; }
    else warnings.push(`HARNESS_FAL_EUR_PER_USD: "${r}" is not a number above 0; ${eurPerUsd} (${rateChecked}) applies`);
  }
  let ask: FalSettings['ask'] = cat.default_ask === 'always' ? 'always' : 'uncovered';
  const a = setting('HARNESS_FAL_ASK');
  if (a) {
    if ((ASKS as readonly string[]).includes(a)) ask = a as FalSettings['ask'];
    else warnings.push(`HARNESS_FAL_ASK: "${a}" is not ${ASKS.join(' or ')}; ${ask} applies`);
  }
  return {
    keySet: !!envLocal('FAL_KEY')?.trim(),
    endpoints: on.map((id) => ({ id, label: eps[id].label, kind: eps[id].kind, isDefault: defaults[eps[id].kind] === id, usd: eps[id].price?.usd, checked: eps[id].price?.checked })),
    budgetEur, budgetFrom, eurPerUsd, rateChecked, ask, warnings,
  };
}

/** The Settings page's fal.ai row: the key present or not (never its value), what is on, and the cap. */
export function falService(f: FalSettings): ServiceFact {
  const checked = [...new Set(f.endpoints.map((e) => e.checked).filter(Boolean))].sort().at(-1);
  const on = f.endpoints.map((e) => `${e.label}${e.isDefault ? ' (default)' : ''}`).join(', ');
  const facts = [`${f.endpoints.length} endpoint${f.endpoints.length === 1 ? '' : 's'} on: ${on || 'none'}`, checked ? `prices checked ${checked}` : '', `€${money(f.budgetEur)} a film`, ...f.warnings];
  return {
    name: 'fal.ai', how: 'FAL_KEY in .env.local', uses: 'Blender films: generated models, paid rigs, voices', link: 'https://fal.ai',
    state: f.keySet ? 'key present' : 'no key',
    detail: f.keySet
      ? facts.filter(Boolean).join(' · ')
      : ['no FAL_KEY: add FAL_KEY=… to .env.local in the harness folder (fal.ai › API keys); Higgsfield films do not need it', ...f.warnings].join(' · '),
  };
}

/** The Settings page's defaults line for the fal budget. */
export function falBudgetDefault(f: FalSettings): { label: string; value: string } {
  return {
    label: 'fal budget',
    value: `€${money(f.budgetEur)} a film (HARNESS_FAL_BUDGET_EUR), unless the brief says "- fal budget: €N"; Blender films only; `
      + (f.ask === 'always' ? 'every fal job waits for your go (HARNESS_FAL_ASK=always)' : 'a job a go already covers runs at once within it, with a card that records it'),
  };
}
