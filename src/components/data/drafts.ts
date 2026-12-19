// The Story page's unsaved work, kept in this browser per film so it survives a tab switch, leaving the page and a
// reload (the user's version is never lost): the story's text (StoryEditor.tsx) and the script's
// line and card edits (ScriptPanel.tsx), each with the version it started from. Every access is in try/catch: in a
// private window the work lives in the page only. And the two saves themselves, as plain functions that do not need
// the editor on screen: the same POSTs the save controls make (each save is still the next version; nothing is
// written over). unsavedEdits.ts uses them to save a kept draft before a message when its editor is not shown.
import type { ScriptEdit } from '@/lib/script-edit';

/** The story being edited: `base` the version it started from, `at` when it was last typed in (ms). */
export interface StoryDraft { base?: string; text: string; at?: number }
/** The script's edits of one sitting: `base` the version and fingerprint of script.md they started from. */
export interface ScriptDraft { base: { version?: string; fingerprint: string }; edits: ScriptEdit[]; at?: number }

const storyKey = (film: string) => `hh-story-draft:${film}`;
const scriptKey = (film: string) => `hh-script-draft:${film}`;

function read<T>(key: string, ok: (v: T) => boolean): T | undefined {
  try {
    if (typeof window === 'undefined') return undefined;
    const v = JSON.parse(window.localStorage.getItem(key) ?? 'null') as T | null;
    return v && ok(v) ? v : undefined;
  } catch {
    return undefined;
  }
}
function write(key: string, v: unknown): void {
  try {
    if (typeof window === 'undefined') return;
    if (v === undefined) window.localStorage.removeItem(key);
    else window.localStorage.setItem(key, JSON.stringify(v));
  } catch { /* a private window, or full: the work lives in the page only */ }
}

export const loadStoryDraft = (film: string): StoryDraft | undefined => read<StoryDraft>(storyKey(film), (d) => typeof d.text === 'string');
export const keepStoryDraft = (film: string, d?: StoryDraft): void => write(storyKey(film), d);
export const loadScriptDraft = (film: string): ScriptDraft | undefined =>
  read<ScriptDraft>(scriptKey(film), (d) => !!d.base && typeof d.base.fingerprint === 'string' && Array.isArray(d.edits) && d.edits.length > 0);
export const keepScriptDraft = (film: string, d?: ScriptDraft): void => write(scriptKey(film), d && d.edits.length ? d : undefined);

export interface SavedChange { scene: string; kind?: string; label?: string; old?: string; new?: string }
/** A 409's body: script.md as it is now, and where each edit lands in it. */
interface Clash { version?: string; fingerprint: string; edits: (ScriptEdit & { status: string })[] }
export type ScriptSave = { ok: true; version: string; from?: string; changes: SavedChange[] } | { ok: false; status: number; error: string; clash?: Clash };

/** POST /api/films/<film>/script: the edits saved as the next version. `notify: false` when the save goes with a
 *  message to Alma that says it itself (the save then sends her no message of its own). */
export async function postScriptEdits(film: string, edits: ScriptEdit[], base: { version?: string; fingerprint: string }, notify = true): Promise<ScriptSave> {
  try {
    const r = await fetch(`/api/films/${film}/script`, { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ edits, base, ...(notify ? {} : { notify: false }) }) });
    const d = (await r.json().catch(() => ({}))) as { error?: string; version?: string; from?: string; changes?: SavedChange[]; clash?: Clash };
    if (r.ok && d.version) return { ok: true, version: d.version, from: d.from, changes: d.changes ?? edits };
    return { ok: false, status: r.status, error: d.error ?? `Not saved (${r.status})`, clash: d.clash };
  } catch {
    return { ok: false, status: 0, error: 'the harness server is not answering' };
  }
}

/** A kept script draft saved without its editor: when script.md changed since it began, each edit that still fits goes
 *  on top, as the page does; one on a line that changed there too is not guessed at (the Script tab asks). */
export async function saveScriptDraft(film: string, d: ScriptDraft, notify: boolean): Promise<ScriptSave> {
  const r = await postScriptEdits(film, d.edits, d.base, notify);
  if (r.ok || r.status !== 409 || !r.clash) return r;
  if (r.clash.edits.some((e) => e.status !== 'applies')) return { ok: false, status: 409, error: 'script.md changed and one of your lines changed there too: open the Script tab to choose which words stay' };
  const placed = r.clash.edits.map(({ scene, index, kind, part, old, new: nw }) => ({ scene, index, kind, ...(kind === 'card' ? { part } : {}), old, new: nw }));
  return postScriptEdits(film, placed, { version: r.clash.version, fingerprint: r.clash.fingerprint }, notify);
}

/** POST /api/films/<film>/story: the text saved as the next story version (on top of a newer one with `force`). */
export async function postStory(film: string, text: string, base: string | undefined, force: boolean): Promise<{ ok: true; version?: string } | { ok: false; status: number; error: string }> {
  try {
    const r = await fetch(`/api/films/${film}/story`, { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ text, base, force }) });
    const d = (await r.json().catch(() => ({}))) as { error?: string; version?: string };
    return r.ok ? { ok: true, version: d.version } : { ok: false, status: r.status, error: d.error ?? `Not saved (${r.status})` };
  } catch {
    return { ok: false, status: 0, error: 'The harness server is not answering. Your text is still here and in this browser.' };
  }
}
