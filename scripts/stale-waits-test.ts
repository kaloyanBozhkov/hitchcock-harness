// npm run stale-waits:test
// Stale things in "Waiting for you" and the running lists.
// Part 1: a take's full-size job file (`<G>-take<N>-1080p.jobid`, `…-1080p-up.jobid`, Alma's at submission) is that
// take's full-size job, never a take: running while its file is not there complete, done (and silent) once it is; the
// pinned line says one count of what waits.
// Part 2: a card the user's own edit probably settled (components/feed/settled.ts): the rule, its negatives, the cut
// history read, the one count, and Alma told once. Reads and writes a temporary folder only.
import { mkdtempSync, mkdirSync, rmSync, utimesSync, writeFileSync } from 'node:fs';
import os from 'node:os';
import path from 'node:path';
import { readScenes } from '../src/server/films/read/scenes';
import { Warnings } from '../src/server/films/util';
import { flightRows, flightWords } from '../src/components/shell/inFlight';
import { fullBusyWords, fullJobOf } from '../src/components/takes/fullJob';
import { flowOf, withFilmWaits } from '../src/components/lib/flow';
import { gzipSync } from 'node:zlib';
import { probablySettled, settledLine, settledNote, takeKeyOf, takeKeyWords, SETTLED_LINE, type CutPoint } from '../src/components/feed/settled';
import { asksLeft, asksSettled } from '../src/components/lib/remove';
import { waitingKeys } from '../src/components/lib/derive';
import { settledItemsOf, waitItemsOf } from '../src/components/flow/waitList';
import { castSampleState } from '../src/fixtures/cast';
import { syncWaits } from '../src/lib/bell';
import type { FeedCard, FilmState } from '../src/server/types';


let bad = 0, n = 0;
const ok = (name: string, cond: boolean, got?: unknown): void => { n++; if (!cond) { bad++; console.error(`✗ ${name}${got === undefined ? '' : `: ${JSON.stringify(got)}`}`); } };

// ---- the names, pure
ok('take1-1080p is take1\'s Seedance full-size job', JSON.stringify(fullJobOf('take1-1080p')) === JSON.stringify({ take: 'take1', pass: 'seedance' }), fullJobOf('take1-1080p'));
ok('take2-1080p-up is take2\'s upscale job', JSON.stringify(fullJobOf('take2-1080p-up')) === JSON.stringify({ take: 'take2', pass: 'upscale' }), fullJobOf('take2-1080p-up'));
ok('grey-take3-1080p is grey-take3\'s', fullJobOf('grey-take3-1080p')?.take === 'grey-take3');
ok('a take\'s own job is not one', fullJobOf('take1') === undefined && fullJobOf('take3A') === undefined && fullJobOf('take1-480p') === undefined);

