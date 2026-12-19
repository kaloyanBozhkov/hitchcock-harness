// The chest's pages: a Markdown file is a chest page when its front matter has `chest_drawer:` (a drawer)
// or both `chest:` and `tool:` (a tool). Every other note (a note's `tags`, `version`, `status: live`) is not one and
// is ignored without a word. Pure: the text in, the page and its problems out. chest/README.md explains every field.
import matter from 'gray-matter';
import type { Use } from './uses';

export const KINDS = ['method', 'script', 'app-action'] as const;
export const STATUSES = ['default', 'proven', 'tried', 'untried', 'from-guide'] as const;
export type Kind = (typeof KINDS)[number];
export type Status = (typeof STATUSES)[number];
/** A drawer's or a tool's id: lowercase letters, digits and hyphens. */
export const ID_RE = /^[a-z0-9][a-z0-9-]*$/;

export type SourceFrom = 'flow' | 'app';

export interface Drawer {
  id: string;
  name: string;
  when: string;
  order?: number;
  default?: string;
  /** The sections it pulls in (`uses:`), in order; resolved by the build. */
  uses: Use[];
  body: string;
  file: string;
  from: SourceFrom;
}

export interface Tool {
  drawer: string;
  id: string;
  name: string;
  kind: Kind;
  does: string;
  good_for: string[];
  not_for: string[];
  needs: string[];
  cost?: string;
  go?: string;
  status: Status;
  /** Each use runs as an experiment (`experiment: yes`): the page's own flag, never derived from the status. */
  experiment?: boolean;
  seen_on?: string;
  models?: string[];
  /** The sections it pulls in (`uses:`), in order; resolved by the build. */
  uses: Use[];
  body: string;
  file: string;
  from: SourceFrom;
}

export interface Problem { file: string; reason: string }

export interface ParsedPage {
  /** A chest page at all (a drawer or a tool front matter), valid or not. */
  chest: boolean;
  drawer?: Drawer;
  tool?: Tool;
  /** The body, for the link checks (also for an invalid page). */
  body: string;
  problems: Problem[];
}

// on text with "\n" line ends only (Windows ends are turned first)
const FM_RE = /^---[ \t]*\n(?:([\s\S]*?)\n)?---[ \t]*(?:\n|$)/;

/** A note's front matter (raw text and parsed) and its body; `error` when the YAML does not parse. */
export function splitFrontMatter(text: string): { raw?: string; data?: Record<string, unknown>; body: string; error?: string } {
  const t = text.replace(/^﻿/, '').replace(/\r\n?/g, '\n');
  const m = FM_RE.exec(t);
  if (!m) return { body: t };
  const body = t.slice(m[0].length);
  try {
    // options given: gray-matter keeps no cache, so each call parses afresh
    const raw = m[1] ?? '';
    const data = raw.trim() ? (matter(`---\n${raw}\n---\n`, {}).data as Record<string, unknown>) : {};
    return { raw, data: data && typeof data === 'object' ? data : {}, body };
  } catch (e) {
    return { raw: m[1] ?? '', body, error: (e as Error).message.split('\n')[0] };
  }
}

/** A scalar as text: strings trimmed, numbers and booleans as written, a date as YYYY-MM-DD; a list or map: undefined. */
function str(v: unknown): string | undefined {
  if (typeof v === 'string') return v.trim() || undefined;
  if (typeof v === 'number' || typeof v === 'boolean') return String(v);
  if (v instanceof Date) return v.toISOString().slice(0, 10);
  return undefined;
}
/** A list as texts: a block or inline list, or one scalar as a list of one. */
function list(v: unknown): string[] {
  if (v == null) return [];
  if (Array.isArray(v)) return v.map(str).filter((x): x is string => !!x);
  const s = str(v);
  return s ? [s] : [];
}
/** A `uses` reference split at its first #: the note part and the heading part (no # at all: heading undefined). */
export function splitRef(ref: string): { note: string; heading?: string } {
  const i = ref.indexOf('#');
  if (i < 0) return { note: ref.trim() };
  return { note: ref.slice(0, i).trim(), heading: ref.slice(i + 1).trim() };
}
/** The `uses:` references as written, not yet resolved. */
const usesOf = (v: unknown): Use[] => list(v).map((ref) => { const r = splitRef(ref); return { ref, note: r.note, heading: r.heading ?? '' }; });
const tidyBody = (b: string): string => b.replace(/^\s*\n/, '').replace(/\s+$/, '');

