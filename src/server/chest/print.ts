// The chest as Alma reads it: plain text, no colours, lines wrapped at WIDTH. Three levels: the chest
// (its drawers), a drawer (its rules and tools), a tool (its page). Also the same as JSON, and how a drawer or a tool
// is found by what was typed.
import { isDefault, pagesWithProblems, type Chest, type DrawerEntry } from './build';
import type { Tool } from './pages';
import type { Use } from './uses';

export const WIDTH = 100;
export const CMD = 'npm run chest --';

/** One line wrapped at `width`, the next lines indented by `indent` spaces. */
export function wrap(line: string, indent = 2, width = WIDTH): string {
  if (line.length <= width) return line;
  const lead = /^\s*/.exec(line)![0];
  const words = line.slice(lead.length).split(/ +/);
  const out: string[] = [];
  let cur = lead;
  const pad = ' '.repeat(lead.length + indent);
  for (const w of words) {
    const base = out.length ? pad : lead;
    if (cur.length > base.length && cur.length + 1 + w.length > width) { out.push(cur); cur = pad + w; }
    else cur = cur.length > base.length ? `${cur} ${w}` : cur + w;
  }
  out.push(cur);
  return out.join('\n');
}

export type Found<T> = { ok: true; item: T } | { ok: false; why: 'unknown' | 'ambiguous'; candidates: T[] };

/** The item a query names: its id or name exactly (case ignored), else the one whose id or name starts with it, else
 *  the one whose id or name has it inside; several at the first level that has any: ambiguous. */
export function findBy<T extends { id: string; name: string }>(items: T[], query: string): Found<T> {
  const q = query.trim().toLowerCase();
  const tiers: ((x: T) => boolean)[] = [
    (x) => x.id.toLowerCase() === q || x.name.toLowerCase() === q,
    (x) => x.id.toLowerCase().startsWith(q) || x.name.toLowerCase().startsWith(q),
    (x) => x.id.toLowerCase().includes(q) || x.name.toLowerCase().includes(q),
  ];
  if (!q) return { ok: false, why: 'unknown', candidates: items };
  for (const t of tiers) {
    const hit = items.filter(t);
    if (hit.length === 1) return { ok: true, item: hit[0] };
    if (hit.length > 1) return { ok: false, why: 'ambiguous', candidates: hit };
  }
  return { ok: false, why: 'unknown', candidates: items };
}

const plural = (n: number, w: string) => `${n} ${w}${n === 1 ? '' : 's'}`;

function problemsLine(c: Chest): string[] {
  const n = pagesWithProblems(c);
  const out = c.sources.filter((s) => s.error).map((s) => wrap(`Could not read the ${s.from === 'flow' ? 'flow folder' : "app's chest folder"} (${s.error}): ${s.dir}`));
  if (n) out.push(`${n} chest ${n === 1 ? 'page has' : 'pages have'} problems: run chest --check`);
  return out;
}

/** Level 1: the drawers, one line each. */
export function printChest(c: Chest): string {
  const lines = ['The chest: every ability of Alma, by drawer. Open the drawer that fits the ask, then its tool.', ''];
  if (!c.drawers.length) lines.push('(no drawers yet)');
  for (const d of c.drawers) lines.push(wrap(`${d.id} · ${d.name}: ${d.when} (${plural(d.tools.length, 'tool')})`));
  lines.push('', `Open a drawer: ${CMD} <drawer>`);
  return [...lines, ...problemsLine(c)].join('\n');
}

function toolHead(d: DrawerEntry, t: Tool): string {
  return `${t.id} · ${t.name} [${isDefault(d, t) ? 'DEFAULT' : t.status}${t.experiment ? ' · runs as an experiment' : ''}]`;
}
/** A tool in a drawer's list: its head line, does and good for (`full`: also not for and cost). */
function toolSummary(d: DrawerEntry, t: Tool, full = false): string[] {
  const out = [wrap(toolHead(d, t))];
  const f = (k: string, v: string | undefined) => { if (v) out.push(wrap(`  ${k}: ${v}`, 4)); };
  f('does', t.does);
  f('good for', t.good_for.join('; '));
  if (full) {
    f('not for', t.not_for.join('; '));
    f('cost', t.cost);
  }
  return out;
}

export interface PrintOptions {
  /** Leave out the pulled-in sections (--no-uses). */
  noUses?: boolean;
  /** A drawer's tools list with not for and cost too (--full). */
  full?: boolean;
}

/** The pulled-in sections of a page, one block each, in order (a reference that did not resolve: one line why). */
export function printUses(uses: Use[]): string[] {
  const out: string[] = [];
  for (const u of uses) {
    if (u.text === undefined) { out.push(wrap(`--- Not pulled in: ${u.ref} (${u.problem ?? 'not resolved'}) ---`), ''); continue; }
    out.push(`--- Pulled in from ${u.note} › ${u.heading} ---`);
    if (u.text) out.push(u.text);
    out.push('--- end ---', '');
  }
  return out;
}

/** The tools for a model: those whose `models` list has it (or that have no list), and the rest. */
export function splitByModel(tools: Tool[], model: string | undefined): { fit: Tool[]; other: Tool[] } {
  if (!model) return { fit: tools, other: [] };
  const m = model.toLowerCase();
  const fits = (t: Tool) => !t.models || t.models.some((x) => x.toLowerCase() === m);
  return { fit: tools.filter(fits), other: tools.filter((t) => !fits(t)) };
}

