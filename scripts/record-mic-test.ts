// npx tsx scripts/record-mic-test.ts
// The record page's recorder (#219, src/components/record/recorder.ts) with a browser stood in: a recording that ends as it
// should, and every way it can end otherwise: refused, no microphone, taken by another app, nothing heard, too short, cut off
// (the page out of sight, the microphone gone or muted, the browser's recorder failing or stopping by itself, one that never
// ends), 3 minutes, the page left, before and after the microphone came. After each one the microphone, the wake lock and the
// meter are given back, and nothing is kept but a good recording. And a scene played through (#222, heard.ts): in order, with its
// pauses, each file looked up at its turn, one thing at a time on the page; paused from outside, broken off, refused. The real microphone is tried by hand.
// And a talk (#247): the same recorder, handing the sound out in pieces and keeping what a cut-off recording has. The screen goes dark:
// with sound going on, with the microphone silenced and back, or not back, with clocks that stood still.
import { mock } from 'node:test';
import { createRow, turnAfter } from '../src/components/record/heard';
import { barOf, createRecorder, LONG_OFF_MS, MAX_SECONDS, problemOf, type Mic, type Piece, type Take } from '../src/components/record/recorder';

let checks = 0;
function check(what: string, ok: boolean, got?: unknown): void {
  checks++;
  if (!ok) { console.log(`FAIL · ${what}${got === undefined ? '' : ` · ${JSON.stringify(got)}`}`); throw new Error(`failed: ${what}`); }
  console.log(`ok · ${what}`);
}
mock.timers.enable({ apis: ['setTimeout', 'setInterval'] });
let clock = 0;
/** The clock on the wall: it goes on while a phone sleeps. */
let wall = 1_800_000_000_000;
const settle = async () => { for (let i = 0; i < 10; i++) await Promise.resolve(); };
const pass = (s: number) => { for (let i = 0; i < Math.round(s * 20); i++) { clock += 50; wall += 50; mock.timers.tick(50); } };
/** The phone sleeps: no timer runs, and only the clock on the wall goes on. */
const sleeps = (s: number) => { wall += s * 1000; };

class Track extends EventTarget { live = true; muted = false; stop() { this.live = false; } }
type Odd = Partial<{ there: boolean; type: undefined; refuse: string; loud: number | undefined; hidden: boolean; silentEnd: boolean; empty: boolean; noStart: boolean; noMeter: boolean; dark: boolean; muted: boolean }>;
/** A talk's recorder: it stops by itself after so many seconds. */
const TALK = 1800;
/** Calls that must never be made (recorder.ts `Keeping`). */
let forbidden = 0;
/** One recorder on a browser made for the case. */
function stage(odd: Odd = {}, talk = false) {
  const track = new Track(); track.muted = !!odd.muted;
  const got: Take[] = [];
  const pieces: Piece[] = [], begun: string[] = [], nothing: string[] = [], last: string[] = [];
  const on = { see: undefined as ((visible: boolean) => void) | undefined, asked: 0, takes: false, every: undefined as number | undefined, lost: undefined as (() => void) | undefined, lock: 0, meter: 0, opened: 0, hide: undefined as (() => void) | undefined, recorder: undefined as Fake | undefined, letIn: undefined as (() => void) | undefined };
  class Fake {
    state = 'inactive'; mimeType = 'audio/mp4'; ondataavailable?: (e: { data: Blob }) => void; onstop?: () => void; onerror?: () => void;
    requestData() { forbidden++; }
    pause() { forbidden++; }
    start(every?: number) { on.every = every; if (odd.noStart) throw new Error('no'); this.state = 'recording'; }
    stop() { if (this.state === 'inactive') throw new Error('inactive'); this.state = 'inactive'; if (!odd.silentEnd) void Promise.resolve().then(() => { if (!odd.empty) this.ondataavailable?.({ data: new Blob(['sound']) }); this.onstop?.(); }); }
  }
  const mic: Mic = {
    there: () => odd.there ?? true,
    type: () => ('type' in odd ? undefined : { mime: 'audio/mp4', ext: 'm4a' }),
    open: async () => {
      if (odd.refuse) throw Object.assign(new Error('x'), { name: odd.refuse });
      if (wait) await new Promise<void>((r) => { on.letIn = r; });
      on.opened++;
      return { getTracks: () => [track] } as unknown as MediaStream;
    },
    record: () => (on.recorder = new Fake()) as unknown as MediaRecorder,
    meter: () => { on.meter++; return { watch: () => { if (odd.noMeter) throw new Error('sample rates differ'); }, level: () => ('loud' in odd ? odd.loud : 0.1), close: () => { on.meter--; } }; },
    awake: async () => { on.asked++; if (odd.dark || on.takes) { if (odd.dark) return undefined; throw Object.assign(new Error('x'), { name: 'NotAllowedError' }); } on.lock++; return { release: async () => { on.lock--; }, addEventListener: (_: 'release', f: () => void) => { on.lost = f; } }; },
    hidden: (cb) => { on.hide = cb; if (odd.hidden) cb(); return () => { on.hide = undefined; }; },
    now: () => clock,
    // a talk: `hide` is the page that goes for good
    ...(talk ? { sight: ({ see, left }: { see: (v: boolean) => void; left: () => void }) => { on.see = see; on.hide = left; return () => { on.see = undefined; on.hide = undefined; }; }, wall: () => wall, by: () => 'Chrome 143 on iOS 18.5' } : {}),
  };
  let wait = false;
  const r = createRecorder(mic, (t) => got.push(t), talk ? { longest: TALK, every: 5000, onBegin: (line, ext) => begun.push(`${line}.${ext}`), onPiece: (p) => pieces.push(p), onNothing: (line) => nothing.push(line), onLast: (line) => last.push(line) } : undefined);
  /** The browser hands out what it has. */
  const gives = (text: string) => on.recorder!.ondataavailable!({ data: new Blob([text]) });
  const clean = () => (on.opened === 0 || !track.live) && on.lock === 0 && on.meter === 0 && !on.hide;
  return { r, got, on, track, clean, pieces, begun, nothing, last, gives, hold: () => { wait = true; }, start: async (line = 'V05') => { void r.start(line); await settle(); } };
}

