// npm run caption-words:test
// Subtitles word by word, pure: the steps on whole frames at 24 fps (words on one frame merged,
// none skipped), the times of a line whose text was changed by hand, the alignment of a line to the takes' word times
// (punctuation, case, a word the speech-to-text left out, a line over two dialogue clips, a clip at another speed and
// a take's sound on another track), what the check refuses, what the render and the stream get, and what a version
// compare says. Never touches a real film.
import type { LineWord, Timeline, TimelineClip, TimelineTrack } from '../src/server/types';
import { carryTimes, fadeAt, fadeFrames, fadeRamp, fadeStrength, lineTokens, revealSteps, shownAt, tokenTimes, wordsDropProblems, wordsFromSteps } from '../src/components/edit/wordSubs';
import { followFilm, lineCue, shownLines } from '../src/components/edit/subs';
import { moveClip, splitClip, trimClip } from '../src/components/edit/model';
import { retypeLine } from '../src/components/edit/subsEdit';
import { cutChanges, changeWords, sameCut, renderPart } from '../src/components/edit/sameCut';
import { alignWords, heardWords, likeness, timeLine, timeLines, withWords } from '../src/server/edit/captionWords';
import type { Word } from '../src/server/edit/cut-check';
import { filmTargetOf, validateTimeline } from '../src/server/edit/timeline';
import { windowOf } from '../src/server/edit/stream-plan';

let n = 0, bad = 0;
const ok = (name: string, cond: boolean, got?: unknown): void => { n++; if (!cond) { bad++; console.error(`✗ ${name}${got === undefined ? '' : `: ${JSON.stringify(got)}`}`); } else console.log(`✓ ${name}`); };
const eq = (a: unknown, b: unknown) => JSON.stringify(a) === JSON.stringify(b);

const FPS = 24;
const s = (f: number) => Math.round((f / FPS) * 1e6) / 1e6;
const W = (text: string, ...t: number[]): LineWord[] => lineTokens(text).map((w, i) => ({ t: t[i], text: w }));
const line = (id: string, at: number, len: number, text: string, words?: LineWord[]): TimelineClip => ({ id, text, in: 0, out: s(len), at: s(at), ...(words ? { words } : {}) });

// ---- the steps on frames
{
  const text = 'Are you saying you want\nto sell your daughter away?';
  // word 3 and 4 a third of a frame apart: one frame; word 10 past the line's end: its last frame
  const c = line('l', 0, 48, text, W(text, 0.1, 0.2, 0.5, 0.51, 0.8, 1.0, 1.2, 1.3, 1.6, 5));
  const st = revealSteps(c, FPS, 48)!;
  ok('steps on whole frames: 0.1 s → frame 2, 0.2 s → frame 5', st[0].f === 2 && st[1].f === 5, st);
  ok('two words on one frame show together (frame 12: words 3 and 4)', st.some((x) => x.f === 12 && x.n === 4) && !st.some((x) => x.n === 3), st);
  ok('no step is shorter than a frame (frames strictly rise)', st.every((x, i) => i === 0 || x.f > st[i - 1].f), st);
  ok('a word past the line shows on its last frame, none skipped', st[st.length - 1].f === 47 && st[st.length - 1].n === 10, st);
  ok('nothing before the first word; all at the end', shownAt(st, 0) === 0 && shownAt(st, 1) === 0 && shownAt(st, 2) === 1 && shownAt(st, 47) === 10);
  // a step at 23.99 frames' worth
  const half = revealSteps(line('h', 0, 24, 'a b', W('a b', 0, 0.0208)), FPS, 24)!;
  ok('half a frame rounds to the nearer frame (0.0208 s → frame 0, merged with the first)', eq(half, [{ f: 0, n: 2 }]), half);
  ok('a line without words: no steps (drawn whole)', revealSteps(line('x', 0, 24, 'hello there'), FPS, 24) === undefined);
}

