// npx tsx scripts/card-test.ts
// The card commands: a card added at the top of its
// section (a new section when none has the heading) and read by the feed's parser exactly as written; its words set;
// each kind of answer in show.md's shape, the harness's recorded press used when no option is given; the three ways to
// close; the refusals (bad id, bad shape, an asking card without an id, a duplicate id, an "at" that is no place, a
// file outside the film or missing, an option the card does not have, an answer twice); and the command itself on a
// film in a temp folder (deleted after): a dry run writes nothing, a write changes only review/cards.json, in its own
// indent; a card tied to an experiment (its files in the experiment's folder). Never touches a real film.
import assert from 'node:assert/strict';
import { execFileSync } from 'node:child_process';
import { mkdirSync, mkdtempSync, readdirSync, readFileSync, rmSync, writeFileSync } from 'node:fs';
import os from 'node:os';
import path from 'node:path';
import { addCard, answerCard, CardEditError, closeCard, findCard, rawCards, recordText, setText, type CardRecord } from '../src/server/actions/cardEdit';
import { cardsOf } from '../src/server/films/read/feed';

const NOW = '2026-12-09T10:00:00Z';
const base = (): CardRecord => ({
  title: 'X',
  sections: [
    { heading: 'S5 · takes · 8 Dec', cards: [
      { type: 'videos', id: 'ASK-S5-take', title: 'S5: which take', at: 'scenes', for: 'S5', updated: '2026-12-08T10:00:00Z', ask: 'pick', prediction: 'take2',
        items: [{ id: 'take1', label: 'Take 1', file: 'generations/S5/takes/take1/S5-take1-480p.mp4' }, { id: 'take2', label: 'Take 2', file: 'generations/S5/takes/take2/S5-take2-480p.mp4' }] },
      { type: 'video', title: 'S5 · take 1 landed', file: 'generations/S5/takes/take1/S5-take1-480p.mp4' },
    ] },
    { heading: 'Go', cards: [
      { type: 'card', id: 'GO-1080', title: 'The 1080p pass', at: 'finish', updated: '2026-12-08T09:00:00Z', ask: 'go', cost: '40 credits', progress: 'pricing it' },
      { type: 'group', title: 'S2', cards: [{ type: 'card', id: 'WHY-S2', title: 'Why the trim?', at: 'edit', ask: 'why', options: ['Pacing', 'Bad frames'] }] },
      { type: 'card', id: 'YES-NO', title: 'Post now?', at: 'release', ask: 'yes', yesLabel: 'Post', noLabel: 'Not yet' },
    ] },
  ],
});
const refused = (f: () => unknown, re: RegExp) => assert.throws(f, (e: unknown) => e instanceof CardEditError && re.test(e.message), `expected a refusal matching ${re}`);
const warns = (d: CardRecord) => { const w: string[] = []; cardsOf(d, (m) => w.push(m)); return w; };

let n = 0;
const ok = (what: string, f: () => void) => { f(); n++; console.log(`ok · ${what}`); };

ok('rawCards walks the record as the feed does: a group\'s card in its place, the group itself not a card', () => {
  const d = base();
  assert.deepEqual(rawCards(d).map((r) => r.id ?? r.title), ['ASK-S5-take', 'S5 · take 1 landed', 'GO-1080', 'WHY-S2', 'YES-NO']);
  assert.deepEqual(cardsOf(d).map((c) => c.id ?? c.title), ['ASK-S5-take', 'S5 · take 1 landed', 'GO-1080', 'WHY-S2', 'YES-NO']);
  const noId = cardsOf(d)[1];
  assert.equal(findCard(d, noId.key)?.raw.title, 'S5 · take 1 landed', 'a card without an id is found by its key');
});

ok('add: at the top of its section, updated set, read by the page as an asking card with its options', () => {
  const d = base();
  const card = { type: 'videos', id: 'ASK-S5-r2', title: 'S5: round 2', at: 'scenes', for: 'S5', ask: 'pick', items: [{ id: 'a', file: 'x/a.mp4' }, { id: 'b', file: 'x/b.mp4' }] };
  const r = addCard(d, { card, section: 'S5 · takes · 8 Dec', now: NOW });
  assert.equal(r.newSection, false);
  const sec = (r.next.sections![0] as { cards: { id?: string; updated?: string }[] });
  assert.equal(sec.cards[0].id, 'ASK-S5-r2');
  assert.equal(sec.cards[0].updated, NOW);
  assert.equal(r.card.ask?.kind, 'pick');
  assert.deepEqual(r.card.ask?.options.map((o) => o.id), ['a', 'b']);
  assert.equal(rawCards(d).length, 5, 'the record given is not changed');
  const s = addCard(d, { card: { type: 'card', id: 'NOTE-1', title: 'A note', at: 'edit', updated: '2026-12-01T00:00:00Z' }, section: 'New heading', now: NOW });
  assert.equal(s.newSection, true);
  assert.equal((s.next.sections![0] as { heading: string }).heading, 'New heading');
  assert.equal((s.next.sections![0] as { cards: { updated: string }[] }).cards[0].updated, '2026-12-01T00:00:00Z', 'its own updated kept');
  assert.deepEqual(warns(s.next), warns(d), 'no new warning');
});

