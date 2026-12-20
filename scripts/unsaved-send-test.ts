// npx tsx scripts/unsaved-send-test.ts
// A message sent while the script or the story has unsaved edits saves them first (src/components/data/unsavedEdits.ts,
// the user): only the film named, only editors that hold unsaved text, each by its own save; a save that
// fails stops the rest and the message, saying why; each save that went through rides along as one chip whose words
// tell Alma the file on disk is the user's version (src/server/context.ts puts it in the context block). A quiet send
// (the message box) carries what the script save would have told her (re-time, the old and new words) and the save
// sends nothing of its own; a card's route keeps the save's own message. Drafts kept in this browser
// (src/components/data/drafts.ts) whose editor is not on screen are saved the same way when they are recent.
import { hasUnsaved, registerUnsaved, saveUnsavedFirst, savedEditChip, type FlushResult, type UnsavedEditor } from '../src/components/data/unsavedEdits';
import { buildContextBlock } from '../src/server/context';
import { keepScriptDraft, keepStoryDraft, loadScriptDraft, loadStoryDraft } from '../src/components/data/drafts';
import type { FilmState } from '../src/server/types';

// a browser's storage and the harness's two save routes, in memory
const store = new Map<string, string>();
(globalThis as unknown as { window: unknown }).window = { localStorage: { getItem: (k: string) => store.get(k) ?? null, setItem: (k: string, v: string) => { store.set(k, v); }, removeItem: (k: string) => { store.delete(k); } } };
type Answer = { status: number; body: unknown };
let answers: Answer[] = [];
const posted: { url: string; body: Record<string, unknown> }[] = [];
(globalThis as unknown as { fetch: unknown }).fetch = async (url: string, init?: { body?: string }) => {
  posted.push({ url, body: JSON.parse(init?.body ?? '{}') as Record<string, unknown> });
  const a = answers.shift() ?? { status: 500, body: { error: 'no answer set' } };
  return { ok: a.status < 300, status: a.status, json: async () => a.body };
};

let checks = 0;
function ok(what: string, cond: boolean, got?: unknown): void {
  checks++;
  if (!cond) { console.log(`FAIL · ${what}${got === undefined ? '' : ` · ${JSON.stringify(got).slice(0, 400)}`}`); process.exit(1); }
  console.log(`ok · ${what}`);
}

function editor(what: 'script' | 'story', o: { dirty?: boolean; result?: FlushResult; throws?: boolean } = {}): UnsavedEditor & { calls: number; quiet: boolean[] } {
  const ed = {
    what, calls: 0,
    file: (v?: string) => (what === 'script' ? 'assets/films/f/script.md' : `assets/films/f/story/${v ?? 'v1'}.md`),
    dirty: () => o.dirty ?? true,
    quiet: [] as boolean[],
    flush: async (quiet: boolean): Promise<FlushResult> => { ed.calls++; ed.quiet.push(quiet); if (o.throws) throw new Error('boom'); const r = o.result ?? { ok: true, version: 'v4' }; if (r.ok) o.dirty = false; return r; },
  };
  return ed;
}