// ---- the text changed by hand
{
  const had = W('Who opened the door?', 0, 0.5, 1, 1.5);
  ok('the same words: the same times', eq(tokenTimes({ text: 'Who opened\nthe door?', words: had }), [0, 0.5, 1, 1.5]));
  ok('a word put in between takes a time between its neighbours', eq(carryTimes(had, lineTokens('Who opened the old door?')), [0, 0.5, 1, 1.25, 1.5]), carryTimes(had, lineTokens('Who opened the old door?')));
  ok('a word taken out: the rest keep their times', eq(carryTimes(had, lineTokens('Who opened door?')), [0, 0.5, 1.5]));
  ok('punctuation and case changed still match', eq(carryTimes(had, lineTokens('who opened the door!')), [0, 0.5, 1, 1.5]));
  ok('a word put in first shows with the next', eq(carryTimes(had, lineTokens('So who opened the door?')), [0, 0, 0.5, 1, 1.5]));
  ok('nothing matches: undefined (drawn whole)', tokenTimes({ text: 'Something else entirely', words: had }) === undefined);
}

// ---- the alignment to the takes' words
{
  const heard = [{ text: 'are' }, { text: 'you' }, { text: 'sayin' }, { text: 'you' }, { text: 'want' }, { text: 'to' }, { text: 'sell' }, { text: 'daughter' }, { text: 'away' }];
  const tokens = lineTokens('Are you saying you want\nto sell your daughter away?');
  const a = alignWords(tokens, heard);
  ok('punctuation and case forgiven, a near spelling matched ("sayin")', a.at[0] === 0 && a.at[2] === 2 && a.at[9] === 8, a);
  ok('a word not given by the speech-to-text ("your") is left to its neighbours', a.at[7] === undefined && a.at[8] === 7, a);
  ok('likeness: short words must be the same', likeness('to', 'too') === 0 && likeness('Daughter,', 'daughter') === 1);
  const merged = alignWords(lineTokens('anyway it was'), [{ text: 'any' }, { text: 'way' }, { text: 'it' }, { text: 'was' }]);
  ok('one word of the line over two heard ("any way")', merged.at[0] === 0 && merged.at[1] === 2, merged);
}