ok('add refuses a bad shape in the page\'s words', () => {
  const d = base();
  refused(() => addCard(d, { card: [1], section: 'A', now: NOW }), /one JSON object/);
  refused(() => addCard(d, { card: { id: 'A' }, section: 'A', now: NOW }), /needs a "title"/);
  refused(() => addCard(d, { card: { title: 't', ask: 'pick' }, section: 'A', now: NOW }), /needs an "id" of its own/);
  refused(() => addCard(d, { card: { title: 't', id: 'ASK-S5-take', ask: 'pick' }, section: 'A', now: NOW }), /already in the record/);
  refused(() => addCard(d, { card: { title: 't', at: 'nowhere' }, section: 'A', now: NOW }), /"at" is one of/);
  refused(() => addCard(d, { card: { title: 't', type: 'poster' }, section: 'A', now: NOW }), /"type" is one of/);
  refused(() => addCard(d, { card: { title: 't', ask: 'maybe', id: 'Q' }, section: 'A', now: NOW }), /"ask" is pick, yes, go or why/);
  refused(() => addCard(d, { card: { title: 't', file: '/mnt/drive/x.mp4' }, section: 'A', now: NOW }), /paths inside the film folder/);
  refused(() => addCard(d, { card: { title: 't', items: [{ file: '../other/x.mp4' }] }, section: 'A', now: NOW }), /paths inside the film folder/);
  refused(() => addCard(d, { card: { title: 't' }, section: ' ', now: NOW }), /say the section/);
  refused(() => addCard(d, { card: { title: 't', id: 'Z', ask: 'yes', answer: true }, section: 'A', now: NOW }), /no "answer" yet/);
});

ok('text: words set, updated to now, an asking card\'s own progress mark taken off; refused on a bad id', () => {
  const d = base();
  const r = setText(d, { id: 'GO-1080', title: 'The 1080p pass, all seven scenes', text: ['- S1 to S7', '- 40 credits'], now: NOW });
  const raw = findCard(r.next, 'GO-1080')!.raw;
  assert.equal(raw.title, 'The 1080p pass, all seven scenes');
  assert.deepEqual(raw.text, ['- S1 to S7', '- 40 credits']);
  assert.equal(raw.updated, NOW);
  assert.equal(raw.progress, undefined);
  assert.deepEqual(r.changed, ['title set', 'text set', 'its "progress" mark taken off']);
  assert.equal(r.card.ask?.progress, undefined, 'the page reads it as waiting again');
  refused(() => setText(d, { id: 'NOPE', title: 'x', now: NOW }), /no card "NOPE"/);
  refused(() => setText(d, { id: 'GO-1080', now: NOW }), /say what to set/);
  refused(() => setText(d, { id: 'GO-1080', title: ' ', now: NOW }), /cannot be empty/);
});

