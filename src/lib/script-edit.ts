// The script edited in place on the Story page (ASKS 64, 16 Nov 2026). Pure text functions, used by the server's
// save (src/server/actions/script.ts) and by the page (an earlier version's text, the story a script was written from,
// the fingerprint the save starts from). Nothing here reads or writes a file.
//
// What an edit may change, and nothing else: the words of one spoken line (inside its quotes) or of one direction
// (after its `[N s]`). The count and the order of the rows, who speaks, a line's delivery note and a direction's
// seconds stay as they are, because the line IDs (L01…, counted in film order), the cast and the timing follow them.
// A card (the title card, a card between scenes, an end card; src/lib/script-cards.ts) is edited the same way: the
// words of its first line or of the line under it, in place, and nothing else on its line ("it should be
// as editable as everything else that's in the script"). Its edit is kind 'card': `index` is its place among the
// version's cards, `part` 0 or 1 its line, `scene` the scene it is placed by.
// A save is the next script version: the version it replaces is copied word for word under "## Earlier drafts", and the
// new version note goes in front of the old one, which stays after it.
// Rows added and cut: an edit with `op`
// 'cut' takes a line or a direction out (found as a word edit is, by its place and its old words); one with `op` 'add'
// puts a new line (`speaker`, the name as the script writes it) or a new direction (`seconds`, its `[N s]`) before the
// scene's row `index` (the scene's row count: at its end), `old` being the words of the row it goes after ('' at the
// scene's start) so it finds its place when rows above it moved. Every index names a row of the text the save starts
// from. The rows are numbered again after the save as the kit numbers them (tools/lib/script_md.py): lines 1… and
// directions 1… within each scene, the spoken lines L01… across the film. A whole scene is not added or cut here.

import { spelt } from './person';
import { cardLineLabel, cardWordSpans, scriptCards, type ScriptCard } from './script-cards';

export type RowKind = 'line' | 'action';
export type EditKind = RowKind | 'card';
export interface Row {
  scene: string;          // "S2"
  index: number;          // place among the scene's rows (lines and directions), from 0
  kind: RowKind;
  n: number;              // a line: its number in the scene (1…); a direction: its number among the scene's directions
  speaker?: string;
  direction?: string;     // a line's delivery note, "(to the sea, not very loudly)"
  seconds?: string;       // a direction's "1" of `[1 s]`
  words: string;
  at: number;             // the row's line number in the whole file, from 0
}
export type EditOp = 'add' | 'cut';
export interface ScriptEdit {
  scene: string; index: number; kind: EditKind; /** a card's line: 0 its first, 1 the one under it */ part?: number; old: string; new: string;
  /** a row added or cut (above); none: the words of a row that stays */ op?: EditOp;
  /** an added line's speaker, as the script writes it ("KARL") */ speaker?: string;
  /** an added direction's seconds, the "2" of `[2 s]` */ seconds?: string;
}
export type EditStatus = 'applies' | 'changed' | 'gone';
export interface EditCheck extends ScriptEdit { status: EditStatus; at?: number; theirs?: string; label: string }

// the same two patterns as the page's rows (derive.ts sectionRows) and the reader's lines (read/script.ts LINE_RE)
export const ACTION_RE = /^`\[(\d+(?:\.\d+)?)\s*s\]`\s*(.*)$/;
export const ROW_LINE_RE = /^\*\*([^*]+?):?\*\*\s*(?:\*\(([^)]*)\)\*)?\s*:?\s*"(.*)"\s*$/;
export const READER_LINE_RE = /^\*\*([^*]+?):?\*\*\s*(?:\*\(([^)]*)\):?\*\s*:?)?\s*:?\s*"(.*)"\s*$/;

/** FNV-1a over the text: the same number on the server and in the browser, so a save can say what it started from. */
export function fingerprint(text: string): string {
  let h = 0x811c9dc5;
  for (let i = 0; i < text.length; i++) {
    h ^= text.charCodeAt(i);
    h = Math.imul(h, 0x01000193);
  }
  return `${(h >>> 0).toString(16).padStart(8, '0')}-${text.length}`;
}