/** One file's text read as a chest page. */
export function parsePage(file: string, text: string, from: SourceFrom): ParsedPage {
  const fm = splitFrontMatter(text);
  const body = tidyBody(fm.body);
  if (fm.error) {
    // a note that does not parse is a chest page only when its front matter plainly says so
    const raw = fm.raw ?? '';
    const looks = /^chest_drawer\s*:/m.test(raw) || (/^chest\s*:/m.test(raw) && /^tool\s*:/m.test(raw));
    return looks ? { chest: true, body, problems: [{ file, reason: `the front matter does not parse: ${fm.error}` }] } : { chest: false, body, problems: [] };
  }
  const d = fm.data;
  if (!d) return { chest: false, body, problems: [] };
  const isDrawer = 'chest_drawer' in d;
  const isTool = 'chest' in d && 'tool' in d;
  if (!isDrawer && !isTool) return { chest: false, body, problems: [] };
  const problems: Problem[] = [];
  const bad = (reason: string) => problems.push({ file, reason });
  if (isDrawer && isTool) {
    bad('it has both chest_drawer: (a drawer) and chest: + tool: (a tool); a page is one or the other');
    return { chest: true, body, problems };
  }
  const need = (k: string): string | undefined => {
    const v = str(d[k]);
    if (!v) bad(`missing required field ${k}`);
    return v;
  };
  const idOf = (k: string): string | undefined => {
    const v = need(k);
    if (v && !ID_RE.test(v)) { bad(`${k} "${v}" is not an id (lowercase letters, digits and hyphens)`); return undefined; }
    return v;
  };

  if (isDrawer) {
    const id = idOf('chest_drawer');
    const name = need('name');
    const when = need('when');
    let order: number | undefined;
    if (d.order != null) {
      order = typeof d.order === 'number' ? d.order : Number(str(d.order));
      if (!Number.isFinite(order)) { bad(`order "${String(d.order)}" is not a number`); order = undefined; }
    }
    const def = str(d.default);
    if (problems.length || !id || !name || !when) return { chest: true, body, problems };
    return { chest: true, body, problems, drawer: { id, name, when, ...(order !== undefined ? { order } : {}), ...(def ? { default: def } : {}), uses: usesOf(d.uses), body, file, from } };
  }

  const drawer = idOf('chest');
  const id = idOf('tool');
  const name = need('name');
  const kind = need('kind');
  if (kind && !(KINDS as readonly string[]).includes(kind)) bad(`unknown kind "${kind}" (${KINDS.join(' | ')})`);
  const does = need('does');
  const good_for = list(d.good_for);
  if (!good_for.length) bad('missing required field good_for (at least one item)');
  const status = need('status');
  if (status && !(STATUSES as readonly string[]).includes(status)) bad(`unknown status "${status}" (${STATUSES.join(' | ')})`);
  if (problems.length || !drawer || !id || !name || !kind || !does || !status) return { chest: true, body, problems };
  const opt = (k: string) => { const v = str(d[k]); return v ? { [k]: v } : {}; };
  const models = d.models == null ? undefined : list(d.models);
  const tool: Tool = {
    drawer, id, name, kind: kind as Kind, does, good_for, not_for: list(d.not_for), needs: list(d.needs),
    ...opt('cost'), ...opt('go'), status: status as Status, ...opt('seen_on'),
    ...(models && models.length ? { models } : {}),
    ...(/^(yes|true)$/i.test(String(d.experiment ?? '')) ? { experiment: true } : {}),
    uses: usesOf(d.uses), body, file, from,
  };
  return { chest: true, body, problems, tool };
}
