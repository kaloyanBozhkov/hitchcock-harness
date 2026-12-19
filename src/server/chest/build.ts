// The chest, built from its pages: one short list of Alma's abilities on top of the six places they
// live (the flow's notes, recipes, film files, kit tools, the app's scripts, outside services). The pages stay where
// they are; the chest is built from them each time, never kept by hand. Where pages are read from: chestSources().
import { readdirSync, readFileSync, existsSync, statSync } from 'node:fs';
import path from 'node:path';
import { parsePage, type Drawer, type Problem, type SourceFrom, type Tool } from './pages';
import { resolveUses } from './uses';

export interface ChestSource { dir: string; recursive: boolean; from: SourceFrom }

/** Where the chest's pages are read from: every *.md directly in the live flow folder, and every *.md under the
 *  app's chest/ folder (HARNESS_CHEST_DIR for the tests). The flow folder is the app's live one (HARNESS_FLOW_DIR, the
 *  setting, the newest; src/server/flow.ts). */
export function chestSources(flowDir: string, appDir: string): ChestSource[] {
  const out: ChestSource[] = [{ dir: flowDir, recursive: false, from: 'flow' }];
  if (path.resolve(appDir) !== path.resolve(flowDir)) out.push({ dir: appDir, recursive: true, from: 'app' });
  return out;
}
/** The app's chest folder: HARNESS_CHEST_DIR, else <harness repo>/chest. */
export const appChestDir = (root: string, env: Record<string, string | undefined> = process.env): string =>
  env.HARNESS_CHEST_DIR || path.join(root, 'chest');

export interface DrawerEntry extends Drawer { tools: Tool[] }
export interface SourceRead { dir: string; from: SourceFrom; pages: number; error?: string }
export interface Chest {
  builtAt: string;
  sources: SourceRead[];
  /** Sorted by order, then name; each drawer's tools sorted (sortTools). */
  drawers: DrawerEntry[];
  problems: Problem[];
}

export const STATUS_RANK: Record<string, number> = { default: 0, proven: 1, 'tried': 2, 'from-guide': 3, untried: 4 };

/** Whether a tool is its drawer's default: the drawer's `default`, else (none named) a tool whose status is default. */
export function isDefault(d: Pick<Drawer, 'default'>, t: Tool): boolean {
  return d.default ? d.default === t.id : t.status === 'default';
}
/** A drawer's tools in the order shown: the default first, then proven, tried, from-guide, untried, then name. */
export function sortTools(d: Pick<Drawer, 'default'>, tools: Tool[]): Tool[] {
  return [...tools].sort((a, b) =>
    Number(isDefault(d, b)) - Number(isDefault(d, a)) || (STATUS_RANK[a.status] ?? 9) - (STATUS_RANK[b.status] ?? 9) || a.name.localeCompare(b.name) || a.id.localeCompare(b.id));
}

function listMd(dir: string, recursive: boolean): string[] {
  const out: string[] = [];
  for (const e of readdirSync(dir, { withFileTypes: true })) {
    if (e.name.startsWith('.')) continue;
    const p = path.join(dir, e.name);
    if (e.isDirectory()) { if (recursive) out.push(...listMd(p, true)); }
    else if (e.isFile() && e.name.toLowerCase().endsWith('.md')) out.push(p);
  }
  return out.sort();
}

export interface BuildOptions {
  /** The flow folder a [[wiki link]] must resolve in (default: the first 'flow' source). */
  flowDir?: string;
  /** The harness repo, for backticked scripts/… and recipes/… paths. */
  repoRoot: string;
  /** Read a file (tests may feed text); default readFileSync utf8. */
  read?: (file: string) => string;
}