// ---- a line over two dialogue clips, one of them slowed, and a take's sound on another track
const take = (id: string, at: number, inn: number, out: number, src: string, extra: Partial<TimelineClip> = {}): TimelineClip => ({ id, src, in: inn, out, at, takeRef: { scene: 'S1', take: 'take 1' }, ...extra });
const words1: Word[] = [{ text: 'Did', start: 1.0, end: 1.2 }, { text: 'you', start: 1.25, end: 1.4 }, { text: 'get', start: 1.45, end: 1.6 }, { text: 'a', start: 9, end: 9.1 }];
const words2: Word[] = [{ text: 'good', start: 2.0, end: 2.3 }, { text: 'look?', start: 2.4, end: 2.8 }];
const wordsOf = (d: string): Word[] | undefined => (d === 'generations/S1/takes/take1' ? words1 : d === 'generations/S2/takes/take2' ? words2 : undefined);
const cut: Timeline = {
  version: 'v1', fps: FPS, width: 1080, height: 1920, at: '', markers: [],
  tracks: [
    { id: 'V1', kind: 'video', name: 'Picture', clips: [] },
    { id: 'A1', kind: 'audio', name: 'Dialogue', clips: [take('d1', 10, 0.5, 2, 'assets/films/x/generations/S1/takes/take1/S1-take1-480p.mp4')] },
    // the second clip: S2 take 2, slowed to 0.5, its word "good" at source 2.0 → 11.5 + (2.0 − 1.75) / 0.5 = 12.0
    { id: 'A2', kind: 'audio', name: 'Audio', clips: [take('d2', 11.5, 1.75, 3, 'assets/films/x/generations/S2/takes/take2/S2-take2-480p.mp4', { speed: 0.5, takeRef: { scene: 'S2', take: 'take 2' } })] },
    { id: 'A4', kind: 'audio', name: 'Music', clips: [{ id: 'm', src: 'assets/films/x/audio/music/m.mp3', in: 0, out: 30, at: 0 }] },
    { id: 'C1', kind: 'captions', name: 'Subtitles', clips: [line('l1', 240, 96, 'Did you get\na good look?'), line('l2', 480, 24, 'Nobody here.')] },
  ],
};
{
  const heard = heardWords(cut, wordsOf);
  ok('the words heard on the cut\'s clock: in, out and speed (good at 12.0 s on the slowed clip)', heard.words.some((w) => w.text === 'good' && Math.abs(w.s - 12) < 1e-6), heard.words);
  ok('a word of the take outside the clip is not heard ("a" at 9 s of the take)', !heard.words.some((w) => w.text === 'a'));
  ok('a take\'s sound on the "Audio" track counts as dialogue; music does not', heard.clips.some((k) => k.clip === 'd2') && !heard.clips.some((k) => k.clip === 'm'));
  const l1 = timeLine('C1', cut.tracks[4].clips[0], FPS, heard);
  // Did 10.5 → 0.5 s after the line (10 s): frame 12; you 10.75 → 18; get 10.958 → 23; good 12.0 → 48; look 12.8 → 67 (67.2)
  const fr = l1.words?.map((w) => Math.round(w.t * FPS)) ?? [];
  ok('a line over two clips timed from both', fr.join(' ').replace(/ (35|36) /, ' _ ') === '12 18 23 _ 48 67', fr);
  ok('"a" not heard: halfway between its neighbours, the confidence says 5 of 6', (fr[3] === 35 || fr[3] === 36) && l1.found === 5 && l1.missed.join() === 'a' && l1.confidence === 0.83, l1);
  const l2 = timeLine('C1', cut.tracks[4].clips[1], FPS, heard);
  ok('a line with nothing heard under it is not timed, and says why', !l2.words && l2.why === 'no dialogue plays under it', l2);
  const noStt = { ...cut, tracks: cut.tracks.map((t) => (t.id === 'A1' ? { ...t, clips: [take('d9', 19.5, 0, 2, 'assets/films/x/generations/S7/takes/take1/S7-take1-480p.mp4', { label: 'S7 · take 1 · shot 1', takeRef: { scene: 'S7', take: 'take 1' } })] } : t)) };
  const l2b = timeLines(noStt, wordsOf, new Set(['l2']))[0];
  ok('a line over a take with no stt.json says so', !l2b.words && /S7 · take 1 · shot 1 has no stt\.json/.test(l2b.why ?? ''), l2b);
  const { tracks, set } = withWords(cut.tracks, timeLines(cut, wordsOf), 0.5, 'words');
  const c1 = tracks.find((t) => t.id === 'C1')!;
  ok('the drop sets words on the timed line only, and the switch on its track', set.length === 1 && !!c1.clips[0].words && !c1.clips[1].words && c1.reveal === 'words');
  ok('nothing else in the drop changes', eq(tracks.filter((t) => t.id !== 'C1'), cut.tracks.filter((t) => t.id !== 'C1')) && eq(c1.clips.map((c) => ({ ...c, words: undefined })), cut.tracks[4].clips.map((c) => ({ ...c, words: undefined }))));
}

