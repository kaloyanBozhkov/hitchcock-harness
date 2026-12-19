// The user's unsaved edits on a film's Story page, saved before a message to that film's Alma goes (a message after a
// change means that changed script is the one meant). Each editor that holds unsaved text
// (the story, the script's lines and cards: StoryEditor.tsx, ScriptPanel.tsx) registers here while it is on screen,
// with a `flush` that saves through its own save control's path (the same POST, so each save is still the next
// version and nothing is written over). An editor not on screen (another tab of the Story page, another page of the
// film) may still have a draft kept in this browser (drafts.ts): that is saved the same way, without the editor, when
// it was typed in the last 12 hours (an older one waits on its page, where it shows as "Your edit · not saved").
//
// The message box (Composer.tsx) and the pages that send as the user (release/AskAlma.tsx) call `saveUnsavedFirst`
// with `quiet`: a script save then sends Alma no message of its own, and the one message carries it, as a chip whose
// words tell her the file is now the user's version, to make the asked change on top of it keeping their edits, and to
// re-time and check the lines in that same change (one turn, not two). A card's answer and Done picking go by routes
// with no context to carry that, so there the script save keeps its own message (two turns). When a save fails the
// message does not go, and the user's text and message both stay where they were. Only the film named is touched.
import type { Chip, FilmState } from '@/server/types';
import { repoPath } from '@/components/lib/format';
import { changeText, type ScriptEdit } from '@/lib/script-edit';
import { keepScriptDraft, keepStoryDraft, loadScriptDraft, loadStoryDraft, postStory, saveScriptDraft, type SavedChange } from './drafts';

/** What an editor's own save answered: the version it made (and the script's changes), or why it did not save. */
export type FlushResult = { ok: true; version?: string; changes?: SavedChange[] } | { ok: false; error: string };

export interface UnsavedEditor {
  /** "the script" or "the story": named in the note to Alma and in a refusal. */
  what: 'script' | 'story';
  /** The file the save writes, as Alma knows it (assets/films/<film>/script.md, …/story/v4.md). */
  file: (version?: string) => string;
  /** True while the editor holds text the user has not saved. */
  dirty: () => boolean;
  /** Saves it the way the save control does; `quiet`: the save sends Alma no message of its own. */
  flush: (quiet: boolean) => Promise<FlushResult>;
}

/** A kept draft is saved without its editor only when it was typed in this recently. */
export const DRAFT_FRESH_MS = 12 * 3600 * 1000;

const editors = new Map<string, Map<string, UnsavedEditor>>();

/** An editor on screen for `film`; the returned function takes it off again (on unmount). */
export function registerUnsaved(film: string, id: string, ed: UnsavedEditor): () => void {
  const m = editors.get(film) ?? editors.set(film, new Map()).get(film)!;
  m.set(id, ed);
  return () => { if (m.get(id) === ed) m.delete(id); if (!m.size) editors.delete(film); };
}

/** The film as the page has it, enough to tell whether a kept draft still holds unsaved work. */
type Film = Pick<FilmState, 'film' | 'script' | 'story'>;
const fileOf = (s: Film, rel: string) => repoPath(s.film.folder, s.film.repo, rel);

/** The drafts kept in this browser whose editors are not on screen, as editors that save without them. */
function keptEditors(film: string, s: Film | undefined, mounted: Set<string>, now = Date.now()): UnsavedEditor[] {
  if (!s) return [];
  const out: UnsavedEditor[] = [];
  const fresh = (at?: number) => at !== undefined && now - at < DRAFT_FRESH_MS;
  const scriptLocked = !!s.script?.versions.find((v) => v.version === s.script?.current)?.locked;
  if (!mounted.has('story') && s.film.status !== 'delivered' && !scriptLocked) {
    const d = loadStoryDraft(film);
    if (d && d.text.trim() && d.text.trim() !== (s.story?.text ?? '').trim() && fresh(d.at)) {
      out.push({
        what: 'story', file: (v) => fileOf(s, `story/${v ?? 'v1'}.md`), dirty: () => true,
        // on top of a newer version if Alma wrote one meanwhile, as the page's "Save mine as" does (nothing is lost)
        flush: async () => { const r = await postStory(film, d.text, d.base, true); if (r.ok) keepStoryDraft(film); return r.ok ? { ok: true, version: r.version } : { ok: false, error: r.error }; },
      });
    }
  }
  if (!mounted.has('script') && s.script && !scriptLocked) {
    const d = loadScriptDraft(film);
    if (d && fresh(d.at)) {
      out.push({
        what: 'script', file: () => fileOf(s, 'script.md'), dirty: () => true,
        flush: async (quiet) => { const r = await saveScriptDraft(film, d, !quiet); if (r.ok) keepScriptDraft(film); return r.ok ? { ok: true, version: r.version, changes: r.changes } : { ok: false, error: r.error }; },
      });
    }
  }
  return out;
}