async function main(): Promise<void> {
  // ---- as it should be
  let s = stage();
  await s.start();
  check('a tap: recording, with the microphone, the meter and the screen kept on', s.r.get().phase === 'recording' && s.r.get().line === 'V05' && s.on.lock === 1 && s.on.meter === 1 && s.track.live);
  pass(2.3);
  check('…the seconds count and the bar moves', s.r.running().seconds === 2 && s.r.running().level > 0.5, s.r.running());
  await s.start('V06');
  check('…another line cannot start meanwhile', s.r.get().line === 'V05' && s.on.opened === 1);
  s.r.stop(); s.r.stop();
  check('Stop: stopping', s.r.get().phase === 'stopping');
  s.on.hide?.();
  await settle();
  check('…one recording, with its length, though the screen locked right after', s.got.length === 1 && s.got[0].line === 'V05' && s.got[0].ext === 'm4a' && Math.abs(s.got[0].seconds - 2.3) < 0.06 && s.got[0].blob.size === 5 && !s.r.get().problem, s.got);
  check('…and everything is given back', s.clean() && s.r.get().phase === 'idle');
  await s.start('V07'); pass(1); s.r.stop(); await settle();
  check('…the next one works', s.got.length === 2 && s.got[1].line === 'V07' && s.clean());

  s = stage();
  await s.start(); pass(MAX_SECONDS + 1); await settle();
  check('3 minutes: it stops by itself, keeps the recording and says so', s.got.length === 1 && s.got[0].seconds >= MAX_SECONDS && s.got[0].seconds < MAX_SECONDS + 0.2 && s.r.get().full === true && s.clean(), s.got[0]?.seconds);
  await s.start(); check('…forgotten with the next', !s.r.get().full); s.r.leave();

  s = stage(); s.hold();
  void s.r.start('V05'); await settle();
  check('the screen lock is asked for before the microphone, in the tap', s.on.lock === 1 && !s.on.opened && s.r.get().phase === 'asking');
  s.on.letIn!(); await settle(); s.r.leave(); await settle(); check('…and given back', s.clean());

  // ---- it does not start
  for (const [what, odd, problem] of [
    ['http, or an app\'s own browser', { there: false }, 'none'], ['a browser that records nothing we take', { type: undefined }, 'none'],
    ['the owner said no', { refuse: 'NotAllowedError' }, 'refused'], ['no microphone', { refuse: 'NotFoundError' }, 'missing'], ['another app has it', { refuse: 'NotReadableError' }, 'busy'],
  ] as [string, Odd, string][]) {
    s = stage(odd);
    await s.start();
    check(`${what}: ${problem}`, s.r.get().problem === problem && s.r.get().phase === 'idle' && s.r.get().line === 'V05' && s.clean(), s.r.get());
    check(`…asked for at the top: ${problem}`, !(await s.r.allow()) && s.r.get().problem === problem && s.clean());
  }
  check('what an error means', problemOf(undefined) === 'busy' && problemOf({ name: 'SecurityError' }) === 'refused');
  s = stage();
  check('turned on at the top: given back at once, and not asked for there again', (await s.r.allow()) && s.r.get().used === true && s.clean() && s.got.length === 0);
  s = stage({ noStart: true });
  await s.start(); await settle();
  check('a recorder that will not start: cut off', s.r.get().problem === 'cut' && s.clean(), s.r.get());

  // ---- nothing in it
  for (const [what, odd, secs] of [['a flat level', { loud: 0.0002 }, 2], ['a meter of nothing but zeros', { loud: 0 }, 2], ['under half a second', {}, 0.3]] as [string, Odd, number][]) {
    s = stage(odd);
    await s.start(); pass(secs); s.r.stop(); await settle();
    check(`${what}: heard nothing, not kept`, s.r.get().problem === 'silent' && !s.got.length && s.clean(), s.r.get());
  }
  s = stage({ loud: undefined });
  await s.start(); pass(2); s.r.stop(); await settle();
  check('a meter that never ran says nothing: kept', s.got.length === 1 && s.clean());

  s = stage({ noMeter: true, loud: undefined });
  await s.start(); pass(2); s.r.stop(); await settle();
  check('a meter that cannot start: the recording goes on without it', s.got.length === 1 && !s.r.get().problem && s.clean(), s.r.get());

  // ---- cut off
  const CUTS: [string, (x: typeof s) => void][] = [
    ['the page out of sight (screen locked, another app)', (x) => x.on.hide!()], ['the microphone gone', (x) => x.track.dispatchEvent(new Event('ended'))], ['a call: the microphone muted', (x) => x.track.dispatchEvent(new Event('mute'))],
    ['the browser\'s recorder fails', (x) => x.on.recorder!.onerror!()], ['the browser\'s recorder stops by itself', (x) => x.on.recorder!.onstop!()],
  ];
  for (const [what, cut] of CUTS) {
    s = stage();
    await s.start(); pass(2); cut(s); await settle();
    check(`${what}: cut off, thrown away, all given back`, s.r.get().problem === 'cut' && s.r.get().phase === 'idle' && !s.got.length && s.clean(), s.r.get());
    s.r.stop(); await s.start(); pass(1); s.r.stop(); await settle();
    check('…and it can be recorded again', s.got.length === 1 && !s.r.get().problem && s.clean());
  }
  s = stage({ silentEnd: true });
  await s.start(); pass(2); s.r.stop(); pass(5); await settle();
  check('a recorder that never ends: cut off after a while', s.r.get().problem === 'cut' && s.clean());
  s = stage({ empty: true });
  await s.start(); pass(2); s.r.stop(); await settle();
  check('a recording with nothing in the file: cut off', s.r.get().problem === 'cut' && s.clean());
  s = stage({ hidden: true });
  await s.start(); await settle();
  check('out of sight before it began: nothing is recorded', s.r.get().problem === 'cut' && s.on.recorder!.state === 'inactive' && s.clean(), s.r.get());

  // ---- the page is left
  s = stage();
  await s.start(); pass(2); s.r.leave(); await settle();
  check('left while it records: nothing kept, nothing said', !s.got.length && !s.r.get().problem && s.r.get().phase === 'idle' && s.clean());
  s = stage();
  await s.start(); pass(2); s.r.stop(); s.r.leave(); await settle();
  check('left while it stops: the same', !s.got.length && !s.r.get().problem && s.clean());
  s = stage(); s.hold();
  await s.start(); s.r.leave(); s.on.letIn!(); await settle();
  check('left while the browser asks: a microphone that comes late is given back', s.on.opened === 1 && !s.on.recorder && s.r.get().phase === 'idle' && s.clean());

  // ---- a talk: handed out in pieces, and kept however it ends
  s = stage();
  await s.start();
  check('a line of the record page is asked for in one piece', s.on.every === undefined && s.r.get().phase === 'recording');
  s.r.leave();
  const words = async (x: typeof s) => (await Promise.all(x.pieces.map((p) => p.blob.text()))).join('|');
  s = stage({}, true);
  await s.start('T1');
  check('a talk is asked for in pieces, and nobody hears of it at once', s.on.every === 5000 && !s.begun.length && s.r.get().phase === 'recording');
  pass(0.6);
  check('…from half a second on it is a recording', s.begun.join() === 'T1.m4a');
  pass(9.4); s.gives('one '); pass(5); s.gives(''); pass(5); s.gives('two ');
  check('…its pieces come while it runs, each up to where it surely has everything, and no empty one', await words(s) === 'one |two ' && s.pieces.map((p) => Math.round(p.upTo)).join() === '0,15' && !s.got.length, s.pieces);
  s.r.stop(); await settle();
  check('…and the last with the stop, up to the end', await words(s) === 'one |two |sound' && Math.round(s.pieces[2].upTo) === 20, s.pieces);
  check('…the browser said that this was the last', s.last.join() === 'T1');
  check('…then all of it, byte for byte the pieces', s.got.length === 1 && s.got[0].how === 'stop' && await s.got[0].blob.text() === 'one two sound' && !s.r.get().problem && s.clean(), s.got);

  for (const [what, cut] of CUTS.filter(([w]) => !w.includes('muted'))) {
    s = stage({}, true);
    await s.start('T1'); pass(10); s.gives('one ');
    if (what.includes('by itself')) s.gives('sound');
    cut(s);
    const waited = what.includes('by itself') || s.r.get().phase === 'stopping';
    await settle();
    check(`a talk, ${what}: it waits for the last piece and keeps all of it`, waited && s.got.length === 1 && s.got[0].how === 'cut' && await s.got[0].blob.text() === 'one sound' && await words(s) === 'one |sound' && s.r.get().problem === 'cut' && s.clean(), [s.r.get(), s.got]);
    await s.start('T2'); pass(2); s.r.stop(); await settle();
    check('…and it goes on with the next', s.got.length === 2 && s.got[1].line === 'T2' && s.got[1].how === 'stop' && !s.r.get().problem && s.clean());
  }
  s = stage({}, true);
  await s.start('T1'); pass(2); s.on.hide!(); s.r.stop(); s.track.dispatchEvent(new Event('ended')); s.r.leave(); await settle();
  check('one thing after the other ends it: once', s.got.length === 1 && s.got[0].how === 'cut' && s.clean());
  s = stage({}, true);
  await s.start('T1'); pass(10); s.gives('one '); s.on.recorder!.state = 'inactive'; s.track.dispatchEvent(new Event('ended'));
  check('the browser had ended it already: its last piece is still waited for', s.r.get().phase === 'stopping' && !s.got.length);
  s.gives('two'); s.on.recorder!.onstop!();
  check('…and is there', s.got.length === 1 && await s.got[0].blob.text() === 'one two' && s.clean());
  s = stage({ silentEnd: true }, true);
  await s.start('T1'); pass(10); s.gives('one '); s.on.hide!();
  s.gives('two');
  pass(5); await settle();
  check('…that is not the end of it yet', !s.last.length);
  check('…a recorder that never says it ended: what came is kept after a while', s.got.length === 1 && await s.got[0].blob.text() === 'one two' && s.clean() && Math.round(s.got[0].seconds) === 10, s.got);
  s.gives('late');
  check('…and a piece that comes even later is handed on, and all of it once more', s.pieces.length === 3 && s.got.length === 2 && s.got[1].line === 'T1' && await s.got[1].blob.text() === 'one twolate' && Math.round(s.got[1].seconds) === 10 && s.r.get().phase === 'idle', s.got);
  pass(30); check('…one may still come', !s.last.length); s.on.recorder!.onstop!();
  check('…until the browser says that it ended', s.last.join() === 'T1'); pass(90); check('…once', s.last.length === 1);
  s = stage({ silentEnd: true }, true);
  await s.start('T1'); pass(4); s.gives('one'); s.on.hide!(); pass(70);
  check('a browser that never says so: after a minute nothing is waited for', s.last.join() === 'T1');
  s = stage({ silentEnd: true }, true);
  await s.start('T1'); pass(4); s.on.hide!(); pass(5); await settle();
  check('locked before its first piece, and none came: begun, and nothing in it', s.nothing.join() === 'T1' && !s.got.length && s.r.get().problem === 'cut' && s.clean());
  await s.start('T2'); pass(2); s.on.recorder!.state = 'inactive'; const first = s.pieces.length; s.r.leave(); pass(5); await settle();
  check('…the page left the same way says nothing', first === 0 && s.nothing.join() === 'T1,T2' && !s.r.get().problem);
  s = stage({ silentEnd: true }, true);
  await s.start('T1'); pass(4); const old = s.on.recorder!; s.on.hide!(); pass(5); await settle(); await s.start('T2'); pass(3);
  old.ondataavailable!({ data: new Blob(['late']) });
  check('…its piece comes while the next one records: it is kept, and the next goes on', s.got.length === 1 && s.got[0].line === 'T1' && s.got[0].how === 'cut' && s.pieces[0].line === 'T1' && s.r.get().phase === 'recording' && s.r.get().line === 'T2');
  s.r.leave();
  // a phone that sleeps: its clocks stand still, and each that is overdue runs once when it wakes, before anything else
  const clocks = new Map<object, () => void>(); const [every, clear] = [globalThis.setInterval, globalThis.clearInterval];
  s = stage({ silentEnd: true }, true);
  await s.start('T1'); pass(10); s.gives('one ');
  globalThis.setInterval = ((f: () => void) => { const id = {}; clocks.set(id, f); return id; }) as unknown as typeof setInterval;
  globalThis.clearInterval = ((id: object) => { if (!clocks.delete(id)) clear(id as unknown as number); }) as unknown as typeof clearInterval;
  s.on.hide!(); clock += 600_000; wall += 600_000; [...clocks.values()].forEach((f) => f());
  check('the phone slept while it stopped: the clocks that are late end nothing', clocks.size > 0 && s.r.get().phase === 'stopping' && !s.got.length);
  s.gives('two'); s.on.recorder!.onstop!();
  [globalThis.setInterval, globalThis.clearInterval] = [every, clear];
  check('…and the last piece is in it', s.got.length === 1 && await s.got[0].blob.text() === 'one two' && s.clean());
  s = stage({}, true);
  await s.start('T1'); pass(10); s.gives('one '); s.r.leave(); await settle();
  check('the page is left: kept too, and nothing said', s.got.length === 1 && s.got[0].how === 'cut' && await s.got[0].blob.text() === 'one sound' && !s.r.get().problem && s.clean());
  s = stage({}, true);
  await s.start('T1'); pass(MAX_SECONDS + 5);
  check('3 minutes are not the end of a talk', s.r.get().phase === 'recording' && s.r.running().seconds === MAX_SECONDS + 5);
  pass(TALK - MAX_SECONDS - 4); await settle();
  check('…its own limit is, and it is kept', s.got.length === 1 && s.got[0].how === 'full' && s.r.get().full === true && s.clean(), [s.r.get(), s.got[0]?.how, s.r.running()]);
  s = stage({}, true);
  await s.start('T1'); pass(0.3); s.r.stop(); await settle();
  check('a slip of the finger: thrown away, and nobody heard of it', s.r.get().problem === 'silent' && !s.got.length && !s.begun.length && !s.pieces.length && s.clean());
  s = stage({ loud: 0 }, true);
  await s.start('T1'); pass(19);
  check('no sound yet: it counts how long', s.r.running().quiet === 18 || s.r.running().quiet === 19, s.r.running());
  pass(2); check('…20 seconds of it', s.r.running().quiet! >= 20);
  s.r.stop(); await settle();
  check('…and it is kept all the same', s.got.length === 1 && !s.r.get().problem);
  s = stage({ loud: undefined }, true);
  await s.start('T1'); pass(30);
  check('a meter that does not run says nothing about quiet', s.r.running().quiet === 0 && !s.r.get().dims); s.r.leave();
  // ---- the screen goes dark
  s = stage({}, true); s.hold();
  void s.r.start('T1'); await settle();
  check('the screen lock is asked for in the tap, while the question for the microphone still stands', s.on.asked === 1 && s.on.lock === 1 && s.r.get().phase === 'asking');
  s.on.letIn!(); await settle(); check('…and once', s.on.asked === 1 && !s.r.get().dims);
  pass(12); s.gives('one ');
  s.on.see!(false); s.on.lock--; s.on.lost!(); pass(20); s.gives('two '); await settle();
  check('the page goes out of sight, and sound goes on: so does the recording', s.r.get().phase === 'recording' && !s.r.get().dims && s.r.running().seconds === 32 && await words(s) === 'one |two ', s.r.get());
  s.on.see!(true); await settle();
  check('…seen again: the screen lock is asked for once more', s.on.asked === 2 && s.on.lock === 1);
  pass(3); s.r.stop(); await settle();
  let was = s.got[0].seen!;
  check('…one recording, whole, and what the phone did stands with it', s.got.length === 1 && s.got[0].how === 'stop' && Math.round(s.got[0].seconds) === 35 && !s.got[0].holes && JSON.stringify([was.hidden, was.muted, was.dark, was.lock.map(([, w]) => w), was.end, was.by, was.bytes]) === JSON.stringify([[[12, 32]], [], { pieces: 1, bytes: 4 }, ['on', 'taken back', 'on'], 'stop', 'Chrome 143 on iOS 18.5', 13]) && s.clean(), was);
  s = stage({}, true);
  await s.start('T1'); pass(10); s.gives('one '); s.on.see!(false); s.track.dispatchEvent(new Event('mute')); pass(1); sleeps(72);
  check('silenced in the dark: it waits', s.r.get().phase === 'recording' && s.r.get().off === true && !s.got.length);
  s.on.see!(true); pass(1); s.track.dispatchEvent(new Event('unmute')); await settle(); pass(1);
  check('…and goes on by itself, with what is missing said, and a clock that counts what is there', s.r.get().phase === 'recording' && !s.r.get().off && s.r.get().holes!.length === 1 && Math.round(s.r.get().holes![0].at) === 10 && Math.round(s.r.get().holes![0].seconds) === 74 && s.r.running().seconds === 11, [s.r.get(), s.r.running()]);
  pass(2); s.r.stop(); await settle(); was = s.got[0].seen!;
  check('…the same recording, as long as its sound', s.got.length === 1 && Math.round(s.got[0].seconds) === 13 && s.got[0].holes!.length === 1 && was.seconds === 87 && JSON.stringify([was.hidden, was.muted, was.still]) === '[[[10,83]],[[10,84]],[[11,83.1]]]', [s.got[0].seconds, was]);
  s = stage({}, true);
  await s.start('T1'); pass(10); s.gives('one '); s.on.see!(false); s.track.dispatchEvent(new Event('mute')); sleeps(60); s.on.see!(true); pass(4);
  check('seen again, and the microphone stays off: a moment to come back', s.r.get().phase === 'recording');
  pass(1.5); await settle();
  check('…then what is there is kept, and it says that it was taken away', s.got.length === 1 && s.got[0].how === 'cut' && s.got[0].taken === wall - 65_500 && !s.got[0].holes && Math.round(s.got[0].seconds) === 10 && s.got[0].seen!.end === 'the microphone stayed off' && s.r.get().problem === 'cut' && s.clean(), s.got[0]);
  // back, and away again a moment later: the sleep before is counted once, or the recording would be shorter than nothing, and thrown away
  for (const [what, between] of [['told one after the other', 1], ['all told together', 0]] as const) {
    s = stage({}, true);
    await s.start('T1'); pass(10); s.gives('one '); s.on.see!(false); sleeps(600); s.on.see!(true);
    s.track.dispatchEvent(new Event('mute')); s.track.dispatchEvent(new Event('unmute')); pass(between);
    s.track.dispatchEvent(new Event('mute')); pass(2); s.track.dispatchEvent(new Event('unmute')); pass(5); s.r.stop(); await settle();
    check(`silenced twice within a moment after a sleep (${what}): nothing is lost, and the sleep counts once`, s.got.length === 1 && !s.nothing.length && Math.abs(s.got[0].seconds - 15 - between) < 0.2 && s.got[0].holes!.map((h) => Math.round(h.seconds)).join() === '600,2', [s.nothing, s.got[0]?.seconds, s.got[0]?.holes]);
  }
  // silenced, and given back when nobody thinks of it any more
  const half = LONG_OFF_MS / 1000;
  s = stage({}, true);
  await s.start('T1'); pass(10); s.gives('one '); s.on.see!(false); s.track.dispatchEvent(new Event('mute')); pass(1); sleeps(half - 30); s.track.dispatchEvent(new Event('unmute')); pass(5); await settle();
  check('back after a little under half an hour: it goes on', s.r.get().phase === 'recording' && s.r.get().holes?.length === 1); s.r.leave(); await settle();
  for (const [what, ends] of [
    ['in the dark, by the microphone\'s own word', (x) => { sleeps(half + 600); x.track.dispatchEvent(new Event('unmute')); }],
    ['seen again first', (x) => { sleeps(half + 600); x.on.see!(true); x.track.dispatchEvent(new Event('unmute')); }],
    ['and the page ran all the time: at half an hour, not when it is given back', () => { pass(half); }],
  ] as [string, (x: ReturnType<typeof stage>) => void][]) {
    s = stage({}, true);
    await s.start('T1'); pass(10); s.gives('one '); s.on.see!(false); s.track.dispatchEvent(new Event('mute')); pass(1);
    ends(s); await settle(); pass(20); await settle();
    const [one] = s.got;
    check(`silenced for over half an hour (${what}): it doesn't go on by itself, and is kept up to there`, s.r.get().phase === 'idle' && s.on.opened === 1 && s.clean() && one.how === 'cut' && Math.round(one.seconds) === 10 && !one.holes && one.away! >= half && one.away! < half + 602 && wall - one.taken! >= LONG_OFF_MS, [s.r.get(), one]);
  }
  s = stage({}, true);
  await s.start('T1'); pass(8); s.track.dispatchEvent(new Event('mute')); pass(0.6); s.track.dispatchEvent(new Event('unmute')); pass(2);
  check('silenced for a moment: no word about it', s.r.get().phase === 'recording' && !s.r.get().holes); s.r.stop(); await settle(); check('…but written down', s.got[0].seen!.muted.length === 1);
  s = stage({}, true);
  await s.start('T1'); pass(10); s.track.dispatchEvent(new Event('mute')); pass(3); s.r.stop(); await settle();
  check('Pause while the microphone is away: the hole is said there, too', s.got[0].how === 'stop' && Math.round(s.got[0].seconds) === 10 && Math.round(s.got[0].holes![0].seconds) === 3, s.got[0]);
  s = stage({}, true);
  await s.start('T1'); pass(27); s.gives('one '); s.on.see!(false); s.track.dispatchEvent(new Event('mute')); pass(30);
  check('silenced in the dark for longer than it waits in sight, with the clocks going: it waits on', s.r.get().phase === 'recording' && s.r.get().off === true);
  sleeps(150); s.r.stop(); await settle();
  check('…and Pause says all of it', Math.round(s.got[0].seconds) === 27 && Math.round(s.got[0].holes![0].at) === 27 && Math.round(s.got[0].holes![0].seconds) === 180, s.got[0]);
  s = stage({}, true);
  await s.start('T1'); pass(10); s.gives('one '); s.on.see!(false); pass(100);
  check('no piece for long in the dark: the phone may hold them back', s.r.get().phase === 'recording');
  s.on.see!(true); s.gives('two '); pass(20); check('…and gives them when it is seen again', s.r.get().phase === 'recording'); s.r.leave(); await settle();
  s = stage({}, true);
  await s.start('T1'); pass(10); s.gives('one '); s.track.dispatchEvent(new Event('mute')); sleeps(300); clock += 300_000; pass(1);
  check('a tick that comes late counts for a second at most', s.r.get().phase === 'recording' && s.r.get().off === true); s.r.leave(); await settle();
  for (const first of ['the events', 'a tick']) {
    s = stage({}, true);
    await s.start('T1'); pass(10); s.gives('one '); s.on.see!(false); sleeps(90); if (first === 'a tick') pass(0.1);
    s.track.dispatchEvent(new Event('mute')); s.track.dispatchEvent(new Event('unmute')); s.on.see!(true); pass(1);
    check(`silenced and back told together after a sleep, ${first} first: missing since it fell asleep`, s.r.get().holes?.length === 1 && Math.abs(s.r.get().holes![0].at - 10) < 0.2 && Math.abs(s.r.get().holes![0].seconds - 90) < 0.3 && s.r.running().seconds === 11, [s.r.get().holes, s.r.running()]);
    s.r.leave(); await settle();
  }
  s = stage({}, true);
  await s.start('T1'); pass(30); wall -= 3_600_000; pass(35); s.r.stop(); await settle();
  check('the phone’s clock is set back: the recording is as long as it was', s.got.length === 1 && Math.round(s.got[0].seconds) === 65, s.got[0]?.seconds);
  s = stage({}, true);
  await s.start('T1'); const began = [clock, wall];
  // each rounded in its own way, and never in step: the larger step of both would run ahead
  for (let i = 1; i <= 12_000; i++) { clock = began[0] + i * 50 + (i % 2 ? 0.9 : 0); wall = began[1] + Math.floor(i * 50 + (i % 3 ? 0.6 : -0.6)); mock.timers.tick(50); }
  s.r.stop(); await settle();
  check('two clocks that are not in step, over ten minutes: as long as it was', Math.abs(s.got[0].seconds - 600) < 0.1, s.got[0].seconds);
  s = stage({ muted: true, loud: 0 }, true);
  await s.start('T1'); pass(3);
  check('a microphone that is given and gives nothing: said', s.r.get().off === true && s.r.running().seconds === 0);
  pass(2.5); await settle();
  check('…and not recorded: no silence is kept', s.r.get().problem === 'busy' && s.r.get().phase === 'idle' && !s.got.length && !s.begun.length && s.clean(), s.r.get());
  s = stage({ muted: true }, true);
  await s.start('T1'); pass(0.3); s.track.dispatchEvent(new Event('unmute')); pass(5); s.r.stop(); await settle();
  check('…one that only takes a moment: it records, without a word', s.got.length === 1 && !s.got[0].holes && Math.round(s.got[0].seconds) === 5, s.got[0]);
  // nobody tells of it: the phone just slept, and the recorder with it
  const kilo = (n: number) => 'x'.repeat(n * 100);
  const dark = async (after: number[], slept: number) => {
    const x = stage({}, true); await x.start('T1');
    for (let i = 0; i < 4; i++) { pass(5); x.gives(kilo(5)); }
    x.on.see!(false); if (slept) sleeps(slept); else for (let i = 0; i < 8; i++) { pass(5); x.gives(kilo(5)); }
    x.on.see!(true); for (const n of after) { pass(5); x.gives(kilo(n)); }
    return x;
  };
  s = await dark([5, 5, 5], 60);
  check('a phone that slept without a word: too few bytes for the time, and that is said as a guess', s.r.get().holes?.length === 1 && s.r.get().holes![0].guess === true && Math.abs(s.r.get().holes![0].seconds - 60) < 1.5 && Math.abs(s.r.running().seconds - 35) <= 1, [s.r.get().holes, s.r.running()]); s.r.leave(); await settle();
  s = await dark([5, 5, 5], 0);
  check('…as many as before: nothing is missing, and nothing said', !s.r.get().holes && s.r.running().seconds >= 74, s.r.get()); s.r.leave(); await settle();
  s = await dark([65, 5, 5], 60);
  check('…all of it at once when the page is seen again: the same', !s.r.get().holes, s.r.get()); s.r.leave(); await settle();
  s = stage({}, true);
  await s.start('T1'); pass(10); s.gives('one '); pass(31); await settle();
  check('no more sound comes, and nobody says why: kept, and taken away', s.got.length === 1 && !!s.got[0].taken && s.got[0].seen!.end === 'no more sound came', s.got[0]);
  s = stage({}, true);
  await s.start('T1'); pass(10); s.gives('one '); s.on.see!(false); sleeps(600); pass(0.2); await settle();
  check('the page stood still for ten minutes: that alone ends nothing', s.r.get().phase === 'recording'); s.on.hide!(); await settle();
  check('…the page goes for good: it ends, and nobody took the microphone', s.got[0].how === 'cut' && !s.got[0].taken && s.got[0].seen!.end === 'the page was left' && s.got[0].seen!.still.length === 1 && s.clean(), s.got[0]);

  s = stage({ dark: true }, true);
  await s.start('T1');
  check('the screen can\'t be kept on: said, and it records', s.r.get().dims === true && s.r.get().phase === 'recording'); s.r.leave(); await settle();
  s = stage({}, true);
  await s.start('T1'); pass(1); s.on.takes = true; s.on.lock--; s.on.lost!(); await settle();
  check('…also when the browser takes that back in the middle', s.r.get().dims === true && s.r.get().phase === 'recording');
  s.on.takes = false; s.on.see!(false); s.on.see!(true); await settle(); check('…until it gives it again', !s.r.get().dims && s.on.lock === 1);
  s.r.stop(); await settle(); await s.start('T2');
  check('…and forgotten with the next', !s.r.get().dims); s.r.stop(); s.on.lost!(); await settle();
  check('…given back by us at the end, it says nothing', !s.r.get().dims);
  for (const odd of [{ noStart: true }] as Odd[]) {
    s = stage(odd, true);
    await s.start('T1'); await settle();
    check('it never began: cut off, nothing kept, all given back', s.r.get().problem === 'cut' && s.r.get().phase === 'idle' && !s.got.length && !s.begun.length && s.clean(), s.r.get());
  }

  check('no piece was ever asked for out of turn, and nothing paused (requestData, pause)', forbidden === 0);

  // ---- a scene played through (heard.ts), with a player stood in
  type Line = Parameters<typeof turnAfter>[0]['lines'][number];
  const table = () => {
    const stops = new Set<(how: 'end' | 'broke' | 'paused') => void>(), takes = new Set<() => void>();
    const on = { started: [] as string[], hushed: 0, dead: new Set<string>(), refuses: false };
    /** What each line sounds like now, by its number; the pause before the second is 0.5 s, and none before the others. */
    const sounds: Record<string, string | undefined> = { V01: 'a', V02: 'b', V03: 'c' };
    const lines = ['V01', 'V02', 'V03'].map((id) => ({ id, gap: id === 'V02' ? 0.5 : 0 }) as unknown as Line);
    const row = createRow({
      start: async (p) => { on.started.push(p); return on.refuses ? 'refused' : on.dead.has(p) ? 'dead' : 'plays'; }, hush: () => { on.hushed++; [...takes].forEach((f) => f()); },
      stopped: (f) => { stops.add(f); return () => { stops.delete(f); }; }, taken: (f) => { takes.add(f); return () => { takes.delete(f); }; },
    });
    row.sees((_, last) => turnAfter({ lines }, (l) => { const p = sounds[l.id]; return p ? { path: p, seconds: 1, lead: 0, tail: 0 } : undefined; }, last));
    const say = async (how: 'end' | 'broke' | 'paused') => { [...stops].forEach((f) => f(how)); await settle(); };
    return { row, on, sounds, say, end: () => say('end'), take: () => [...takes].forEach((f) => f()), free: () => !stops.size && !takes.size };
  };
  const seen = (t: ReturnType<typeof table>) => [t.on.started.join(''), t.row.get()?.line].join(' ');
  const begun = async () => { const t = table(); t.row.play('S1'); await settle(); return t; };
  let t = await begun();
  check('a scene: what else plays goes quiet, the first line starts and is lit', t.on.hushed === 1 && seen(t) === 'a V01' && t.row.get()?.scene === 'S1');
  await t.end();
  check('…the script\'s pause, with the line before still lit', seen(t) === 'a V01');
  pass(0.6); await settle();
  check('…then the next', seen(t) === 'ab V02');
  await t.end(); check('…at once where there is no pause', seen(t) === 'abc V03');
  await t.end(); check('…and at the end nothing is lit and nothing listens', seen(t) === 'abc ' && t.free());
  t = await begun(); await t.end(); t.take(); pass(1); await settle();
  check('something else plays or records in a pause: the scene stops, and nothing starts over it', seen(t) === 'a ' && t.free());
  t = await begun(); t.row.stop(); await t.end(); pass(1);
  check('Stop: over, and quiet', seen(t) === 'a ' && t.on.hushed === 2 && t.free());
  t = await begun(); t.row.play('S2'); await settle(); await t.end(); pass(0.6); await settle();
  check('another scene: the first one ends, and only the new one goes on', t.row.get()?.scene === 'S2' && t.on.started.join('') === 'aab', t.on.started);
  t = await begun(); t.sounds.V01 = 'A'; t.sounds.V02 = 'B'; await t.end(); t.sounds.V02 = 'β'; pass(0.6); await settle();
  check('a file with another address by its turn (saved meanwhile, or made again): the one of now, looked up after the pause', seen(t) === 'aβ V02' && t.row.get()?.path === 'β', t.on.started);
  t = table(); t.sounds.V02 = undefined; t.row.play('S1'); await settle(); t.sounds.V02 = 'b'; await t.end(); pass(0.6); await settle();
  check('a line that has a sound only since the scene began is heard, too', seen(t) === 'ab V02');
  t = await begun(); t.sounds.V02 = t.sounds.V03 = undefined; await t.end(); await settle();
  check('…and when none is left to hear, it is over', seen(t) === 'a ' && t.free());
  t = await begun(); await t.say('paused'); pass(1); await settle();
  check('paused from outside (a call, the lock screen): it ends there', seen(t) === 'a ' && t.free());
  t = await begun(); await t.end(); await t.say('paused'); pass(1); await settle();
  check('…and in the pause between two lines', seen(t) === 'a ' && t.free());
  t = await begun(); await t.say('broke'); pass(0.6); await settle();
  check('a file that breaks off: the next line', seen(t) === 'ab V02');
  t = table(); t.on.dead.add('b'); t.row.play('S1'); await settle(); await t.end(); pass(0.6); await settle();
  check('a line that does not play is passed over', seen(t) === 'abc V03');
  await t.say('broke');
  check('…once, and the last one that breaks off ends it', seen(t) === 'abc ' && t.free());
  t = table(); t.on.dead.add('a'); t.row.play('S1'); await settle(); await t.say('broke'); pass(0.6); await settle();
  check('…the first one, too, said twice by the browser', seen(t) === 'ab V02', seen(t));
  t = table(); t.on.refuses = true; t.row.play('S1'); await settle();
  check('the browser lets nothing play: it ends there', seen(t) === 'a ' && t.free());

  check('the bar: silence is empty, speech shows, loud is not over the end', barOf(0) === 0 && barOf(0.01) > 0.3 && barOf(0.01) < 0.5 && barOf(1) === 1);
  console.log(`\n${checks} checks passed`);
}

main().then(() => process.exit(0), (e: unknown) => { console.error(e); process.exit(1); });