// ---- a film folder with the real names
const root = mkdtempSync(path.join(os.tmpdir(), 'hh-stale-waits-'));
const film = path.join(root, 'the-lighthouse');
const OLD = new Date(Date.now() - 2 * 3600_000); // sent two hours ago, rested
const box = (type: string, body = 4): Buffer => { const b = Buffer.alloc(8 + body); b.writeUInt32BE(8 + body, 0); b.write(type, 4, 'latin1'); return b; };
const WHOLE = Buffer.concat([box('ftyp', 8), box('moov', 16), box('mdat', 64)]);
const HALF = Buffer.concat([box('ftyp', 8), box('mdat', 64)]).subarray(0, 50); // an encoder's start: no index, cut short
const put = (rel: string, data: string | Buffer, at = OLD): void => {
  const f = path.join(film, rel);
  mkdirSync(path.dirname(f), { recursive: true });
  writeFileSync(f, data);
  utimesSync(f, at, at);
};
const JOB = (i: number) => `0b1c2d3e-0000-4000-8000-00000000000${i}\n`;
// S2 take 1: 480p, its job, the full-size job and its file landed (the The Lighthouse case)
put('generations/S2/S2-scene.md', '# S2 · The yard\n**Length:** 10 s\n**Shots:** 3\n');
put('generations/S2/takes/take1/S2-take1-480p.mp4', WHOLE);
put('generations/S2/takes/take1/S2-take1.jobid', JOB(1));
put('generations/S2/takes/take1/S2-take1-1080p.jobid', JOB(2));
put('generations/S2/takes/take1/S2-take1-1080p.mp4', WHOLE);
put('generations/S2/takes/take1/S2-take1-1080p-up.mp4', WHOLE);
put('generations/S2/takes/take1/S2-take1-480p-up2.mp4', WHOLE);
// S4 take 2: the full-size job sent, its file being written (no index yet)
put('generations/S4/S4-scene.md', '# S4 · The room\n**Length:** 10 s\n**Shots:** 3\n');
put('generations/S4/takes/take2/S4-take2-480p.mp4', WHOLE);
put('generations/S4/takes/take2/S4-take2.jobid', JOB(3));
put('generations/S4/takes/take2/S4-take2-1080p.jobid', JOB(4), new Date(Date.now() - 20 * 60_000));
put('generations/S4/takes/take2/S4-take2-1080p.mp4', HALF);
// S5 take 2: an upscale pass sent, no file yet
put('generations/S5/S5-scene.md', '# S5 · The window\n**Length:** 10 s\n**Shots:** 3\n');
put('generations/S5/takes/take2/S5-take2-480p.mp4', WHOLE);
put('generations/S5/takes/take2/S5-take2.jobid', JOB(5));
put('generations/S5/takes/take2/S5-take2-1080p-up.jobid', JOB(6), new Date(Date.now() - 10 * 60_000));
// a pick-up with its full size landed (FIX-S5-window take 1)
put('generations/FIX-S5-window/takes/take1/FIX-S5-window-take1-480p.mp4', WHOLE);
put('generations/FIX-S5-window/takes/take1/FIX-S5-window-take1.jobid', JOB(7));
put('generations/FIX-S5-window/takes/take1/FIX-S5-window-take1-1080p.jobid', JOB(8));
put('generations/FIX-S5-window/takes/take1/FIX-S5-window-take1-1080p.mp4', WHOLE);
// S7 take 1 sent at full size from the start, nothing back: one take in flight, named take1
put('generations/S7/S7-scene.md', '# S7 · The road\n**Length:** 10 s\n**Shots:** 3\n');
put('generations/S7/takes/take1/S7-take1-1080p.jobid', JOB(9), new Date(Date.now() - 5 * 60_000));