function all(film: string, s?: Film): UnsavedEditor[] {
  const m = editors.get(film);
  const on = [...(m?.values() ?? [])];
  return [...on, ...keptEditors(film, s, new Set(on.map((e) => e.what)))];
}

/** True when the film has unsaved Story-page work now: an editor on screen, or (with the film) a draft kept for it. */
export const hasUnsaved = (film: string, s?: Film): boolean => all(film, s).some((e) => e.dirty());

export const savedEditChipId = (what: string) => `edited:${what}`;

const clip = (t?: string, n = 120) => { const w = (t ?? '').replace(/\s+/g, ' ').trim(); return w.length > n ? `${w.slice(0, n - 1)}…` : w; };

/** The chip that goes with the message after a save: a short label in the thread, and for Alma the words of what the
 *  save would have told her itself. A script save's changes, when given, are named with their old and new words
 *  (only their places once that grows long). */
export function savedEditChip(what: 'script' | 'story', file: string, version?: string, changes?: SavedChange[]): Chip {
  const v = version ? ` as ${version}` : '';
  const head = `The user edited the ${what} on the Story page just before this message and it is now saved${v} (${file}): that file is the user's version, so make the change they ask for on top of it and keep their edits`;
  if (what !== 'script' || !changes?.length) return { id: savedEditChipId(what), label: `Your ${what} edit, saved${v}`, ref: `${head}.` };
  const scenes = [...new Set(changes.filter((c) => c.kind !== 'card').map((c) => c.scene))];
  const cards = changes.some((c) => c.kind === 'card');
  const rows = changes.some((c) => c.op);
  const todo = [scenes.length ? `re-time ${scenes.join(', ')} and the whole film and check the changed lines against the video filter` : '', rows ? 'bring each changed scene’s notes and table in line with the lines and directions added or cut' : '', cards ? 'carry the card’s new words wherever the script names them' : ''].filter(Boolean).join(', and ');
  const words = changes.map((c) => changeText({ ...c, kind: c.kind as ScriptEdit['kind'], old: c.old ?? '', new: c.new ?? '' }, (t) => clip(t))).join('; ');
  const named = words.length <= 700 ? words : changes.map((c) => c.label ?? c.scene).join(', ');
  return { id: savedEditChipId(what), label: `Your ${what} edit, saved${v}`, ref: `${head}; as part of that same change, ${todo}. Their edits: ${named}.` };
}

/** Saves every unsaved edit of `film`, in turn, before a message goes: the editors on screen, then (given the film's
 *  state) the drafts kept for editors that are not. `quiet`: the message carries what each save would tell Alma (a
 *  chip per save), so the saves send none of their own. `ok` with the chips; or the first refusal in one sentence for
 *  the user (the saves before it stay saved, and their pages say so). */
export async function saveUnsavedFirst(film: string, opts: { quiet?: boolean; state?: Film; from?: Iterable<UnsavedEditor> } = {}): Promise<{ ok: true; chips: Chip[] } | { ok: false; error: string; what: 'script' | 'story' }> {
  const chips: Chip[] = [];
  for (const ed of [...(opts.from ?? all(film, opts.state))]) {
    if (!ed.dirty()) continue;
    let r: FlushResult;
    try { r = await ed.flush(!!opts.quiet); } catch (e) { r = { ok: false, error: e instanceof Error ? e.message : String(e) }; }
    if (!r.ok) return { ok: false, what: ed.what, error: `Your ${ed.what} edit could not be saved first (${r.error.replace(/[.\s]+$/, '')}).` };
    chips.push(savedEditChip(ed.what, ed.file(r.version), r.version, r.changes));
  }
  return { ok: true, chips };
}