/** Reads every source and builds the chest. Never throws on a page: a page's problems are listed. */
export function buildChest(sources: ChestSource[], opts: BuildOptions): Chest {
  const read = opts.read ?? ((f: string) => readFileSync(f, 'utf8'));
  const flowDir = opts.flowDir ?? sources.find((s) => s.from === 'flow')?.dir;
  const problems: Problem[] = [];
  const srcs: SourceRead[] = [];
  const drawers = new Map<string, DrawerEntry>();
  const tools: Tool[] = [];
  const bodies: { file: string; body: string }[] = [];
  for (const s of sources) {
    let files: string[];
    try { files = listMd(s.dir, s.recursive); } catch (e) {
      srcs.push({ dir: s.dir, from: s.from, pages: 0, error: (e as NodeJS.ErrnoException).code ?? (e as Error).message });
      continue;
    }
    let pages = 0;
    for (const f of files) {
      let text: string;
      try { text = read(f); } catch { continue; }
      const p = parsePage(f, text, s.from);
      if (!p.chest) continue;
      pages++;
      problems.push(...p.problems);
      bodies.push({ file: f, body: p.body });
      if (p.drawer) {
        const was = drawers.get(p.drawer.id);
        if (was) problems.push({ file: f, reason: `duplicate drawer id "${p.drawer.id}" (also ${was.file}); this page is left out` });
        else drawers.set(p.drawer.id, { ...p.drawer, tools: [] });
      }
      if (p.tool) tools.push(p.tool);
    }
    srcs.push({ dir: s.dir, from: s.from, pages });
  }
  for (const t of tools) {
    const d = drawers.get(t.drawer);
    if (!d) { problems.push({ file: t.file, reason: `its drawer "${t.drawer}" has no drawer page (chest_drawer: ${t.drawer})` }); continue; }
    const was = d.tools.find((x) => x.id === t.id);
    if (was) { problems.push({ file: t.file, reason: `duplicate tool id "${t.id}" in drawer "${t.drawer}" (also ${was.file}); this page is left out` }); continue; }
    d.tools.push(t);
  }
  for (const d of drawers.values()) {
    if (d.default && !d.tools.some((t) => t.id === d.default)) problems.push({ file: d.file, reason: `default "${d.default}" names no tool of the drawer` });
    if (!d.tools.length) problems.push({ file: d.file, reason: 'the drawer has no tools' });
    d.tools = sortTools(d, d.tools);
  }
  for (const b of bodies) problems.push(...bodyProblems(b.file, b.body, flowDir, opts.repoRoot));
  // the sections each page pulls in (only the pages in the chest: a left-out page is reported for that already)
  const ctx = { flowDir, repoRoot: opts.repoRoot, read };
  const cache = new Map<string, string[]>();
  for (const d of drawers.values()) {
    for (const p of [d, ...d.tools]) {
      if (!p.uses.length) continue;
      const r = resolveUses(p.file, p.uses.map((u) => u.ref), ctx, cache);
      p.uses = r.uses;
      problems.push(...r.problems);
    }
  }
  const sorted = [...drawers.values()].sort((a, b) => (a.order ?? Infinity) - (b.order ?? Infinity) || a.name.localeCompare(b.name) || a.id.localeCompare(b.id));
  return { builtAt: new Date().toISOString(), sources: srcs, drawers: sorted, problems };
}

/** The [[wiki links]] of a body (embeds and links to other files than notes skipped): their target note names. */
export function wikiTargets(body: string): string[] {
  const out: string[] = [];
  for (const m of body.matchAll(/(!?)\[\[([^\]\n]+)\]\]/g)) {
    if (m[1]) continue; // an embed (a picture) can live anywhere
    // inside a table a Markdown editor writes the alias bar as \| : the backslash is not part of the note's name
    const target = m[2].split('|')[0].replace(/\\$/, '').split('#')[0].split('^')[0].trim();
    if (!target) continue; // a link to a heading of the same note
    const ext = path.extname(target).toLowerCase();
    if (/^\.[a-z][a-z0-9]{1,4}$/.test(ext) && ext !== '.md') continue; // [[file.pdf]] ("Film Flow v3.5" is a note)
    out.push(target);
  }
  return out;
}

/** The backticked paths under scripts/ or recipes/ of the harness repo a body names (inline spans and fenced code). */
export function repoPaths(body: string): string[] {
  const spans: string[] = [];
  const rest = body.replace(/^```[^\n]*\n([\s\S]*?)^```[ \t]*$/gm, (_, code: string) => { spans.push(code); return ''; });
  for (const m of rest.matchAll(/`([^`\n]+)`/g)) spans.push(m[1]);
  const out = new Set<string>();
  for (const s of spans) {
    for (const m of s.matchAll(/(?:^|[\s("'=]|hitchcock-harness\/)((?:scripts|recipes)\/[A-Za-z0-9._\-/]+)/g)) {
      const p = m[1].replace(/[.,;:)]+$/, '');
      if (p.endsWith('/')) continue;
      out.add(p);
    }
  }
  return [...out];
}

function bodyProblems(file: string, body: string, flowDir: string | undefined, repoRoot: string): Problem[] {
  const out: Problem[] = [];
  const links = wikiTargets(body);
  if (links.length && flowDir) {
    let names: Set<string>;
    try { names = new Set(readdirSync(flowDir).map((n) => n.toLowerCase())); } catch { names = new Set(); }
    for (const l of links) {
      const want = (l.toLowerCase().endsWith('.md') ? l : `${l}.md`).toLowerCase();
      if (names.has(want) || names.has(path.basename(want))) continue;
      out.push({ file, reason: `the link [[${l}]] resolves to no note in the flow folder (${flowDir})` });
    }
  }
  for (const p of repoPaths(body)) {
    const abs = path.join(repoRoot, p);
    let ok = existsSync(abs);
    if (ok) { try { statSync(abs); } catch { ok = false; } }
    if (!ok) out.push({ file, reason: `the path \`${p}\` is not in the harness repo (${repoRoot})` });
  }
  return out;
}

/** How many distinct pages have problems. */
export const pagesWithProblems = (c: Pick<Chest, 'problems'>): number => new Set(c.problems.map((p) => p.file)).size;