async function main() {
  // the chip and its one sentence
  const c = savedEditChip('script', 'assets/films/f/script.md', 'v4');
  ok('the chip names the edit and the version', c.id === 'edited:script' && c.label === 'Your script edit, saved as v4', c);
  ok('its sentence: edited just before, saved, the file is theirs, change on top keeping their edits',
    /^The user edited the script on the Story page just before this message and it is now saved as v4 \(assets\/films\/f\/script\.md\): that file is the user's version, so make the change they ask for on top of it and keep their edits\.$/.test(c.ref ?? ''), c.ref);
  ok('one sentence', (c.ref ?? '').split(/\.\s/).length === 1, c.ref);
  const block = buildContextBlock({ film: 'f', page: '/films/f/story', pinned: 'Story · v3 draft', selected: [c] });
  ok('the context block carries the sentence to Alma', block.includes(c.ref!) && block.includes('"id":"edited:script"'), block);
  ok('a story chip names the story version file', savedEditChip('story', 'assets/films/f/story/v5.md', 'v5').ref!.includes('saved as v5 (assets/films/f/story/v5.md)'));

  // nothing unsaved: nothing saved, nothing added
  const clean = editor('script', { dirty: false });
  const r0 = await saveUnsavedFirst('f', { from: [clean] });
  ok('a clean editor is not saved and adds no chip', r0.ok && r0.chips.length === 0 && clean.calls === 0, r0);

  // both saved, in order, one chip each with the version each save answered
  const sc = editor('script', { result: { ok: true, version: 'v4' } });
  const st = editor('story', { result: { ok: true, version: 'v6' } });
  const r1 = await saveUnsavedFirst('f', { from: [sc, st] });
  ok('each dirty editor saved once', sc.calls === 1 && st.calls === 1);
  ok('one chip each, with its version and file', r1.ok && r1.chips.length === 2 && r1.chips[0].label === 'Your script edit, saved as v4' && r1.chips[1].ref!.includes('story/v6.md'), r1);

  // a save that fails: the message is held, the reason given, the editors after it untouched
  const bad = editor('script', { result: { ok: false, error: 'The harness server is not answering.' } });
  const after = editor('story');
  const r2 = await saveUnsavedFirst('f', { from: [bad, after] });
  ok('a failed save stops the send with its reason in one sentence', !r2.ok && r2.what === 'script' && r2.error === 'Your script edit could not be saved first (The harness server is not answering).', r2);
  ok('the editor after it is not saved', after.calls === 0);
  const r3 = await saveUnsavedFirst('f', { from: [editor('story', { throws: true })] });
  ok('a save that throws is a failed save too', !r3.ok && /\(boom\)/.test(r3.error), r3);

  // the registry: per film, only while registered
  ok('no editor, nothing unsaved', !hasUnsaved('film-a'));
  const a = editor('script');
  const off = registerUnsaved('film-a', 'script', a);
  ok('an editor with unsaved text is seen for its film', hasUnsaved('film-a'));
  ok('and not for another film', !hasUnsaved('film-b'));
  const rb = await saveUnsavedFirst('film-b');
  ok('a send to another film saves nothing', rb.ok && rb.chips.length === 0 && a.calls === 0, rb);
  const ra = await saveUnsavedFirst('film-a');
  ok('a send to its film saves it', ra.ok && ra.chips.length === 1 && a.calls === 1, ra);
  ok('saved: nothing unsaved any more', !hasUnsaved('film-a'));
  off();
  const gone = editor('script');
  registerUnsaved('film-a', 'script', gone)();
  ok('an editor taken off (unmounted) is not saved', !hasUnsaved('film-a') && gone.calls === 0);
  // a newer registration under the same id is not taken off by the older one's cleanup
  const first = editor('script'), second = editor('script');
  const offFirst = registerUnsaved('film-c', 'script', first);
  const offSecond = registerUnsaved('film-c', 'script', second);
  offFirst();
  ok('the older cleanup leaves the newer editor', hasUnsaved('film-c'));
  offSecond();
  ok('and the newer cleanup takes it off', !hasUnsaved('film-c'));

  // ---- quiet: the editor is asked to save without its own message; a card's route (not quiet) keeps it
  const q = editor('script');
  await saveUnsavedFirst('f', { from: [q], quiet: true });
  const nq = editor('script');
  await saveUnsavedFirst('f', { from: [nq] });
  ok('a quiet send asks for a quiet save; a card\'s route does not', q.quiet[0] === true && nq.quiet[0] === false);

  // ---- the chip of a script save carries what the save would have told Alma
  const changes = [{ scene: 'S2', kind: 'line', label: 'S2 line 4', old: 'Good. Then bring the lantern up to the lamp room.', new: 'Good. Then carry the lantern up to the lamp room.' }];
  const cs = savedEditChip('script', 'assets/films/f/script.md', 'v2', changes);
  ok('it says saved as v2, the user\'s version, the change on top keeping their edits',
    cs.ref!.startsWith('The user edited the script on the Story page just before this message and it is now saved as v2 (assets/films/f/script.md): that file is the user\'s version, so make the change they ask for on top of it and keep their edits; as part of that same change, '), cs.ref);
  ok('and to re-time and check the lines in that same change', /re-time S2 and the whole film and check the changed lines against the video filter/.test(cs.ref!), cs.ref);
  ok('with the old and new words', cs.ref!.includes('S2 line 4: "Good. Then carry the lantern up to the lamp room." (was "Good. Then bring the lantern up to the lamp room.")'), cs.ref);
  const card = savedEditChip('script', 'x', 'v3', [{ scene: 'S1', kind: 'card', label: 'Title card (after S1)', old: 'A', new: 'B' }]);
  ok('a card\'s change asks for its new words to be carried through', /carry the card’s new words wherever the script names them/.test(card.ref!) && !/re-time/.test(card.ref!), card.ref);
  const many = Array.from({ length: 12 }, (_, i) => ({ scene: 'S1', kind: 'line', label: `S1 line ${i + 1}`, old: 'o'.repeat(90), new: 'n'.repeat(90) }));
  const long = savedEditChip('script', 'x', 'v4', many);
  ok('a long list names only the places, so the chip stays short', long.ref!.length < 900 && long.ref!.includes('S1 line 12') && !long.ref!.includes('nnnnnnnnnn'), long.ref!.length);

  // ---- drafts kept in this browser, their editors not on screen
  const md = '# script\n';
  const film = (o: { locked?: boolean; story?: string; delivered?: boolean } = {}) => ({
    film: { slug: 'k', folder: 'assets/films/k', repo: '', status: o.delivered ? 'delivered' : 'active' },
    script: { current: 'v1', markdown: md, versions: [{ version: 'v1', locked: !!o.locked }], lines: [] },
    story: { current: 'v3', text: o.story ?? 'Saved story.', versions: [] },
  }) as unknown as Pick<FilmState, 'film' | 'script' | 'story'>;
  const edit = { scene: 'S2', index: 6, kind: 'line' as const, old: 'Old words.', new: 'New words.' };
  const now = Date.now();
  keepScriptDraft('k', { base: { version: 'v1', fingerprint: 'fp1' }, edits: [edit], at: now });
  ok('a kept script draft is unsaved work for its film (given the film)', hasUnsaved('k', film()) && !hasUnsaved('k'));
  ok('not when the script is locked now (it waits on the page)', !hasUnsaved('k', film({ locked: true })));
  posted.length = 0;
  answers = [{ status: 200, body: { version: 'v2', from: 'v1', changes: [{ ...edit, label: 'S2 line 4' }] } }];
  const k1 = await saveUnsavedFirst('k', { quiet: true, state: film() });
  ok('a quiet send saves it with notify: false, from the version it started from', posted.length === 1 && /\/api\/films\/k\/script$/.test(posted[0].url) && posted[0].body.notify === false && JSON.stringify(posted[0].body.base) === '{"version":"v1","fingerprint":"fp1"}', posted);
  ok('and the chip carries its words', k1.ok && k1.chips[0].ref!.includes('saved as v2 (assets/films/k/script.md)') && k1.chips[0].ref!.includes('"New words." (was "Old words.")'), k1);
  ok('saved: the kept draft is cleared', !loadScriptDraft('k'));
  keepScriptDraft('k', { base: { version: 'v1', fingerprint: 'fp1' }, edits: [edit], at: now });
  posted.length = 0;
  answers = [{ status: 200, body: { version: 'v2', changes: [edit] } }];
  await saveUnsavedFirst('k', { state: film() });
  ok('a card\'s route saves it with its own message (no notify: false)', posted.length === 1 && !('notify' in posted[0].body));
  // script.md changed since: an edit that still fits goes on top; one on a changed line is not guessed at
  keepScriptDraft('k', { base: { version: 'v1', fingerprint: 'fp1' }, edits: [edit], at: now });
  posted.length = 0;
  answers = [{ status: 409, body: { error: 'script.md changed', clash: { version: 'v2', fingerprint: 'fp2', edits: [{ ...edit, index: 7, status: 'applies' }] } } }, { status: 200, body: { version: 'v3', changes: [edit] } }];
  const k2 = await saveUnsavedFirst('k', { quiet: true, state: film() });
  ok('changed underneath, still fits: saved on top of the newer text, at its new place', k2.ok && posted.length === 2 && JSON.stringify(posted[1].body.base) === '{"version":"v2","fingerprint":"fp2"}' && (posted[1].body.edits as { index: number }[])[0].index === 7, posted);
  keepScriptDraft('k', { base: { version: 'v1', fingerprint: 'fp1' }, edits: [edit], at: now });
  answers = [{ status: 409, body: { error: 'script.md changed', clash: { version: 'v2', fingerprint: 'fp2', edits: [{ ...edit, status: 'changed', theirs: 'Hers.' }] } } }];
  const k3 = await saveUnsavedFirst('k', { quiet: true, state: film() });
  ok('changed on the same line: the send waits, the draft stays, the Script tab is named', !k3.ok && /open the Script tab to choose/.test(k3.error) && !!loadScriptDraft('k'), k3);
  keepScriptDraft('k', { base: { version: 'v1', fingerprint: 'fp1' }, edits: [edit], at: now - 13 * 3600 * 1000 });
  ok('a draft last typed in 13 hours ago is left on its page', !hasUnsaved('k', film()));
  keepScriptDraft('k');
  // the story's kept draft
  keepStoryDraft('k', { base: 'v3', text: 'Saved story.', at: now });
  ok('a story draft the same as the saved story is nothing to save', !hasUnsaved('k', film()));
  keepStoryDraft('k', { base: 'v3', text: 'My story.', at: now });
  ok('a different one is', hasUnsaved('k', film()) && !hasUnsaved('k', film({ delivered: true })));
  posted.length = 0;
  answers = [{ status: 200, body: { version: 'v4' } }];
  const k4 = await saveUnsavedFirst('k', { quiet: true, state: film() });
  ok('it is saved as the next story version, on top of a newer one if need be', posted.length === 1 && /\/story$/.test(posted[0].url) && posted[0].body.text === 'My story.' && posted[0].body.force === true && k4.ok && k4.chips[0].ref!.includes('saved as v4 (assets/films/k/story/v4.md)'), posted);
  ok('and its kept draft cleared', !loadStoryDraft('k'));
  // an editor on screen takes the place of its kind's kept draft
  keepStoryDraft('k', { base: 'v3', text: 'My story.', at: now });
  const shown = editor('story', { dirty: false });
  const offShown = registerUnsaved('k', 'story', shown);
  ok('with the story editor on screen and clean, the kept draft is not saved behind its back', !hasUnsaved('k', film()));
  offShown();
  keepStoryDraft('k');

  console.log(`\n${checks} checks passed`);
}
void main();