// ---- the check
async function checks() {
  const film = filmTargetOf('x', '/tmp/cw-test/assets/films/x', '/tmp/cw-test');
  const tl = (clips: TimelineClip[], track: Partial<TimelineTrack> = {}): Timeline => ({ version: 'v1', fps: FPS, width: 1080, height: 1920, at: '', markers: [], tracks: [{ id: 'C1', kind: 'captions', name: 'Subtitles', clips, ...track }] });
  const good = line('l1', 0, 48, 'Who opened\nthe door?', W('Who opened the door?', 0.1, 0.4, 1, 1.5));
  const v = async (t: Timeline, drop = false) => (await validateTimeline(t, film, { files: false, drop })).problems;
  ok('a line with words and a track word by word checks out', (await v(tl([good], { reveal: 'words' }), true)).length === 0, await v(tl([good], { reveal: 'words' }), true));
  const refusals: [string, Timeline, RegExp, boolean?][] = [
    ['words out of order', tl([{ ...good, words: W('Who opened the door?', 0.5, 0.4, 1, 1.5) }]), /the times go in order/],
    ['a word with a space', tl([{ ...good, words: [{ t: 0, text: 'Who opened' }] }]), /one word with no space/],
    ['a negative time', tl([{ ...good, words: W('Who opened the door?', -0.1, 0.4, 1, 1.5) }]), /0 or more seconds/],
    ['a stray key', tl([{ ...good, words: [{ t: 0, text: 'Who', x: 1 } as LineWord] }]), /must be \{t/],
    ['words on an .srt clip', tl([{ id: 'srt', src: 'assets/films/x/a.srt', in: 0, out: 2, at: 0, words: W('a', 0) }]), /are for a subtitle line/],
    ['a bad reveal', tl([good], { reveal: 'all' as never }), /reveal is "line"/],
    ['a fade that is not true or false', tl([good], { fade: 'yes' as never }), /fade is true/],
    ['in a drop: the words are not the line\'s words', tl([{ ...good, words: W('Who opened a door?', 0.1, 0.4, 1, 1.5) }]), /not the line's words/, true],
    ['in a drop: a word past the line', tl([{ ...good, words: W('Who opened the door?', 0.1, 0.4, 1, 2) }]), /not inside the line/, true],
  ];
  for (const [name, t, re, drop] of refusals) { const p = await v(t, !!drop); ok(`refused: ${name}`, p.some((x) => re.test(x)), p); }
  // a page save (not a drop) lets a line whose words ran past its end after a trim through; the drawing clamps them
  ok('a page save is not refused for a word past the line (a trim before the editing rules)', (await v(tl([{ ...good, words: W('Who opened the door?', 0.1, 0.4, 1, 2) }]))).length === 0);
  // a drop that leaves an old line's words as they were is not answered for them
  const old = tl([{ ...good, words: W('Who opened the door?', 0.1, 0.4, 1, 2) }]);
  ok('a drop that leaves a line as it was is not refused for it', wordsDropProblems(old, old).length === 0);
}

// ---- what the render, the player and the stream get
{
  const c = line('l1', 24, 48, 'Who opened\nthe door?', W('Who opened the door?', 0.1, 0.4, 1, 1.5));
  const on = { kind: 'captions' as const, reveal: 'words' as const };
  const q = lineCue(c, on, FPS);
  ok('the render\'s cue: steps on frames of the cut (1 s + 2 f, + 10 f, + 24 f, + 36 f)', eq(q.steps, [{ a: s(26), n: 1 }, { a: s(34), n: 2 }, { a: s(48), n: 3 }, { a: s(60), n: 4 }]), q.steps);
  ok('the track left at "line": the cue shows whole', lineCue(c, { kind: 'captions' }, FPS).steps === undefined);
  const t2: Timeline = { version: 'v1', fps: FPS, width: 1080, height: 1920, at: '', markers: [], tracks: [{ id: 'C1', kind: 'captions', name: 'S', reveal: 'words', clips: [c] }] };
  const sh = shownLines(t2)[0];
  ok('the player\'s line has the same steps, in frames from its start', eq(sh.steps, [{ f: 2, n: 1 }, { f: 10, n: 2 }, { f: 24, n: 3 }, { f: 36, n: 4 }]), sh.steps);
  // the phone's stream: a window that starts inside the line keeps the steps still to come, the ones before at 0
  const wf = wordsFromSteps(c.text!, q.steps!, s(40));
  ok('a window starting inside the line: words already shown at 0, the rest from the window\'s start', eq(wf.map((w) => Math.round(w.t * FPS)), [0, 0, 8, 20]), wf);
  const v1: Timeline = { version: 'v1', fps: FPS, width: 1080, height: 1920, at: '', markers: [], tracks: [{ id: 'V1', kind: 'video', name: 'P', clips: [{ id: 'v', src: 'assets/films/x/a.mp4', in: 0, out: 5, at: s(40) }] }, ...t2.tracks] };
  const win = windowOf(v1, [q], 40, 80);
  const wc = win.w.tl.tracks.find((t) => t.kind === 'captions')!;
  const back = lineCue(wc.clips[0], wc, FPS);
  ok('the window\'s line draws the same steps on the window\'s clock', eq(back.steps?.map((x) => [Math.round(x.a * FPS), x.n]), [[0, 2], [8, 3], [20, 4]]), back.steps);

  // a version compare
  const plain: Timeline = { ...t2, tracks: [{ ...t2.tracks[0], reveal: undefined, clips: [line('l1', 24, 48, 'Who opened\nthe door?')] }] };
  const withW: Timeline = { ...plain, tracks: [{ ...plain.tracks[0], clips: [c] }] };
  ok('words on a track drawn whole: the same render', sameCut(plain, withW));
  const switched: Timeline = { ...withW, tracks: [{ ...withW.tracks[0], reveal: 'words' }] };
  ok('the switch to word by word: another render, said in words', !sameCut(withW, switched) && changeWords(cutChanges(withW, switched), 'the master') === '1 subtitles track set to word by word since the master', changeWords(cutChanges(withW, switched)));
  const retimed: Timeline = { ...switched, tracks: [{ ...switched.tracks[0], clips: [{ ...c, words: W('Who opened the door?', 0.2, 0.4, 1, 1.5) }] }] };
  ok('a line re-timed: "1 subtitle line retimed"', changeWords(cutChanges(switched, retimed)) === '1 subtitle line retimed since', changeWords(cutChanges(switched, retimed)));
  ok('a render part reads the same again', sameCut(renderPart(retimed), retimed) && sameCut(renderPart(renderPart(retimed)), retimed));
}

// ---- the page's edits (commit 2): the words stay on the lips
{
  const text = 'Who opened the door?';
  // the line from frame 24 for 48 frames; words at frames 0, 12, 24, 36 of the line
  const mk = (): Timeline => ({ version: 'v1', fps: FPS, width: 1080, height: 1920, at: '', markers: [], tracks: [
    { id: 'V1', kind: 'video', name: 'Picture', clips: [{ id: 'v1', src: 'assets/films/x/a.mp4', in: 0, out: 4, at: 0 }] },
    { id: 'C1', kind: 'captions', name: 'Subtitles', reveal: 'words', clips: [line('l1', 24, 48, text, W(text, 0, 0.5, 1, 1.5))] },
  ] });
  const C = { trackId: 'C1', clipId: 'l1' };
  const of = (t: Timeline | undefined, id = 'l1') => t?.tracks.find((x) => x.id === 'C1')!.clips.find((c) => c.id === id);
  const fr = (c?: TimelineClip) => c?.words?.map((w) => Math.round(w.t * FPS)).join(' ');
  const mv = moveClip(mk(), C, 10, false)?.tl;
  ok('a move keeps the times', fr(of(mv)) === '0 12 24 36' && Math.round(of(mv)!.at * FPS) === 34, of(mv));
  const head = trimClip(mk(), C, 'head', 6, false)?.tl;
  ok('a head trimmed by 6 f: times 6 f earlier, the first clamped to 0', fr(of(head)) === '0 6 18 30', of(head));
  const grown = trimClip(head!, C, 'head', -6, false)?.tl;
  ok('the head grown back: the times move on with it (the word clamped by the trim stays with the frames it showed on)', fr(of(grown)) === '6 12 24 36', of(grown));
  const tail = trimClip(mk(), C, 'tail', -20, false)?.tl;
  ok('a tail trimmed to 28 f: a word past it shows on the last frame', fr(of(tail)) === '0 12 24 27', of(tail));
  const sp = splitClip(mk(), C, 24 + 20)?.tl;
  const right = sp?.tracks.find((x) => x.id === 'C1')!.clips.find((c) => c.id !== 'l1');
  ok('a split: the left keeps its words, the right its own from its start', of(sp)?.text === 'Who opened' && fr(of(sp)) === '0 12' && right?.text === 'the door?' && fr(right) === '4 16', [of(sp), right]);
  const rt = retypeLine(mk(), C, 'Who opened that old door?')?.tl;
  ok('retyped: kept words keep their times, a new word between its neighbours, a gone word drops', !!rt && eq(of(rt)!.words, [{ t: 0, text: 'Who' }, { t: 0.5, text: 'opened' }, { t: 0.833333, text: 'that' }, { t: 1.166667, text: 'old' }, { t: 1.5, text: 'door?' }]), of(rt)?.words);
  const gone = retypeLine(mk(), C, 'Something else')?.tl;
  ok('retyped to words that match none: the times go (the line shows whole)', !!gone && of(gone)!.words === undefined && !('words' in of(gone)!));
  // the film under the line: frames 30 to 42 of the cut (6 to 18 of the line) taken out
  const t1 = mk().tracks[1];
  followFilm(t1, { kind: 'cut', from: 30, to: 42 }, FPS);
  ok('a stretch inside the line taken out: words in it where it was cut, the rest back by it', fr(t1.clips[0]) === '0 6 12 24', t1.clips[0]);
  const t2 = mk().tracks[1];
  followFilm(t2, { kind: 'cut', from: 12, to: 36 }, FPS);
  ok('the line\'s start taken out: its times from its new start', fr(t2.clips[0]) === '0 0 12 24' && Math.round(t2.clips[0].at * FPS) === 12, t2.clips[0]);
  // the drop check takes what the page made
  ok('every edit above leaves words the drop check accepts', [mv, head, grown, tail, sp, rt].every((t) => t && wordsDropProblems(t).length === 0), [mv, head, grown, tail, sp, rt].map((t) => t && wordsDropProblems(t)));
}

// ---- fade in: strength by frame, shared by the player and the render
{
  ok('the fade lasts 4 frames at 24 and 25 fps, 5 at 30', fadeFrames(24) === 4 && fadeFrames(25) === 4 && fadeFrames(30) === 5);
  ok('a line: 0.25, 0.5, 0.75, then full; nothing before it', eq([-1, 0, 1, 2, 3, 4, 40].map((k) => fadeStrength(k, 48, FPS)), [0, 0.25, 0.5, 0.75, 1, 1, 1]));
  ok('a step of 2 frames: half, then full on its last frame', eq([0, 1].map((k) => fadeStrength(k, 2, FPS)), [0.5, 1]) && eq(fadeRamp(2, FPS), [0.5]));
  ok('a step of 1 frame: full at once (no ramp)', fadeStrength(0, 1, FPS) === 1 && eq(fadeRamp(1, FPS), []));
  ok('the ramp of a line', eq(fadeRamp(48, FPS), [0.25, 0.5, 0.75]));
  // word by word: steps at 2 (8 long), 10 (1 long), 11 (2 long), 13 (2 long, to the end of a line of 15 frames)
  const st = [{ f: 2, n: 1 }, { f: 10, n: 2 }, { f: 11, n: 4 }, { f: 13, n: 5 }];
  ok('word by word: before the first word nothing', eq(fadeAt(st, 15, 1, FPS), { from: 0, s: 0 }));
  ok('word by word: the first word fades from its frame', eq(fadeAt(st, 15, 2, FPS), { from: 0, s: 0.25 }) && eq(fadeAt(st, 15, 5, FPS), { from: 0, s: 1 }));
  ok('word by word: a step of 1 frame is full at once', eq(fadeAt(st, 15, 10, FPS), { from: 1, s: 1 }));
  ok('word by word: a 2-frame step fades only its new words (3 and 4), half then full', eq(fadeAt(st, 15, 11, FPS), { from: 2, s: 0.5 }) && eq(fadeAt(st, 15, 12, FPS), { from: 2, s: 1 }));
  ok('word by word: the last step, 2 frames to the line\'s end, is full on its last frame', eq(fadeAt(st, 15, 13, FPS), { from: 4, s: 0.5 }) && eq(fadeAt(st, 15, 14, FPS), { from: 4, s: 1 }));
  ok('a whole line: from word 0', eq(fadeAt(undefined, 48, 1, FPS), { from: 0, s: 0.5 }));

  const c = line('l1', 24, 48, 'Who opened\nthe door?', W('Who opened the door?', 0.1, 0.4, 1, 1.5));
  const off = lineCue(c, { kind: 'captions' }, FPS);
  ok('fade off: the cue of before, no fade field', eq(off, { a: s(24), b: s(24) + s(48), lines: ['Who opened', 'the door?'] }) && !('fade' in off), off);
  ok('fade off on a word-by-word track: the steps of before', eq(lineCue(c, { kind: 'captions', reveal: 'words', fade: false }, FPS), lineCue(c, { kind: 'captions', reveal: 'words' }, FPS)));
  ok('fade on, whole line: the ramp on the cue', eq(lineCue(c, { kind: 'captions', fade: true }, FPS).fade, [0.25, 0.5, 0.75]));
  const ws = lineCue(c, { kind: 'captions', reveal: 'words', fade: true }, FPS);
  ok('fade on, word by word: each step its own ramp, none on the cue', !ws.fade && eq(ws.steps?.map((x) => x.fade ?? []), [[0.25, 0.5, 0.75], [0.25, 0.5, 0.75], [0.25, 0.5, 0.75], [0.25, 0.5, 0.75]]), ws.steps);
  const t2: Timeline = { version: 'v1', fps: FPS, width: 1080, height: 1920, at: '', markers: [], tracks: [{ id: 'C1', kind: 'captions', name: 'S', clips: [c] }] };
  ok('fade off: the player\'s line has no fade', !('fade' in shownLines(t2)[0]));
  const t3: Timeline = { ...t2, tracks: [{ ...t2.tracks[0], fade: true }] };
  ok('fade on: the player\'s line fades', shownLines(t3)[0].fade === true);
  ok('fade on: another render, said in words', !sameCut(t2, t3) && changeWords(cutChanges(t2, t3), 'the master') === '1 subtitles track set to fade in since the master', changeWords(cutChanges(t2, t3)));
  ok('fade false is the same render as no fade', sameCut(t2, { ...t2, tracks: [{ ...t2.tracks[0], fade: false }] }));
  ok('a render part keeps the fade', sameCut(renderPart(t3), t3) && !sameCut(renderPart(t3), t2));

  // the phone's stream: a window starting 2 frames into a fading line keeps the line's own start, so its fade goes on
  const v1 = (tr: TimelineTrack): Timeline => ({ version: 'v1', fps: FPS, width: 1080, height: 1920, at: '', markers: [], tracks: [{ id: 'V1', kind: 'video', name: 'P', clips: [{ id: 'v', src: 'assets/films/x/a.mp4', in: 0, out: 5, at: s(26) }] }, tr] });
  const qOn = lineCue(c, t3.tracks[0], FPS), qOff = lineCue(c, t2.tracks[0], FPS);
  const wOn = windowOf(v1(t3.tracks[0]), [qOn], 26, 60).w.tl.tracks.filter((t) => t.kind === 'captions');
  ok('stream window, fade on: one fading track, the line from its own start (2 frames before the window)', wOn.length === 1 && wOn[0].fade === true && Math.round(wOn[0].clips[0].at * FPS) === -2, wOn);
  const back = lineCue(wOn[0].clips[0], wOn[0], FPS);
  ok('the window\'s line draws the same ramp from the same frame', eq(back.fade, [0.25, 0.5, 0.75]) && Math.round(back.a * FPS) === -2, back);
  const wOff = windowOf(v1(t2.tracks[0]), [qOff], 26, 60).w.tl.tracks.filter((t) => t.kind === 'captions');
  ok('stream window, fade off: as before (C1, cut at the window\'s start, no fade)', wOff.length === 1 && wOff[0].id === 'C1' && !('fade' in wOff[0]) && wOff[0].clips[0].at === 0 && wOff[0].clips[0].id === 'q0', wOff);
}

checks().then(() => {
  console.log(`${n - bad} of ${n} passed`);
  process.exit(bad ? 1 : 0);
});