/** Level 2: a drawer's rules, the sections it pulls in, and its tools. */
export function printDrawer(c: Chest, d: DrawerEntry, model?: string, o: PrintOptions = {}): string {
  const lines = [`Drawer ${d.id} · ${d.name}`, wrap(`When: ${d.when}`), ''];
  if (d.body) lines.push(d.body, '');
  if (!o.noUses) lines.push(...printUses(d.uses));
  const { fit, other } = splitByModel(d.tools, model);
  lines.push(`Tools (${d.tools.length}${model ? `, ${fit.length} for ${model}` : ''}):`);
  if (!d.tools.length) lines.push('(none yet)');
  for (const t of fit) lines.push(...toolSummary(d, t, o.full));
  if (other.length) {
    lines.push('', `Not for this film's model (${model}):`);
    for (const t of other) lines.push(...toolSummary(d, t, o.full));
  }
  lines.push('', `Open a tool: ${CMD} ${d.id} <tool>`);
  return [...lines, ...problemsLine(c)].join('\n');
}

/** Level 3: a tool's page: its fields, the pointer to its drawer, its body as written, the sections it pulls in, and
 *  the file. */
export function printTool(c: Chest, d: DrawerEntry, t: Tool, o: PrintOptions = {}): string {
  const lines = [`Tool ${t.id} · ${t.name}`, `Drawer: ${d.id} · ${d.name}`, `Kind: ${t.kind}`,
    `Status: ${t.status}${isDefault(d, t) ? " (the drawer's default)" : ''}${t.experiment ? ' · each use runs as an experiment' : ''}`, wrap(`Does: ${t.does}`)];
  const many = (k: string, v: string[]) => { if (v.length) { lines.push(`${k}:`); for (const x of v) lines.push(wrap(`  - ${x}`, 2)); } };
  const one = (k: string, v: string | undefined) => { if (v) lines.push(wrap(`${k}: ${v}`)); };
  many('Good for', t.good_for);
  many('Not for', t.not_for);
  many('Needs', t.needs);
  one('Cost', t.cost);
  one('Go', t.go);
  one('Seen on', t.seen_on);
  one('Models', t.models?.join(', '));
  lines.push(`The drawer's common rules: ${CMD} ${d.id}`);
  lines.push('');
  if (t.body) lines.push(t.body, '');
  if (!o.noUses) lines.push(...printUses(t.uses));
  lines.push(`Page: ${t.file}`);
  return [...lines, ...problemsLine(c)].join('\n');
}

/** Candidates of an unknown or ambiguous name, one per line. */
export function printCandidates(kind: 'drawer' | 'tool', query: string, f: Extract<Found<{ id: string; name: string }>, { ok: false }>, where?: string): string {
  const head = f.why === 'ambiguous' ? `"${query}" fits more than one ${kind}${where ? ` in ${where}` : ''}:` : `No ${kind} "${query}"${where ? ` in ${where}` : ''}. The ${kind}s:`;
  return [head, ...(f.candidates.length ? f.candidates.map((x) => `  ${x.id} · ${x.name}`) : ['  (none)'])].join('\n');
}

/** The --check report. */
export function printCheck(c: Chest): string {
  const errs = c.sources.filter((s) => s.error).map((s) => `Could not read ${s.dir} (${s.error})`);
  const pages = c.sources.reduce((n, s) => n + s.pages, 0);
  const tools = c.drawers.reduce((n, d) => n + d.tools.length, 0);
  const head = `${plural(pages, 'chest page')} read (${c.sources.map((s) => `${s.from} ${s.pages}: ${s.dir}`).join('; ')}); ${plural(c.drawers.length, 'drawer')}, ${plural(tools, 'tool')}.`;
  if (!c.problems.length && !errs.length) return [wrap(head), 'No problems.'].join('\n');
  const byFile = new Map<string, string[]>();
  for (const p of c.problems) byFile.set(p.file, [...(byFile.get(p.file) ?? []), p.reason]);
  const lines = [wrap(head), ...errs, `${plural(c.problems.length, 'problem')} in ${plural(byFile.size, 'page')}:`];
  for (const [file, rs] of byFile) { lines.push(file); for (const r of rs) lines.push(wrap(`  - ${r}`, 2)); }
  return lines.join('\n');
}

// ---- the same as JSON (for the UI later)
const toolJson = (d: DrawerEntry, t: Tool) => ({ ...t, default: isDefault(d, t) });
const drawerJson = (d: DrawerEntry) => { const { tools, ...rest } = d; return { ...rest, tools: tools.length }; };
const meta = (c: Chest) => ({ problems: c.problems.length, pagesWithProblems: pagesWithProblems(c), sources: c.sources });

export const chestJson = (c: Chest) => ({ level: 'chest' as const, drawers: c.drawers.map(drawerJson), ...meta(c) });
export function drawerLevelJson(c: Chest, d: DrawerEntry, model?: string) {
  const { fit, other } = splitByModel(d.tools, model);
  return { level: 'drawer' as const, drawer: drawerJson(d), tools: fit.map((t) => toolJson(d, t)), notForModel: other.map((t) => toolJson(d, t)), ...(model ? { model } : {}), ...meta(c) };
}
export const toolLevelJson = (c: Chest, d: DrawerEntry, t: Tool) => ({ level: 'tool' as const, drawer: drawerJson(d), tool: toolJson(d, t), ...meta(c) });