ok('answer: a pick, a go, a yes\'s no button, a why, in show.md\'s shapes; the harness\'s press used without --option', () => {
  const d = base();
  assert.deepEqual(answerCard(d, { id: 'ASK-S5-take', option: 'take2', now: NOW }).answer, { option: 'take2', at: NOW });
  const pressed = answerCard(d, { id: 'ASK-S5-take', now: NOW, pressed: { option: 'take1', note: 'the face holds' } });
  assert.deepEqual(pressed.answer, { option: 'take1', at: NOW, note: 'the face holds' });
  assert.equal(pressed.card.ask?.answer?.by, 'card', 'the page reads the answer from the card');
  const go = answerCard(d, { id: 'GO-1080', now: NOW });
  assert.equal(go.answer, true);
  assert.equal(findCard(go.next, 'GO-1080')!.raw.progress, undefined);
  assert.deepEqual(answerCard(d, { id: 'YES-NO', option: 'no', now: NOW }).answer, { option: 'no', at: NOW });
  assert.deepEqual(answerCard(d, { id: 'WHY-S2', option: '1', note: 'it dragged', now: NOW }).answer, { option: '1', note: 'it dragged', at: NOW });
  assert.deepEqual(answerCard(d, { id: 'WHY-S2', option: 'skip', now: NOW }).answer, { option: 'skip', at: NOW });
  refused(() => answerCard(d, { id: 'ASK-S5-take', option: 'take9', now: NOW }), /one of take1, take2/);
  refused(() => answerCard(d, { id: 'ASK-S5-take', now: NOW }), /answered with --option/);
  refused(() => answerCard(d, { id: 'GO-1080', option: 'no', now: NOW }), /no no button/);
  refused(() => answerCard(d, { id: 'WHY-S2', now: NOW }), /the user's words/);
  const lone = cardsOf(d)[1].key;
  refused(() => answerCard(d, { id: lone, option: 'x', now: NOW }), /does not ask/);
  refused(() => answerCard(go.next, { id: 'GO-1080', now: NOW }), /already has an answer/);
  refused(() => answerCard(d, { id: 'NOPE', now: NOW }), /no card "NOPE"/);
});

ok('close: settled in the chat, replaced by a newer round, removed by the user; one way only', () => {
  const d = base();
  assert.deepEqual(closeCard(d, { id: 'GO-1080', note: 'settled in the chat: 480p for now', now: NOW }).answer, { note: 'settled in the chat: 480p for now', at: NOW });
  const added = addCard(d, { card: { type: 'card', id: 'ASK-S5-r2', title: 'S5 round 2', at: 'scenes', ask: 'pick', options: ['a', 'b'] }, section: 'S5 · takes · 8 Dec', now: NOW }).next;
  const rep = closeCard(added, { id: 'ASK-S5-take', replacedBy: 'ASK-S5-r2', now: NOW });
  assert.equal(rep.answer, 'replaced by ASK-S5-r2');
  assert.ok(rep.card.ask?.answer, 'the page reads it as closed');
  const rem = closeCard(d, { id: 'YES-NO', removed: true, now: NOW });
  assert.deepEqual(rem.answer, { option: 'removed', note: 'removed by the user from Waiting for you', at: NOW });
  refused(() => closeCard(d, { id: 'ASK-S5-take', replacedBy: 'ASK-none', now: NOW }), /add the new round first/);
  refused(() => closeCard(d, { id: 'GO-1080', now: NOW }), /exactly one of/);
  refused(() => closeCard(d, { id: 'GO-1080', note: 'x', replacedBy: 'ASK-S5-take', now: NOW }), /exactly one of/);
});

ok('recordText keeps the file\'s indent', () => {
  assert.match(recordText({ a: 1 }, '{\n    "a": 0\n}\n'), /^\{\n {4}"a": 1\n\}\n$/);
  assert.match(recordText({ a: 1 }), /^\{\n {2}"a": 1\n\}\n$/);
});

// ---- the command, on a film in a temp folder
const root = mkdtempSync(path.join(os.tmpdir(), 'card-test-'));
try {
  ok('the command: one line out; a dry run writes nothing; a write changes only review/cards.json; refusals exit 1', () => {
    const repo = path.join(root, 'repo');
    const dir = path.join(repo, 'assets', 'films', 'x');
    for (const f of ['generations/S5/takes/take1/S5-take1-480p.mp4', 'generations/S5/takes/take2/S5-take2-480p.mp4', 'x/a.mp4']) { mkdirSync(path.dirname(path.join(dir, f)), { recursive: true }); writeFileSync(path.join(dir, f), ''); }
    mkdirSync(path.join(dir, 'review'), { recursive: true });
    const file = path.join(dir, 'review', 'cards.json');
    writeFileSync(file, `${JSON.stringify(base(), null, 2)}\n`);
    const run = (...a: string[]) => {
      try { return { code: 0, out: execFileSync('node_modules/.bin/tsx', ['scripts/card.ts', ...a, '--repo', repo, '--film', 'x'], { encoding: 'utf8', env: { ...process.env, HARNESS_FILM_REPO: repo, HARNESS_DIR: path.join(root, 'harness') } }) }; }
      catch (e) { const x = e as { status: number; stdout: string }; return { code: x.status, out: x.stdout }; }
    };
    const before = readFileSync(file, 'utf8');
    const snap = () => JSON.stringify(readdirSync(dir, { recursive: true }).sort());
    const tree = snap();
    const dry = run('answer', '--id', 'ASK-S5-take', '--option', 'take2', '--dry-run');
    assert.equal(dry.code, 0, dry.out);
    assert.match(dry.out, /^ASK-S5-take: answered \{"option":"take2","at":"[^"]+"\} \(dry run: nothing written\)\n$/);
    assert.equal(readFileSync(file, 'utf8'), before);
    const w = run('answer', '--id', 'ASK-S5-take', '--option', 'take2');
    assert.equal(w.code, 0, w.out);
    assert.equal(w.out.trim().split('\n').length, 1);
    const after = JSON.parse(readFileSync(file, 'utf8')) as CardRecord;
    assert.equal((findCard(after, 'ASK-S5-take')!.raw.answer as { option: string }).option, 'take2');
    assert.equal(snap(), tree, 'no other file');
    assert.match(readFileSync(file, 'utf8'), /^\{\n {2}"title"/);
    const add = run('add', '--section', 'Round 2', '--card', JSON.stringify({ type: 'videos', id: 'ASK-r2', title: 'Round 2', at: 'scenes', ask: 'pick', items: [{ id: 'a', file: 'x/a.mp4' }] }));
    assert.equal(add.code, 0, add.out);
    assert.match(add.out, /^ASK-r2: added to a new section "Round 2" \(asks pick, at scenes, 1 file\)\n$/);
    const missing = run('add', '--section', 'Round 2', '--card', JSON.stringify({ type: 'video', title: 'gone', file: 'x/none.mp4' }));
    assert.equal(missing.code, 1);
    assert.match(missing.out, /^Refused: not in the film folder: x\/none\.mp4/);
    const bad = run('close', '--id', 'NOPE', '--note', 'x');
    assert.equal(bad.code, 1);
    assert.match(bad.out, /^Refused: no card "NOPE" in review\/cards\.json\.\n$/);
    const shape = run('add', '--section', 'A', '--card', '{not json');
    assert.match(shape.out, /^Refused: the card is not valid JSON/);
    const noCmd = run('--id', 'X');
    assert.match(noCmd.out, /^Refused: say what to do first/);
    // the user pressed "Bad frames" on the why card in the harness (harness/answers.json): no --option needed
    mkdirSync(path.join(root, 'harness'), { recursive: true });
    writeFileSync(path.join(root, 'harness', 'answers.json'), JSON.stringify({ x: { 'WHY-S2': { option: '2', at: NOW, kind: 'why' } } }));
    const pr = run('answer', '--id', 'WHY-S2');
    assert.equal(pr.code, 0, pr.out);
    assert.match(pr.out, /^WHY-S2: answered \{"option":"2","at":"[^"]+"\} \(the option pressed in the harness\)\n$/);
    const t = run('text', '--id', 'GO-1080', '--sub', 'All seven scenes at 1080p.');
    assert.match(t.out, /^GO-1080: sub set, its "progress" mark taken off; updated /);
  });

  ok('a card tied to an experiment: its files checked in the experiment\'s folder; an unknown or bad experiment refused', () => {
    const repo = path.join(root, 'repo');
    const exps = path.join(root, 'experiments');
    mkdirSync(path.join(exps, '2026-12-14-e'), { recursive: true });
    writeFileSync(path.join(exps, '2026-12-14-e', 'experiment.json'), JSON.stringify({ title: 'E', film: 'x', variants: [{ key: 'b' }] }));
    writeFileSync(path.join(exps, '2026-12-14-e', 'b-still.png'), '');
    const run = (...a: string[]) => {
      try { return { code: 0, out: execFileSync('node_modules/.bin/tsx', ['scripts/card.ts', ...a, '--repo', repo, '--film', 'x'], { encoding: 'utf8', env: { ...process.env, HARNESS_FILM_REPO: repo, HARNESS_DIR: path.join(root, 'harness'), HARNESS_EXPERIMENTS_DIR: exps } }) }; }
      catch (e) { const x = e as { status: number; stdout: string }; return { code: x.status, out: x.stdout }; }
    };
    const card = (o: Record<string, unknown>) => JSON.stringify({ type: 'card', id: 'YES-exp', title: 'Still b: approve', at: 'scenes', ask: 'yes', experiment: '2026-12-14-e', way: 'b', items: [{ label: 'the still', file: 'b-still.png' }], ...o });
    const good = run('add', '--section', 'Experiments', '--card', card({}), '--dry-run');
    assert.equal(good.code, 0, good.out);
    assert.match(good.out, /^YES-exp: added .*1 file, on the experiment 2026-12-14-e, way b\) \(dry run/);
    const gone = run('add', '--section', 'Experiments', '--card', card({ items: [{ file: 'none.png' }] }), '--dry-run');
    assert.equal(gone.code, 1);
    assert.match(gone.out, /^Refused: not in the experiment's folder: none\.png/);
    const unknown = run('add', '--section', 'Experiments', '--card', card({ experiment: '2026-12-01-nope' }), '--dry-run');
    assert.equal(unknown.code, 1);
    assert.match(unknown.out, /^Refused: no experiment "2026-12-01-nope"/);
    const badId = run('add', '--section', 'Experiments', '--card', card({ experiment: '../x' }), '--dry-run');
    assert.equal(badId.code, 1);
    assert.match(badId.out, /^Refused: the harness would not show it as meant: .*is not an experiment's folder name/);
  });
} finally {
  rmSync(root, { recursive: true, force: true });
}
console.log(`\n${n} checks passed`);
