// A chest page's `uses`: the sections of other notes a drawer or a tool pulls in at print time, so the
// reader gets the one passage it needs and the rule keeps its one home. A reference is "<Note name>#<Heading text>"
// (a flow note by its file name without .md) or "<path>.md#<Heading>" (a file of the harness repo, from its root).
// The section runs from its heading line to just before the next heading of the same or a higher level; its own
// heading line is dropped, nothing inside it is. chest/README.md explains the field and its guards.
import { readdirSync } from 'node:fs';
import path from 'node:path';
import { splitFrontMatter, splitRef, type Problem } from './pages';

export { splitRef };

export interface Use {
  /** The reference as written. */
  ref: string;
  /** The note's name (or the repo path) as written, before the #. */
  note: string;
  /** The heading as written after the #; once found, as the note writes it. */
  heading: string;
  /** The file the section was read from. */
  file?: string;
  words?: number;
  /** The section's text, without its heading line; left out when the reference did not resolve. */
  text?: string;
  /** Why it did not resolve, or what is wrong with it. */
  problem?: string;
}

/** Over this, one pulled-in section is a --check problem (it is still printed). */
export const MAX_SECTION_WORDS = 600;
/** Over this, a page's pulled-in sections together are a --check problem. */
export const MAX_PAGE_WORDS = 1500;

/** A heading's text for matching: whitespace collapsed, trailing punctuation dropped, case ignored. */
export const normHeading = (s: string): string => s.replace(/\s+/g, ' ').trim().replace(/[\s.,;:!?…]+$/u, '').toLowerCase();

const HEADING_RE = /^ {0,3}(#{1,6})(?:[ \t]+(.*?))?(?:[ \t]+#+)?[ \t]*$/;
const FENCE_RE = /^ {0,3}(`{3,}|~{3,})/;

export interface Heading { line: number; level: number; text: string }

/** The ATX headings of a note's body (those inside fenced code skipped). */
export function headingsOf(lines: string[]): Heading[] {
  const out: Heading[] = [];
  let fence: string | null = null;
  lines.forEach((l, i) => {
    const f = FENCE_RE.exec(l);
    if (f) {
      if (!fence) fence = f[1][0].repeat(f[1].length);
      else if (f[1][0] === fence[0] && f[1].length >= fence.length) fence = null;
      return;
    }
    if (fence) return;
    const m = HEADING_RE.exec(l);
    if (m) out.push({ line: i, level: m[1].length, text: (m[2] ?? '').trim() });
  });
  return out;
}

/** The section under `heading` in a note's text (front matter skipped, any line ends): its heading as written, its
 *  text without the heading line (blank lines at its ends trimmed), and how many headings had that text. */
export function sectionOf(noteText: string, heading: string): { heading: string; text: string; count: number } | undefined {
  const lines = splitFrontMatter(noteText).body.split('\n');
  const hs = headingsOf(lines);
  const want = normHeading(heading);
  const hits = hs.filter((h) => normHeading(h.text) === want);
  if (!hits.length) return undefined;
  const h = hits[0];
  const next = hs.find((x) => x.line > h.line && x.level <= h.level);
  const body = lines.slice(h.line + 1, next ? next.line : lines.length).join('\n').replace(/^(?:[ \t]*\n)+/, '').replace(/\s+$/, '');
  return { heading: h.text, text: body, count: hits.length };
}

export const wordCount = (s: string): number => (s.match(/\S+/g) ?? []).length;

/** A repo path reference: it has a / or ends in .md. */
const isPathRef = (note: string): boolean => note.includes('/') || note.toLowerCase().endsWith('.md');

export interface UsesContext {
  flowDir?: string;
  repoRoot: string;
  read: (file: string) => string;
}

/** Resolves the references of one page (in order), with that page's problems. */
export function resolveUses(pageFile: string, refs: string[], ctx: UsesContext, notesCache = new Map<string, string[]>()): { uses: Use[]; problems: Problem[] } {
  const problems: Problem[] = [];
  const bad = (ref: string, reason: string) => problems.push({ file: pageFile, reason: `uses "${ref}": ${reason}` });
  const flowNames = (): string[] => {
    const k = `dir:${ctx.flowDir ?? ''}`;
    if (!notesCache.has(k)) { try { notesCache.set(k, ctx.flowDir ? readdirSync(ctx.flowDir) : []); } catch { notesCache.set(k, []); } }
    return notesCache.get(k)!;
  };
  const uses: Use[] = [];
  let total = 0;
  for (const ref of refs) {
    const { note, heading } = splitRef(ref);
    const u: Use = { ref, note, heading: heading ?? '' };
    uses.push(u);
    const fail = (why: string) => { u.problem = why; bad(ref, why); };
    if (heading === undefined || !heading) { fail('names no section (no #<heading>): a reference pulls in one section, never a whole note'); continue; }
    if (!note) { fail('names no note before the #'); continue; }
    let file: string | undefined;
    if (isPathRef(note)) {
      const abs = path.resolve(ctx.repoRoot, note);
      if (!abs.startsWith(path.resolve(ctx.repoRoot) + path.sep)) { fail(`the path "${note}" is outside the harness repo`); continue; }
      file = abs;
    } else {
      const want = `${note}.md`.toLowerCase();
      const name = flowNames().find((n) => n.toLowerCase() === want);
      if (!name || !ctx.flowDir) { fail(`no note "${note}" in the flow folder (${ctx.flowDir ?? 'none'})`); continue; }
      file = path.join(ctx.flowDir, name);
    }
    let text: string;
    try { text = ctx.read(file); } catch { fail(isPathRef(note) ? `no file "${note}" in the harness repo (${ctx.repoRoot})` : `the note could not be read: ${file}`); continue; }
    u.file = file;
    const s = sectionOf(text, heading);
    if (!s) { fail(`no heading "${heading}" in ${file}`); continue; }
    u.heading = s.heading;
    u.text = s.text;
    u.words = wordCount(s.text);
    total += u.words;
    if (s.count > 1) { u.problem = `heading is not unique (${s.count} headings "${s.heading}" in ${file}); the first is pulled in`; bad(ref, u.problem); }
    if (u.words > MAX_SECTION_WORDS) bad(ref, `pulls in ${u.words} words: the section is too long to pull whole; give it sub-headings`);
  }
  if (total > MAX_PAGE_WORDS) problems.push({ file: pageFile, reason: `uses: the pulled-in sections total ${total} words, over ${MAX_PAGE_WORDS.toLocaleString('en-US')}: pull in fewer or smaller sections` });
  return { uses, problems };
}