(async () => {
  process.env.HARNESS_DIR = path.join(root, 'harness-dir');
  const { markSettled } = await import('../src/server/films/read/settled');
  const { tellSettled } = await import('../src/server/films/settledNotes');
  const base = castSampleState('sample-cast')!;
  const clone = (x: FilmState): FilmState => JSON.parse(JSON.stringify(x)) as FilmState;
  try {
    const ctx = { dir: film, warn: new Warnings() };
    const { scenes } = await readScenes(ctx, [], []);
    const all = scenes.flatMap((sc) => sc.takes.map((t) => ({ sc: sc.id, t })));
    const ids = all.map((x) => `${x.sc}:${x.t.id}`);
    ok('no take is named for a full-size job', !ids.some((i) => /1080p/.test(i)), ids);
    ok('the takes are the real ones', ids.join() === 'S2:take1,S4:take2,S5:take2,S5:FIX-S5-window · take 1,S7:take1', ids);
    const take = (sc: string, id: string) => all.find((x) => x.sc === sc && x.t.id === id)?.t;
    const s2 = take('S2', 'take1');
    ok('S2 take 1: landed, its own job, nothing running', !!s2?.path && s2.jobId?.endsWith('0001') === true && !s2.flight && !s2.fullFlights, s2);
    const s4 = take('S4', 'take2');
    ok('S4 take 2: its full size is being made (the file is not whole yet)', s4?.fullFlights?.length === 1 && s4.fullFlights[0].pass === 'seedance' && !s4.flight, s4?.fullFlights);
    const s5 = take('S5', 'take2');
    ok('S5 take 2: an upscale pass running', s5?.fullFlights?.[0]?.pass === 'upscale', s5?.fullFlights);
    const fix = take('S5', 'FIX-S5-window · take 1');
    ok('FIX-S5-window take 1: landed, nothing running', !!fix?.path && !fix.fullFlights && !fix.flight, fix);
    const s7 = take('S7', 'take1');
    ok('S7 take 1 (full size from the start): one take in flight, no full-size job of its own', !!s7?.flight && !s7.path && !s7.fullFlights, s7);
    ok('scenes taken: S2, S4, S5 (S7 is in flight)', scenes.filter((sc) => sc.takes.some((t) => t.kind === 'take' && t.path)).length === 3);

    const rows = flightRows({ scenes }).map((r) => flightWords(r).what);
    ok('running list: the two full-size jobs and S7, in plain words, never "draft"',
      rows.length === 3 && rows.includes('S4 take 2 · full size, Seedance · rendering') && rows.includes('S5 take 2 · full size, upscale · rendering') && rows.includes('S7 take 1 · rendering') && !rows.some((r) => /draft|1080p/.test(r)), rows);
    ok('summary words while running', fullBusyWords(scenes) === 'S4 take 2, S5 take 2: full size being made', fullBusyWords(scenes));
    ok('summary says nothing once landed', fullBusyWords(scenes.filter((sc) => sc.id === 'S2')) === '');
    ok('a full-size job sent 3 h ago or more is no longer said to run', fullBusyWords(scenes, Date.now() + 4 * 3600_000) === '');

    // the S4 file lands whole: done, silent
    put('generations/S4/takes/take2/S4-take2-1080p.mp4', WHOLE);
    const again = (await readScenes({ dir: film, warn: new Warnings() }, [], [])).scenes;
    const s4b = again.find((sc) => sc.id === 'S4')?.takes[0];
    ok('S4 take 2 once its file is whole: nothing running', !s4b?.fullFlights, s4b?.fullFlights);
    ok('running list then: S5 and S7 only', flightRows({ scenes: again }).length === 2);

    // ---- one count of what waits (the pinned line on Main)
    const line = withFilmWaits('3 wait for you · S2 take 1: full size being made · 10 of 10 scenes taken', '7 picks waiting');
    ok('the step\'s own count gives way to the film\'s', line.join(' · ') === 'S2 take 1: full size being made · 10 of 10 scenes taken · 7 picks waiting', line);
    ok('one card at the step', withFilmWaits('waits for you · go ready', '1 pick waiting').join(' · ') === 'go ready · 1 pick waiting');
    ok('nothing waits: the words as they are', withFilmWaits('10 of 10 scenes taken', '').join() === '10 of 10 scenes taken');
    ok('the step already says it ("waits for your lock")', withFilmWaits('v3 draft · waits for your lock', 'waits for your lock').join(' · ') === 'v3 draft · waits for your lock');
    ok('only a count of cards is dropped, a step count alone stays a step', withFilmWaits('3 wait for you', '7 picks waiting').join(' · ') === '7 picks waiting');

    // ==== Part 2: a card the user's own edit probably settled
    const T = (min: number) => new Date(Date.parse('2026-12-14T22:00:00Z') + min * 60_000).toISOString();
    const vid = (p: string, option?: string) => ({ kind: 'video' as const, path: p, ...(option ? { option } : {}) });
    const S6T1 = 'generations/FIX-S6-call/takes/take1/FIX-S6-call-take1-480p.mp4';
    const S6T2 = 'generations/FIX-S6-call/takes/take2/FIX-S6-call-take2-480p.mp4';
    const card = (o: Partial<FeedCard> & { kind?: 'pick' | 'yes' }): FeedCard => ({
      key: o.key ?? 'ASK-x', id: o.id ?? o.key ?? 'ASK-x', title: o.title ?? 'a question', section: 'Scenes', place: o.place ?? 'scenes', ids: o.ids ?? ['S6'], placed: 'card',
      date: o.date ?? T(0), media: o.media ?? [], ask: o.ask ?? { kind: o.kind ?? 'pick', options: [{ id: 'a', label: 'A' }, { id: 'b', label: 'B' }] },
    });
    const pt = (min: number, takes: string[], by = 'user'): CutPoint => ({ at: T(min), by, takes: new Set(takes) });
    // ASK-S6-call-pick as it was: two takes as files, options in words; the user put take 2 in after it asked
    const s6 = card({ key: 'ASK-S6-call-pick', media: [vid(S6T2), vid(S6T1)] });
    const s6pts = [pt(-60, ['S6/take1', 'S1/take1']), pt(-5, ['S6/take1', 'S1/take1'], 'alma'), pt(70, ['FIX-S6-call/take2', 'S1/take1'])];
    const r6 = probablySettled(s6, s6pts);
    ok('S6 shape: settled by putting FIX-S6-call take 2 in', r6?.take === 'FIX-S6-call/take2' && r6.how === 'in' && r6.label === 'FIX-S6-call take 2' && r6.at === T(70), r6);
    ok('its line', settledLine(r6!, () => '23:10') === 'Probably settled: you put FIX-S6-call take 2 in the film at 23:10.', settledLine(r6!, () => '23:10'));
    ok('what Alma is told', settledNote(s6, r6!, () => '23:10') === 'The user put FIX-S6-call take 2 in the film at 23:10; the card ASK-S6-call-pick offers it and still asks. If that settles it, close the card with a note; if not, leave it.', settledNote(s6, r6!, () => '23:10'));
    // a keep-or-retake verdict about one take, given as a file (ASK-S1-take4-verdict, had it carried the take's file)
    const S1T4 = 'generations/S1/takes/take4/S1-take4-480p.mp4';
    const v1 = card({ key: 'ASK-S1-take4-verdict', ids: ['S1'], media: [vid(S1T4)] });
    ok('one-take verdict: the user put it in', probablySettled(v1, [pt(-10, ['S1/take1']), pt(30, ['S1/take4'])])?.how === 'in');
    ok('one-take verdict: the user took it out', probablySettled(v1, [pt(-10, ['S1/take4']), pt(30, ['S1/take1'])])?.how === 'out');
    ok('one-take verdict: in then and now, nothing changed', probablySettled(v1, [pt(-10, ['S1/take4']), pt(30, ['S1/take4', 'S2/take1'])]) === undefined);
    // the real ASK-S1-take4-verdict and ASK-S4-which-in-film: options in words only, no file: never caught
    const realS1 = card({ key: 'ASK-S1-take4-verdict', title: 'S1 take 4: the picture now works; what about the whisper?', ids: ['S1'], ask: { kind: 'pick', options: [{ id: 'good-enough', label: 'The acting is good enough' }, { id: 'voice-fix', label: 'Keep take 4 and fix the whisper' }, { id: 'again', label: 'One more S1' }] } });
    ok('real S1 verdict card (no files): not caught', probablySettled(realS1, [pt(-10, ['S1/take1']), pt(30, ['S1/take4'])]) === undefined);
    const realS4 = card({ key: 'ASK-S4-which-in-film', place: 'edit', ids: ['S4'], ask: { kind: 'pick', options: [{ id: 'edited-take1', label: 'Put my edited take 1 back' }, { id: 'take2-plus-opening', label: 'Keep take 2' }, { id: 'leave', label: 'Leave it' }] } });
    ok('real S4 card (no files): not caught', probablySettled(realS4, [pt(-10, ['S4/take2']), pt(30, ['S4/take1'])]) === undefined);
    // negatives
    ok('an offered take already in the film when asked: not caught', probablySettled(s6, [pt(-10, ['FIX-S6-call/take2']), pt(30, ['FIX-S6-call/take2', 'S2/take1'])]) === undefined);
    ok('two offered takes both in the film now: not caught', probablySettled(s6, [pt(-10, ['S6/take1']), pt(30, ['FIX-S6-call/take2', 'FIX-S6-call/take1'])]) === undefined);
    ok('an answered card: not caught', probablySettled({ ...s6, ask: { ...s6.ask!, answer: { option: 'take-2', by: 'card' } } }, s6pts) === undefined);
    ok('a card in progress: not caught', probablySettled({ ...s6, ask: { ...s6.ask!, progress: { by: 'harness' } } }, s6pts) === undefined);
    ok('a go: not caught', probablySettled({ ...s6, ask: { kind: 'go', options: [] } }, s6pts) === undefined);
    ok('Alma put it in, not the user: not caught', probablySettled(s6, [pt(-60, ['S6/take1']), pt(70, ['FIX-S6-call/take2'], 'alma')]) === undefined);
    ok('the history starts after the card: not known, not caught', probablySettled(s6, [pt(10, ['S6/take1']), pt(70, ['FIX-S6-call/take2'])]) === undefined);
    ok('no time on the card: not caught', probablySettled({ ...s6, date: undefined }, s6pts) === undefined);
    // the keys of a take's files
    ok('a clip\'s file in the repo is its take', takeKeyOf('assets/films/the-lighthouse/generations/FIX-S6-call/takes/take2/FIX-S6-call-take2-480p.mp4') === 'FIX-S6-call/take2');
    ok('every size of a take is the same take', takeKeyOf('generations/S2/takes/take1/S2-take1-1080p-up.mp4') === 'S2/take1');
    ok('a flat take folder', takeKeyOf('blocks/S1/takes/S1-take3-480p.mp4') === 'S1/S1-take3' && takeKeyWords('S1/S1-take3') === 'S1 take 3');
    ok('a file that is no take', takeKeyOf('video/1080/cut-v3-1080.mp4') === undefined && takeKeyOf('cast/C01/r1.png') === undefined);

    // ---- from the film's own cut history (read/settled.ts), read only
    const put2 = (rel: string, data: Buffer | string) => { const f = path.join(film, rel); mkdirSync(path.dirname(f), { recursive: true }); writeFileSync(f, data); };
    const content = (srcs: string[]) => ({ fps: 24, width: 1080, height: 1920, markers: [], tracks: [{ kind: 'video', clips: srcs.map((src) => ({ src })) }, { kind: 'audio', clips: [{ src: 'music/x.mp3' }] }] });
    put2('harness/cut-states/aaaaaaaaaaaaaaa1.json.gz', gzipSync(JSON.stringify(content(['assets/films/the-lighthouse/generations/S6/takes/take1/S6-take1-480p.mp4']))));
    put2('harness/cut-states/aaaaaaaaaaaaaaa2.json.gz', gzipSync(JSON.stringify(content(['assets/films/the-lighthouse/' + S6T2]))));
    put2('harness/cut-history.json', JSON.stringify({ format: 1, rev: 3, at: 1, steps: [
      { rev: 1, by: 'start', words: 'start', at: T(-60), state: 'aaaaaaaaaaaaaaa1' },
      { rev: 2, by: 'user', words: 'S6 shot 2: FIX-S6-call · take 2 in place of take 1', at: T(70), state: 'aaaaaaaaaaaaaaa2' },
      { rev: 3, by: 'user', words: 'undone later', at: T(80), state: 'aaaaaaaaaaaaaaa1' },
    ] }));
    const cards = [card({ key: 'ASK-S6-call-pick', media: [vid(S6T2), vid(S6T1)] }), realS1, card({ key: 'ASK-other', media: [vid(S6T2), vid(S6T1)], date: T(75) })];
    await markSettled(film, cards);
    ok('history: the S6 card is marked, at the user\'s step (the undone step after the pointer is not the film)', cards[0].settledBy?.at === T(70), cards[0].settledBy);
    ok('history: the card of words is not marked; a card asked after the edit is not', !cards[1].settledBy && !cards[2].settledBy);

    // ---- one count of what waits: the marked card leaves every count, and is listed apart
    const st = clone(base);
    st.feed = { counts: { scenes: 3 }, asks: [{ ...s6, settledBy: r6 }, realS1, realS4] } as FilmState['feed'];
    ok('asksLeft leaves it out', asksLeft(st).map((c) => c.key).join() === 'ASK-S1-take4-verdict,ASK-S4-which-in-film');
    ok('asksSettled has it', asksSettled(st).map((c) => c.key).join() === 'ASK-S6-call-pick');
    const keys = waitingKeys(st, []);
    ok('waitingKeys (sidebar, the server\'s count, the bell) does not count it', !keys.includes('card:ASK-S6-call-pick') && keys.includes('card:ASK-S1-take4-verdict'), keys);
    const fl = flowOf(st, []);
    ok('the flow board counts it nowhere', fl.waiting === keys.length && !/2 wait/.test(fl.nodes.scenes.status) && /waits for you/.test(fl.nodes.scenes.status), [fl.waiting, fl.nodes.scenes.status]);
    const listed = waitItemsOf(fl).map((x) => x.key), apart = settledItemsOf(fl);
    ok('"Waiting for you" lists it apart, with its line', !listed.includes('card:ASK-S6-call-pick') && apart.length === 1 && /^Probably settled: you put FIX-S6-call take 2 in the film at /.test(apart[0].line ?? ''), [listed, apart.map((x) => x.line)]);

    // the bell: its waiting section follows the same keys, so a card marked settled leaves it (lib/bell.ts syncWaits)
    const asked = syncWaits([], 'the-lighthouse', 'The Lighthouse', ['card:ASK-S6-call-pick', 'card:ASK-S1-take4-verdict'], () => undefined, T(0));
    const after = syncWaits(asked, 'the-lighthouse', 'The Lighthouse', keys.filter((k) => k.startsWith('card:')), () => undefined, T(80));
    ok('the bell: the marked card is no longer waiting, the other still is', after.find((e) => e.key === 'card:ASK-S6-call-pick')?.waiting === false && after.find((e) => e.key === 'card:ASK-S1-take4-verdict')?.waiting === true, after.map((e) => [e.key, e.waiting]));

    // ---- Alma is told once per card and edit
    const said: string[] = [];
    const tell = (l: string, nt: string) => said.push(`${l}\n${nt}`);
    const marked = [{ ...s6, settledBy: r6 }];
    await tellSettled('the-lighthouse-test', marked, tell);
    await tellSettled('the-lighthouse-test', marked, tell);
    ok('told once for the same card and edit', said.length === 1 && /the card ASK-S6-call-pick offers it and still asks/.test(said[0]) && SETTLED_LINE.test(said[0].split('\n')[0]), said);
    await tellSettled('the-lighthouse-test', [{ ...s6, settledBy: { ...r6!, at: T(90) } }], tell);
    ok('a later edit of the same card is told anew', said.length === 2);
  } finally {
    rmSync(root, { recursive: true, force: true });
  }
  console.log(`${n - bad} of ${n} passed`);
  if (bad) process.exit(1);
})();