/** Where the "## <name>" section is: the heading's line and the first line after it that is not in it. */
export function sectionSpan(lines: string[], heading: RegExp): { head: number; end: number } | undefined {
  const head = lines.findIndex((l) => heading.test(l));
  if (head < 0) return undefined;
  let end = lines.findIndex((l, i) => i > head && /^##\s/.test(l));
  if (end < 0) end = lines.length;
  return { head, end };
}

const SCRIPT_H = /^##\s+Script\s*$/;
const EARLIER_H = /^##\s+Earlier drafts/i;

/** The text the current draft is read from: its "## Script" section (with the heading), or, in a file without one, the
 *  whole file but its earlier drafts. A scene, a direction or a line kept under "## Earlier drafts" is never part of the
 *  current draft (v1's S6 showed on the Story page after v2 had merged it into S5). */
export function currentScriptText(markdown: string): string {
  const lines = markdown.split('\n');
  const span = sectionSpan(lines, SCRIPT_H);
  return span ? lines.slice(span.head, span.end).join('\n') : withoutEarlierDrafts(markdown);
}

/** The file without its "## Earlier drafts" section(s). */
export function withoutEarlierDrafts(markdown: string): string {
  const lines = markdown.split('\n');
  const out: string[] = [];
  let skip = false;
  for (const l of lines) {
    if (/^##\s/.test(l)) skip = EARLIER_H.test(l);
    if (!skip) out.push(l);
  }
  return out.join('\n');
}

/** The scenes of the current script: their ID and the line of their "### S<n>" heading, in file order. */
export function scriptSceneHeads(markdown: string): { scene: string; at: number }[] {
  const lines = markdown.split('\n');
  const span = sectionSpan(lines, SCRIPT_H);
  if (!span) return [];
  const out: { scene: string; at: number }[] = [];
  for (let i = span.head + 1; i < span.end; i++) {
    const h = /^###\s+(S\d+(?:\.\d+)?)\b/.exec(lines[i].trim());
    if (h) out.push({ scene: h[1], at: i });
  }
  return out;
}

/** The speakers a new line can have: the names the current script's lines are spoken by, in the order they first
 *  speak, then the ID table's speaking characters not yet heard, by the capitalised name the kit writes ("Sergeant
 *  HARRIS" → HARRIS). A character marked "(no lines)" is not offered. */
export function scriptSpeakers(markdown: string): string[] {
  const out: string[] = [];
  const add = (n: string) => { const t = n.trim(); if (t && !out.some((x) => spelt(x) === spelt(t))) out.push(t); };
  for (const r of scriptRows(markdown)) if (r.kind === 'line' && r.speaker) add(r.speaker);
  const lines = markdown.split('\n');
  const span = sectionSpan(lines, /^##\s+IDs\b/);
  if (span) {
    for (const l of lines.slice(span.head + 1, span.end)) {
      const c = l.trim().replace(/^\||\|$/g, '').split('|').map((x) => x.trim());
      if (!/^character/i.test(c[0] ?? '')) continue;
      // one cell per character ("| character | C02 | Captain HOLM, … |") or all of them in one ("C01 MAREN, … C02 Sergeant HOLM, …")
      for (const part of c.slice(1).join(' | ').split(/(?=\bC\d+[a-z]?\b)/)) {
        if (!/^C\d/.test(part) || /\(no lines?\b|\bno lines\b/i.test(part)) continue;
        const cell = part.replace(/^C\d+[a-z]?\b[\s|,]*/, '');
        const name = /\b([A-Z][A-Z'’-]+(?: [A-Z][A-Z'’-]+)*)\b/.exec(cell)?.[1];
        if (name && name.replace(/[^A-Z]/g, '').length >= 2) add(name);
        // a name the table has in small letters, whole ("lil bobby bob-bob"), as the kit would write it
        else { const whole = /^[^,(·;|]+/.exec(cell)?.[0].trim() ?? ''; if (!/^(?:an?|the|some|several|two|three|\d+)\s/i.test(whole) && SPEAKER_RE.test(whole)) add(whole.toUpperCase()); }
      }
    }
  }
  return out;
}

/** The rows of the current script ("## Script"), scene by scene, in file order. */
export function scriptRows(markdown: string): Row[] {
  const lines = markdown.split('\n');
  const span = sectionSpan(lines, SCRIPT_H);
  return span ? rowsIn(lines, span.head + 1, span.end) : [];
}

function rowsIn(lines: string[], from: number, to: number): Row[] {
  const out: Row[] = [];
  let scene: string | undefined;
  let index = 0, nl = 0, na = 0;
  for (let i = from; i < to; i++) {
    const t = lines[i].trim();
    const h = /^###\s+(S\d+(?:\.\d+)?)\b/.exec(t);
    if (h) { scene = h[1]; index = 0; nl = 0; na = 0; continue; }
    if (/^###\s/.test(t)) { scene = undefined; continue; }
    if (!scene) continue;
    const a = ACTION_RE.exec(t);
    if (a) { out.push({ scene, index: index++, kind: 'action', n: ++na, seconds: a[1], words: a[2], at: i }); continue; }
    const m = ROW_LINE_RE.exec(t);
    if (m) out.push({ scene, index: index++, kind: 'line', n: ++nl, speaker: m[1].trim(), direction: m[2]?.trim() || undefined, words: m[3], at: i });
  }
  return out;
}

/** The spoken lines as the reader numbers them (read/script.ts): speaker and words, in film order. */
export function readerLines(markdown: string): { speaker: string; text: string; scene?: string }[] {
  const lines = markdown.split('\n');
  const span = sectionSpan(lines, SCRIPT_H);
  if (!span) return [];
  const out: { speaker: string; text: string; scene?: string }[] = [];
  let scene: string | undefined;
  for (let i = span.head + 1; i < span.end; i++) {
    const l = lines[i].trim();
    const h = /^###\s+(S\d+(?:\.\d+)?[A-Za-z-]*)\b/.exec(l);
    if (h) scene = h[1];
    else if (/^###\s/.test(l)) scene = undefined;
    const m = READER_LINE_RE.exec(l);
    if (m) out.push({ speaker: m[1].trim(), text: m[3], scene });
  }
  return out;
}

/** The version note: the italic paragraph under "## Script" that starts with "*v<n>". */
export function versionNote(markdown: string): { line: number; text: string } | undefined {
  const lines = markdown.split('\n');
  const span = sectionSpan(lines, SCRIPT_H);
  if (!span) return undefined;
  for (let i = span.head + 1; i < span.end; i++) if (/^\*v\d/.test(lines[i].trim())) return { line: i, text: lines[i].trim() };
  return undefined;
}

/** The current version and whether it is locked, from the note's first words ("*v4, LOCKED …"). */
export function currentVersion(markdown: string): { version: string; locked: boolean } | undefined {
  const n = versionNote(markdown);
  const m = n && /^\*(v\d+(?:\.\d+)*)\b([\s\S]*)$/.exec(n.text);
  if (!m) return undefined;
  return { version: m[1], locked: /^[\s,;]*LOCKED/.test(m[2]) };
}

/** Every version the file names (the note's and the earlier drafts' headings). */
function namedVersions(markdown: string): Set<string> {
  const out = new Set<string>();
  const note = versionNote(markdown)?.text ?? '';
  // a story version the note names ("the settled story v7", "story/v7.md") is not a script version
  for (const m of note.matchAll(/\bv(\d+(?:\.\d+)*)\b/g)) if (!/\bstory(?:\s+|\/)$/i.test(note.slice(Math.max(0, m.index! - 7), m.index))) out.add(`v${m[1]}`);
  for (const m of markdown.matchAll(/^###\s+(v\d+(?:\.\d+)*)\b/gm)) out.add(m[1].toLowerCase());
  return out;
}

/** v1 → v2; v2.8 → v2.9; never a name the file already uses. */
export function nextVersion(markdown: string, current: string): string {
  const taken = namedVersions(markdown);
  const parts = current.slice(1).split('.').map(Number);
  for (;;) {
    parts[parts.length - 1] += 1;
    const v = `v${parts.join('.')}`;
    if (!taken.has(v)) return v;
  }
}

/** The text of an earlier version kept under "## Earlier drafts" ("### v1 (2026-11-16, as sent)"), without its heading. */
export function earlierText(markdown: string, version: string): string | undefined {
  const lines = markdown.split('\n');
  const span = sectionSpan(lines, EARLIER_H);
  if (!span) return undefined;
  const esc = version.replace(/\./g, '\\.');
  const head = lines.findIndex((l, i) => i > span.head && i < span.end && new RegExp(`^###\\s+${esc}\\b`, 'i').test(l.trim()));
  if (head < 0) return undefined;
  let end = lines.findIndex((l, i) => i > head && i < span.end && /^###\s+(v\d|Draft \d)/i.test(l.trim()));
  if (end < 0) end = span.end;
  return lines.slice(head + 1, end).join('\n').trim();
}

/** An earlier version's text as a script.md of its own, so the page reads its scenes the way it reads the current one. */
export function earlierAsScript(markdown: string, version: string): string | undefined {
  const t = earlierText(markdown, version);
  return t === undefined ? undefined : `## Script\n\n${t}\n`;
}

/** The story version the script was written from, as the script's own "## Story" heading or note names it
 *  ("## Story (the settled story, story/v7.md, …)"); undefined when it does not say. */
export function storyVersionOf(markdown?: string): string | undefined {
  if (!markdown) return undefined;
  const lines = markdown.split('\n');
  const span = sectionSpan(lines, /^##\s+Story\b/);
  if (!span) return undefined;
  const head = lines.slice(span.head, Math.min(span.end, span.head + 4)).join('\n');
  return /\bstory\/(v\d+)\.md\b/.exec(head)?.[1];
}

export const rowLabel = (r: Pick<Row, 'scene' | 'kind' | 'n'>): string => (r.kind === 'line' ? `${r.scene} line ${r.n}` : `${r.scene} direction ${r.n}`);
const clean = (w: string): string => w.replace(/\s+/g, ' ').trim();

/** Where each edit lands in this text: on its row as it was (applies), on a row someone else changed (changed: the
 *  newer words are `theirs`), or nowhere (gone: its row was cut or moved out of reach). A row is found by its scene and
 *  place; when the rows above it moved, by its old words, if they are in that scene exactly once. */
export function checkEdits(markdown: string, edits: ScriptEdit[]): EditCheck[] {
  const rows = scriptRows(markdown);
  const cards = edits.some((e) => e.kind === 'card') ? scriptCards(markdown) : [];
  const heads = edits.some((e) => e.op === 'add') ? new Set(scriptSceneHeads(markdown).map((h) => h.scene)) : undefined;
  return edits.map((e) => {
    if (e.kind === 'card') return checkCard(cards, e);
    if (e.op === 'add') return checkAdd(rows, heads!, e);
    const inScene = rows.filter((r) => r.scene === e.scene && r.kind === e.kind);
    const same = inScene.find((r) => r.index === e.index);
    if (same && clean(same.words) === clean(e.old)) return { ...e, status: 'applies', at: same.at, label: rowLabel(same) };
    const byWords = inScene.filter((r) => clean(r.words) === clean(e.old));
    if (byWords.length === 1) return { ...e, index: byWords[0].index, status: 'applies', at: byWords[0].at, label: rowLabel(byWords[0]) };
    if (same) return { ...e, status: 'changed', at: same.at, theirs: same.words, label: rowLabel(same) };
    return { ...e, status: 'gone', label: `${e.scene} ${e.kind === 'line' ? 'line' : 'direction'}` };
  });
}

/** A new row's place: before the scene's row `index`, after the row whose words are `old` (none: the scene's start).
 *  When the rows above moved, it follows those words, if they are in the scene once; with no such row, it is gone. */
function checkAdd(rows: Row[], heads: Set<string>, e: ScriptEdit): EditCheck {
  const label = `${e.scene} new ${e.kind === 'line' ? 'line' : 'direction'}`;
  if (!heads.has(e.scene)) return { ...e, status: 'gone', label };
  const all = rows.filter((r) => r.scene === e.scene);
  if (!clean(e.old)) return { ...e, index: 0, status: 'applies', label };
  if (e.index > 0 && e.index <= all.length && clean(all[e.index - 1].words) === clean(e.old)) return { ...e, status: 'applies', label };
  const byWords = all.filter((r) => clean(r.words) === clean(e.old));
  if (byWords.length === 1) return { ...e, index: byWords[0].index + 1, status: 'applies', label };
  return { ...e, status: 'gone', label };
}

/** The edit alone, without what a check adds to it (its status, place in the file, label): what a save sends. */
export function editOf(c: ScriptEdit): ScriptEdit {
  const { scene, index, kind, part, old, new: nw, op, speaker, seconds } = c;
  return { scene, index, kind, ...(kind === 'card' ? { part } : {}), old, new: nw, ...(op ? { op } : {}), ...(speaker !== undefined ? { speaker } : {}), ...(seconds !== undefined ? { seconds } : {}) };
}

/** A card's edit, found by its place among the cards and the line's words, or by the words alone if they are on one
 *  card only (cards above it came or went). */
function checkCard(cards: ScriptCard[], e: ScriptEdit): EditCheck {
  const part = e.part ?? 0;
  const same = cards[e.index];
  if (same && same.lines[part] !== undefined && clean(same.lines[part]) === clean(e.old)) return { ...e, part, status: 'applies', at: same.at, label: cardLineLabel(same, part) };
  const byWords = cards.map((c, i) => ({ c, i })).filter(({ c }) => c.lines[part] !== undefined && clean(c.lines[part]) === clean(e.old));
  if (byWords.length === 1) return { ...e, part, index: byWords[0].i, status: 'applies', at: byWords[0].c.at, label: cardLineLabel(byWords[0].c, part) };
  if (same && same.lines[part] !== undefined) return { ...e, part, status: 'changed', at: same.at, theirs: same.lines[part], label: cardLineLabel(same, part) };
  return { ...e, part, status: 'gone', label: 'a card' };
}

export class ScriptEditError extends Error {
  constructor(message: string, readonly status = 400) { super(message); }
}

export interface Applied { markdown: string; from: string; version: string; changes: (EditCheck & { status: 'applies' })[]; note: string }

/** One edit's words, checked: one line of text, not empty, nothing that would end the row early. */
export function checkWords(e: ScriptEdit): string {
  const w = clean(e.new);
  if (typeof e.new !== 'string' || !w) throw new ScriptEditError(e.kind === 'card' ? `${e.scene}: the new words are empty; to cut a card or its line, ask Alma` : `${e.scene}: the new words are empty; to cut a ${e.kind === 'line' ? 'line' : 'direction'}, remove it`);
  if (/[\r\n]/.test(e.new.trim())) throw new ScriptEditError(`${e.scene}: the new words run over more than one line; add a line for the rest`);
  if (w.length > 2000) throw new ScriptEditError(`${e.scene}: the new words are longer than 2,000 characters`);
  if (e.kind === 'card' && /[*"“”]/.test(w)) throw new ScriptEditError('a card\'s words cannot hold * or quotation marks: the script marks the card\'s lines with them; ask Alma');
  if (e.kind === 'action' && /^\*\*[^*]+\*\*/.test(w)) throw new ScriptEditError(`${e.scene}: a direction that starts with a speaker's name would read as a spoken line; add a line instead`);
  if (e.kind === 'action' && /^`?\[\d/.test(w)) throw new ScriptEditError(`${e.scene}: a direction's seconds are not changed on the page; ask Alma`);
  return w;
}

/** A speaker the script can write for a new line: a name of letters (of any alphabet), digits, spaces, dots, hyphens and apostrophes. */
export const SPEAKER_RE = /^[\p{L}\p{N}][\p{L}\p{M}\p{N}'’ .-]{0,39}$/u;
/** A new direction's seconds when none is given: Alma re-times it after the save. */
export const NEW_DIRECTION_SECONDS = '2';

/** The row a new line or direction is written as, the way the kit writes rows. */
export function newRowText(e: Pick<ScriptEdit, 'kind' | 'new' | 'speaker' | 'seconds'>): string {
  return e.kind === 'line' ? `**${clean(e.speaker ?? '')}:** "${clean(e.new)}"` : `\`[${e.seconds ?? NEW_DIRECTION_SECONDS} s]\` ${clean(e.new)}`;
}

/** One change in words, for the version note, Alma and the message's chip: `<where>: "<new>" (was "<old>")`, for a
 *  new row `<where> (<speaker>), new: "<words>"`, for a cut one `<where> (<speaker>), cut: "<words>"`. */
export function changeText(c: Pick<ScriptEdit, 'op' | 'kind' | 'old' | 'new' | 'speaker' | 'seconds'> & { label?: string; scene?: string }, clip: (t: string) => string = clean): string {
  const where = c.label ?? c.scene ?? '';
  if (c.op === 'add') return `${where}${c.kind === 'line' ? ` (${clean(c.speaker ?? '')})` : ` (${c.seconds ?? NEW_DIRECTION_SECONDS} s)`}, new: "${clip(c.new)}"`;
  if (c.op === 'cut') return `${where}${c.kind === 'line' && c.speaker ? ` (${clean(c.speaker)})` : ''}, cut: "${clip(c.old)}"`;
  return `${where}: "${clip(c.new)}" (was "${clip(c.old)}")`;
}

type Planned = { row: Row; cut?: false } | { add: EditCheck };

/** The whole save as text: the earlier version kept, the words swapped, the rows added and cut, the new note in front.
 *  All or nothing: any edit that does not apply, or a result that reads differently from the old file in anything but
 *  those changes, throws. */
export function applyEdits(markdown: string, edits: ScriptEdit[], opts: { date: string }): Applied {
  if (!edits.length) throw new ScriptEditError('nothing to save');
  const cur = currentVersion(markdown);
  if (!cur) throw new ScriptEditError('script.md has no version note under "## Script"', 409);
  if (cur.locked) throw new ScriptEditError(`script ${cur.version} is locked; to change a line, unlock it through Alma first`, 409);
  const seen = new Set<string>();
  for (const e of edits) {
    if (e.op && e.kind === 'card') throw new ScriptEditError('a card is added or cut through Alma');
    if (e.op === 'add') continue;
    // a row is changed once: its words, or cut
    const k = e.kind === 'card' ? `card:${e.index}:${e.part ?? 0}` : `row:${e.scene}:${e.index}`;
    if (seen.has(k)) throw new ScriptEditError(`${e.scene}: the same row is edited twice`);
    seen.add(k);
  }
  const checks = checkEdits(markdown, edits);
  const off = checks.find((c) => c.status !== 'applies');
  if (off) throw new ScriptEditError(`${off.label} is not as it was when you started`, 409);
  const changes = checks.filter((c) => c.op || clean(c.old) !== clean(c.new)) as Applied['changes'];
  if (!changes.length) throw new ScriptEditError('nothing changed');
  const wordChanges = changes.filter((c) => !c.op);
  const adds = changes.filter((c) => c.op === 'add');
  const cuts = changes.filter((c) => c.op === 'cut');
  for (const c of adds) {
    checkWords(c);
    if (c.kind === 'line' && !SPEAKER_RE.test(clean(c.speaker ?? ''))) throw new ScriptEditError(`${c.scene}: a new line needs its speaker, a name from the script`);
    if (c.kind === 'action' && c.seconds !== undefined && !/^\d{1,2}(\.\d)?$/.test(c.seconds)) throw new ScriptEditError(`${c.scene}: a new direction's seconds are a number like 2`);
  }
  // keyed by the row's line; a card's line by a negative key, as both of a card's lines sit on one line of the file
  const words = new Map(wordChanges.map((c) => [c.kind === 'card' ? -1 - (c.at! * 2 + (c.part ?? 0)) : c.at!, checkWords(c)]));

  const lines = markdown.split('\n');
  const before = scriptRows(markdown);
  const cardsBefore = scriptCards(markdown);
  const span = sectionSpan(lines, SCRIPT_H)!;
  const kept = lines.slice(span.head + 1, span.end).join('\n').trim();
  const heads = scriptSceneHeads(markdown);

  // what the rows will be, scene by scene: the old ones that stay (cut ones out), the new ones in their places
  const cutAt = new Set(cuts.map((c) => c.at!));
  const planned = new Map<string, Planned[]>();
  for (const h of heads) {
    const rows = before.filter((r) => r.scene === h.scene);
    const out: Planned[] = [];
    for (let i = 0; i <= rows.length; i++) {
      for (const a of adds) if (a.scene === h.scene && a.index === i) out.push({ add: a });
      if (i < rows.length && !cutAt.has(rows[i].at)) out.push({ row: rows[i] });
    }
    planned.set(h.scene, out);
  }
  // each change's place in the new version (a cut row: its place in the old one), numbered as the kit numbers rows
  const labelOf = new Map<EditCheck, string>();
  for (const [scene, list] of planned) {
    let nl = 0, na = 0;
    for (const p of list) {
      const kind = 'add' in p ? p.add.kind : p.row.kind;
      const n = kind === 'line' ? ++nl : ++na;
      const lbl = rowLabel({ scene, kind: kind as RowKind, n });
      if ('add' in p) labelOf.set(p.add, lbl);
      else { const w = wordChanges.find((c) => c.kind !== 'card' && c.at === p.row.at); if (w) labelOf.set(w, lbl); }
    }
  }
  for (const c of cuts) { const r = before.find((x) => x.at === c.at)!; labelOf.set(c, rowLabel(r)); c.speaker = r.speaker; }
  for (const c of changes) { const l = labelOf.get(c); if (l) c.label = l; }

  // 1. the words, in place: the rest of each row exactly as it was
  const wordsOf = (c: EditCheck): string => (c.op === 'add' ? clean(c.new) : words.get(c.kind === 'card' ? -1 - (c.at! * 2 + (c.part ?? 0)) : c.at!)!);
  // a card's words: both of its lines may change in one save; swapped from the end of the line so the spans hold
  const cardChanges = wordChanges.filter((c) => c.kind === 'card').sort((x, y) => x.at! - y.at! || (y.part ?? 0) - (x.part ?? 0));
  for (const c of cardChanges) {
    const raw = lines[c.at!];
    const spans = cardWordSpans(markdown.split('\n')[c.at!], cardsBefore[c.index]);
    const span = spans?.[c.part ?? 0];
    if (!span) throw new ScriptEditError(`${c.label}: its words were not found on its line; ask Alma for that change`);
    lines[c.at!] = `${raw.slice(0, span[0])}${wordsOf(c)}${raw.slice(span[1])}`;
  }
  for (const c of wordChanges) {
    if (c.kind === 'card') continue;
    const raw = lines[c.at!];
    const w = words.get(c.at!)!;
    if (c.kind === 'line') {
      // the words' opening quote comes after the speaker and the delivery note, which may hold quotes of its own
      // (*(the first "Maren!" from the gallery …)*: "Maren! …")
      const lead = /^\s*\*\*[^*]+?:?\*\*\s*(?:\*\([^)]*\):?\*)?\s*:?\s*(?=")/.exec(raw);
      const q1 = lead ? lead[0].length : raw.indexOf('"');
      const q2 = raw.lastIndexOf('"');
      lines[c.at!] = `${raw.slice(0, q1 + 1)}${w}${raw.slice(q2)}`;
    } else {
      const m = /^(\s*`\[[^\]]*\]`\s*)/.exec(raw)!;
      lines[c.at!] = `${m[1]}${w}`;
    }
  }

  // 2. the rows cut and added, from the bottom up so every place above holds: a cut row's line goes; a new row goes in
  // on the line of the row it comes before (at the scene's end, after its last row; in a scene with none, under its heading)
  const note = versionNote(markdown)!;
  type Step = { pos: number; cut: boolean; seq: number; text?: string };
  const steps: Step[] = cuts.map((c, i) => ({ pos: c.at!, cut: true, seq: i }));
  adds.forEach((a, i) => {
    const rows = before.filter((r) => r.scene === a.scene);
    const head = heads.find((h) => h.scene === a.scene)!;
    const pos = a.index < rows.length ? rows[a.index].at : rows.length ? rows[rows.length - 1].at + 1 : head.at + 1;
    steps.push({ pos, cut: false, seq: i, text: newRowText(a) });
  });
  // the same place: the cut first (it is the old row there), then the new rows, the last one first so they read in order
  steps.sort((x, y) => y.pos - x.pos || (x.cut === y.cut ? y.seq - x.seq : x.cut ? -1 : 1));
  for (const st of steps) {
    if (st.pos <= note.line) throw new ScriptEditError('a row would land above the version note; ask Alma for that change');
    if (st.cut) lines.splice(st.pos, 1);
    else lines.splice(st.pos, 0, st.text!);
  }

  // 3. the new note in front of the old one (the old one stays whole after it)
  const version = nextVersion(markdown, cur.version);
  const said = changes.map((c) => (c.op ? changeText({ ...c, new: wordsOf(c) }) : `${c.label}${c.kind === 'line' ? ` (${before.find((r) => r.at === c.at)?.speaker ?? ''})` : ''}: "${wordsOf(c)}" (was "${clean(c.old)}")`)).join('; ');
  const newNote = `*${version}, draft. ${opts.date}: the user's edit on the Story page, word for word: ${said}. ${note.text.replace(/^\*|\*$/g, '')}*`;
  lines[note.line] = lines[note.line].replace(note.text, newNote);

  // 4. the version it replaces, word for word, under "## Earlier drafts", newest first
  const entry = [`### ${cur.version} (${opts.date}, as sent)`, '', kept, ''];
  const earlier = sectionSpan(lines, EARLIER_H);
  if (earlier) {
    let at = earlier.head + 1;
    while (at < earlier.end && !lines[at].trim()) at++;
    if (/^none yet\.?$/i.test(lines[at]?.trim() ?? '')) { lines.splice(at, 1); }
    lines.splice(earlier.head + 1, 0, '', ...entry);
  } else {
    while (lines.length && !lines[lines.length - 1].trim()) lines.pop();
    lines.push('', '## Earlier drafts', '', ...entry);
  }
  let out = lines.join('\n').replace(/\n{3,}(?=### )/g, '\n\n');
  if (!out.endsWith('\n')) out += '\n';

  // 5. the result reads as the old file did, but for the changes: the same scenes, and in each the rows planned above
  const after = scriptRows(out);
  const want = heads.flatMap((h) => planned.get(h.scene)!.map((p) => ('add' in p
    ? { scene: h.scene, kind: p.add.kind as RowKind, speaker: p.add.kind === 'line' ? clean(p.add.speaker ?? '') : undefined, direction: undefined, seconds: p.add.kind === 'action' ? p.add.seconds ?? NEW_DIRECTION_SECONDS : undefined, words: clean(p.add.new) }
    : { ...p.row, words: words.get(p.row.at) ?? p.row.words })));
  const sameShape = after.length === want.length && after.every((r, i) => r.scene === want[i].scene && r.kind === want[i].kind && r.speaker === want[i].speaker && r.direction === want[i].direction && r.seconds === want[i].seconds);
  if (!sameShape) throw new ScriptEditError('the changes would not read back as the script\'s rows; ask Alma for that change');
  for (let i = 0; i < after.length; i++) if (clean(after[i].words) !== clean(want[i].words)) throw new ScriptEditError(`${rowLabel(after[i])} would not read as written; ask Alma for that change`);
  if (scriptSceneHeads(out).map((h) => h.scene).join() !== heads.map((h) => h.scene).join()) throw new ScriptEditError('the changes would change the script\'s scenes; ask Alma for that change');
  // the cards read as they did, in the same places and lengths, but for the changed words; one inside a scene whose rows
  // were added or cut keeps its row but may be named by another number ("after line 2" → "after line 3")
  const touched = new Set([...adds, ...cuts].map((c) => c.scene));
  const cardsAfter = scriptCards(out);
  if (cardsAfter.length !== cardsBefore.length) throw new ScriptEditError('the changes would change the script\'s cards; ask Alma for that change');
  for (let i = 0; i < cardsAfter.length; i++) {
    const a = cardsAfter[i], b = cardsBefore[i];
    const moves = b.place.in !== undefined && touched.has(b.place.in);
    if (a.kind !== b.kind || (!moves && a.where !== b.where) || a.seconds !== b.seconds || a.lines.length !== b.lines.length) throw new ScriptEditError(`${cardLineLabel(b, 0)}: the changes would change the card's place or length; ask Alma for that change`);
    for (let k = 0; k < b.lines.length; k++) {
      const c = cardChanges.find((x) => x.index === i && (x.part ?? 0) === k);
      if (clean(a.lines[k]) !== clean(c ? wordsOf(c) : b.lines[k])) throw new ScriptEditError(`${cardLineLabel(b, k)} would not read as written; ask Alma for that change`);
    }
  }
  // the spoken lines as the reader counts them (L01… across the film): the old ones but the cut, the new ones in
  const rl0 = readerLines(markdown), rl1 = readerLines(out);
  const gone = rl0.slice();
  for (const c of cuts.filter((x) => x.kind === 'line')) { const j = gone.findIndex((l) => l.scene === c.scene && clean(l.text) === clean(c.old)); if (j >= 0) gone.splice(j, 1); }
  const rest = rl1.slice();
  for (const a of adds.filter((x) => x.kind === 'line')) { const j = rest.findIndex((l) => l.scene === a.scene && clean(l.text) === clean(a.new) && l.speaker === clean(a.speaker ?? '')); if (j >= 0) rest.splice(j, 1); }
  const addedLines = adds.filter((x) => x.kind === 'line').length, cutLines = cuts.filter((x) => x.kind === 'line').length;
  if (rl1.length !== rl0.length - cutLines + addedLines || gone.length !== rest.length || gone.some((l, i) => l.speaker !== rest[i].speaker || l.scene !== rest[i].scene)) throw new ScriptEditError('the changes would change the spoken lines\' count or speakers otherwise than asked; ask Alma for that change');
  const nv = currentVersion(out);
  if (nv?.version !== version || nv.locked) throw new ScriptEditError('the new version note does not read back');
  if (earlierText(out, cur.version)?.trim() !== kept) throw new ScriptEditError(`${cur.version} would not be kept word for word`);
  return { markdown: out, from: cur.version, version, changes, note: newNote };
}

/** What Alma is told after a save (recipes/story.md, "When the user edits the script on the page"). */
export const SCRIPT_EDITED_KIND = 'script-edited';
export function scriptEditedMessage(a: Pick<Applied, 'from' | 'version' | 'changes'>, rel: string): string {
  const scenes = [...new Set(a.changes.filter((c) => c.kind !== 'card').map((c) => c.scene))];
  const cards = a.changes.some((c) => c.kind === 'card');
  const rowsMoved = a.changes.some((c) => c.op);
  return [
    `<harness-action kind="${SCRIPT_EDITED_KIND}" version="${a.version}" from="${a.from}"/> The user edited the script on the Story page and saved it as ${a.version}: ${rel}. ${a.from} is kept word for word under "## Earlier drafts".`,
    '',
    'What changed, word for word:',
    ...a.changes.map((c) => `- ${changeText(c)}`),
    ...(rowsMoved ? ['', `Rows were added or cut: a new row is named by its place in ${a.version}, a cut one by its place in ${a.from}. The rows after them are numbered again (lines and directions within each scene, the spoken lines L01… across the film); a new direction has the seconds shown, for you to re-time.`] : []),
    '',
    `Yours, as recipes/story.md says: ${scenes.length ? `re-time ${scenes.join(', ')} and the whole film, check the changed lines against the video filter, ` : ''}${rowsMoved ? 'bring each changed scene\'s own notes and table in line with its rows (the line count, "What each wants", a new speaker in the cast), ' : ''}${cards ? 'carry the card\'s new words wherever the script names them (the timing table\'s card row, a note), ' : ''}fix any quote of the old words in the audit, and say in the thread whether the script now differs from the settled story. Finish ${a.version} in place: this is not a new version.`,
  ].join('\n');
}

/** The "words" cell of each generation's own timing table ("| S2 | 6 | 56 | …"), under its "### S<n>" heading in the
 *  current script: what the timing was written for. The page compares it with the words it counts now. */
export function sceneTableWords(markdown?: string): Record<string, number> {
  const out: Record<string, number> = {};
  if (!markdown) return out;
  const lines = markdown.split('\n');
  const span = sectionSpan(lines, SCRIPT_H);
  if (!span) return out;
  let scene: string | undefined;
  let col = -1;
  for (let i = span.head + 1; i < span.end; i++) {
    const t = lines[i].trim();
    const h = /^###\s+(S\d+(?:\.\d+)?)\b/.exec(t);
    if (h) { scene = h[1]; col = -1; continue; }
    if (/^###\s/.test(t)) { scene = undefined; continue; }
    if (!scene || !t.startsWith('|')) continue;
    const cells = t.replace(/^\||\|$/g, '').split('|').map((c) => c.trim());
    if (col < 0) { col = cells.findIndex((c) => /^words$/i.test(c)); continue; }
    if ((cells[0] === scene || cells[0]?.startsWith(`${scene} `)) && col >= 0) { const n = Number(cells[col]); if (Number.isFinite(n)) out[scene] = n; }
  }
  return out;
}

/** The rows of the script's ID table of one kind ("location", "character"): their ID and what it is. */
export function idRows(markdown: string | undefined, what: 'character' | 'location' | 'prop'): { id: string; name: string }[] {
  if (!markdown) return [];
  const lines = markdown.split('\n');
  const span = sectionSpan(lines, /^##\s+IDs\b/);
  if (!span) return [];
  return lines.slice(span.head + 1, span.end).map((l) => l.trim().replace(/^\||\|$/g, '').split('|').map((c) => c.trim()))
    .filter((c) => c[0]?.toLowerCase() === what && /^[CLP]\d/.test(c[1] ?? '')).map((c) => ({ id: c[1], name: (c[2] ?? '').split(/[,:(]/)[0].trim() }));
}
