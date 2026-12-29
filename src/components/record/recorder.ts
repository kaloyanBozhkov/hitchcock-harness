// The microphone of the record page and of a talk: one recording at a time, and every way it can end. Not React, and the browser is
// handed in (`Mic`), so that each ending is tested without one (scripts/record-mic-test.ts); useRecorder.ts is the page's side.
//
//   asked for on a tap ─ refused, no microphone, taken by another app ─────────────→ idle, with a `problem`
//          │
//      recording ─ Stop, or 3 minutes ─ sound heard ──────────────────────────────→ idle, and `onTake` has the recording
//          │                         └─ flat, or under half a second ─────────────→ idle, `silent`: thrown away
//          ├─ the screen locks, a call, another app, the microphone goes ──────────→ idle, `cut`: thrown away
//          └─ the page is left ────────────────────────────────────────────────────→ idle, thrown away
//
// A talk (`Keeping`) is minutes long and can't be said again, so there it is handed out in pieces while it runs, and whatever ends
// it, it is kept up to there: also one cut off, once the recorder has given its last piece, also a quiet one, also when the page
// is left. The page going out of sight doesn't end it (the screen locks, another app), nor does a microphone that is only silenced: it goes
// on by itself when that is over, unless it took half an hour (`away`): `holes` says what is missing, and `seen` keeps what the phone did. A piece that comes after that hands it over once more. Only one under half a second, a slip of the finger, is thrown away, and nobody was handed a piece of it.
//
// Whatever the ending, it runs once, and gives back the microphone (the orange dot goes, and an iPhone plays to the
// loudspeaker again), the wake lock and the level meter.
import type { Seen } from '@/lib/talk';

export type Problem = 'none' | 'refused' | 'missing' | 'busy' | 'silent' | 'cut';
export interface RecorderState {
  phase: 'idle' | 'asking' | 'recording' | 'stopping';
  /** The line it records, or recorded last. */
  line?: string;
  problem?: Problem;
  /** The microphone was there once: it is not asked for at the top any more. */
  used?: true;
  /** It stopped by itself, at MAX_SECONDS or `Keeping.longest`. */
  full?: true;
  /** The screen can't be kept on: the phone may lock while it records. */
  dims?: true;
  /** Of a talk: the phone keeps the microphone from us just now. */
  off?: true;
  /** …and did for so long, at this second of the recording: nothing of that is in it. */
  holes?: readonly Hole[];
}
/** `guess`: no event told of it, only too few bytes for the time. */
export interface Hole { at: number; seconds: number; guess?: true }
/** What changes many times a second while it records, read apart so that only the bar is drawn again. */
export interface Running { /** Since it began, in whole seconds. */ seconds: number; /** 0 to 1, for the bar. */ level: number; /** For so many whole seconds there was no sound at all; 0 where the meter does not run. */ quiet?: number }
export interface Take { line: string; blob: Blob; ext: 'm4a' | 'webm'; seconds: number; /** Only where a recording is kept however it ends (`Keeping`): how it did. */ how?: 'stop' | 'full' | 'cut'; /** The microphone was taken away, at this moment on the wall's clock: it was neither the owner nor the page that ended it. */ taken?: number; /** …it was only silenced, and for so many seconds that the recording did not go on by itself. */ away?: number; holes?: readonly Hole[]; seen?: Seen }
/** Sound that came while it records. `upTo`: it has everything up to this second at least. `at`: the second it came. */
export interface Piece { line: string; blob: Blob; ext: 'm4a' | 'webm'; upTo: number; at: number }
/** For a recording that can't be said again. The pieces together are the recording, byte for byte. They come by the clock (`every`) and at the end,
 *  never by requestData(): pieces cut that way and joined did not play on an iPhone. Nor is the recorder ever paused: Safari has a fault after it
 *  (WebKit 279432). scripts/record-mic-test.ts counts both. */
export interface Keeping {
  /** It stops by itself after so many seconds. */
  longest: number;
  /** A piece is asked for every so many milliseconds. Safari gives sound alone in larger ones, about every 10 s. */
  every: number;
  /** It is long enough to be kept. Before its first piece. */
  onBegin: (line: string, ext: 'm4a' | 'webm') => void;
  onPiece: (p: Piece) => void;
  /** It was begun, and is over without any sound so far. */
  onNothing: (line: string) => void;
  /** The browser said that it ended, or has said nothing for so long that no piece is waited for any more. One that comes all the same is still handed on. */
  onLast: (line: string) => void;
}

/** What a recording needs of the browser. */
export interface Mic {
  /** Whether there is a microphone to ask for at all: not on http, nor in some apps' own browsers. */
  there: () => boolean;
  /** The sound, unprocessed. */
  open: () => Promise<MediaStream>;
  /** Of these, the first the browser can record. */
  type: () => { mime: string; ext: 'm4a' | 'webm' } | undefined;
  record: (stream: MediaStream, mime: string) => MediaRecorder;
  /** The loudness now, as the root of the mean square of the samples; undefined while the meter does not run. Begun in the tap: Safari wants that. */
  meter: () => { watch: (stream: MediaStream) => void; level: () => number | undefined; close: () => void; /** The page is seen again: a phone may have stopped it. */ wake?: () => void };
  /** Keeps the screen on; undefined where that cannot be. */
  awake: () => Promise<{ release: () => Promise<void>; /** The browser took it back by itself. */ addEventListener?: (type: 'release', f: () => void) => void } | undefined>;
  /** Calls back when the page goes out of sight, at once when it is; returns what stops that. */
  hidden: (cb: () => void) => () => void;
  now: () => number;
  /** For a talk, in the place of `hidden`: whether the page can be seen, each time that changes, and that it goes for good. */
  sight?: (on: { see: (visible: boolean) => void; left: () => void }) => () => void;
  /** The clock on the wall: `now` can stand still while the phone sleeps. */
  wall?: () => number;
  /** Which browser it is, in a few words. */
  by?: () => string;
}

export const MAX_SECONDS = 180;
const MIN_SECONDS = 0.5;
/** Quieter than this all along (about -60 dBFS) is no voice: the microphone is covered, or gives nothing. */
const FLAT = 0.001;
const TICK_MS = 60;
/** The microphone is away for so long while the page can be seen and runs: it does not come back by itself. */
const OFF_MS = 5000;
/** Silenced for so long, a recording does not go on by itself when the microphone is back: nobody thinks of it any more, and it would hear
 *  whoever is in the room. */
export const LONG_OFF_MS = 30 * 60 * 1000;
/** No sound was handed out for so long while the page ran, though it was before: the recorder is dead. */
const DEAD_MS = 30_000;
/** A tick that comes so late: the page stood still. */
const STILL_MS = 3000;
/** A silence under this is no hole worth a word. */
const HOLE_SECONDS = 1;
const MANY = 60;
/** What a recorder gives a second is known after so long; and a guess at a hole is worth a word from so much on. */
const STEADY_SECONDS = 8;
const GUESS_SECONDS = 5;
/** A recorder that does not end by then never will. */
const END_MS = 4000;
/** For a talk that time is counted in ticks. A phone that was locked stops every clock; unlocked, each one that is overdue runs once, at once, and
 *  before the last piece comes. One long clock would end the recording there; of these, one tick is gone. */
const END_TICKS = 8;
/** So many seconds, counted in the same way, a talk's last piece may come after that. */
const LAST_TICKS = 60;

/** Why a recording ended: the page went for good. */
const LEFT = 'the page was left';
const STAYED_OFF = 'the microphone stayed off';
const LONG_OFF = 'the microphone was off for too long to go on alone';

/** What a refused getUserMedia means. */
export function problemOf(e: unknown): Problem {
  const name = (e as { name?: string } | null)?.name;
  return name === 'NotAllowedError' || name === 'SecurityError' ? 'refused' : name === 'NotFoundError' || name === 'OverconstrainedError' ? 'missing' : 'busy';
}

/** The bar: quiet speech shows, a loud voice does not stick to the end. */
export const barOf = (rms: number): number => Math.min(1, Math.max(0, (20 * Math.log10(Math.max(rms, 1e-6)) + 60) / 50));

/** The page's own clock, for a recording of many minutes. It can stand still while the phone sleeps: the one on the wall counts instead for a step
 *  that is ahead by a second or more. Not for less, since both are rounded and that would add up; and that one can be set back. */
const AHEAD_MS = 1000;
function steady({ now, wall = now }: Mic): () => number {
  let [a, b, t] = [now(), wall(), 0];
  return () => {
    const [x, y] = [now(), wall()];
    const own = Math.max(0, x - a);
    t += y - b - own >= AHEAD_MS ? y - b : own;
    [a, b] = [x, y];
    return t;
  };
}

export function createRecorder(mic: Mic, onTake: (t: Take) => void, keeping?: Keeping) {
  const longest = keeping?.longest ?? MAX_SECONDS;
  let state: RecorderState = { phase: 'idle' };
  let running: Running = { seconds: 0, level: 0 };
  const listeners = new Set<() => void>();
  const set = (p: Partial<RecorderState>) => { state = { ...state, ...p }; listeners.forEach((f) => f()); };
  const run = (r: Running) => { running = r; listeners.forEach((f) => f()); };
  const rest = (problem?: Problem, full?: true) => set({ phase: 'idle', problem, full, off: undefined });
  /** Ends what runs now; undefined while nothing does. */
  let end: ((how: 'stop' | 'full' | 'cut' | 'leave', why?: string) => void) | undefined;
  /** Each start has its number, so that a microphone that comes late is given back. */
  let turn = 0;

  /** Keeps the screen on, and asks again when the page is seen again; a phone lets go of it when it locks. `live`: it still records. */
  function keepOn(note: (what: string) => void, undo: (f: () => void) => void, live: () => boolean): (visible: boolean) => void {
    let held: Awaited<ReturnType<Mic['awake']>>;
    let over = false;
    let visible = true;
    let asking = false;
    let askedAt = -Infinity;
    const ask = async () => {
      if (asking || held || over) return;
      asking = true;
      askedAt = mic.now();
      let why = 'missing';
      const got = await mic.awake().catch((e: unknown) => { why = `refused: ${(e as { name?: string } | null)?.name ?? 'no word why'}`; return undefined; });
      asking = false;
      if (over || !live()) { void got?.release().catch(() => undefined); return; }
      note(got ? 'on' : why);
      held = got;
      set({ dims: got ? undefined : true });
      got?.addEventListener?.('release', () => {
        if (held !== got || over || !live()) return;
        held = undefined;
        note('taken back');
        // one that is taken back at once each time is not asked for all the time
        if (visible && mic.now() - askedAt > OFF_MS) void ask(); else if (visible) set({ dims: true });
      });
    };
    undo(() => { over = true; void held?.release().catch(() => undefined); });
    void ask();
    return (v) => { visible = v; if (v) void ask(); };
  }

  async function start(line: string): Promise<void> {
    if (state.phase !== 'idle') return;
    const kind = mic.there() ? mic.type() : undefined;
    if (!kind) { set({ line, problem: 'none' }); return; }
    const mine = ++turn;
    run({ seconds: 0, level: 0 });
    set({ phase: 'asking', line, problem: undefined, full: undefined, dims: undefined, off: undefined, holes: undefined });
    const undo: (() => void)[] = [];
    // the first thing in the tap: a phone's browser gives the screen lock only then, and the question for the microphone can take long
    const since = { at: () => 0 };
    const lock: Seen['lock'] = [];
    const screen = keepOn((what) => { if (lock.length < MANY) lock.push([since.at(), what]); }, (f) => undo.push(f), () => mine === turn && (state.phase === 'asking' || state.phase === 'recording'));
    const meter = mic.meter();
    undo.push(() => meter.close());
    const giveBack = () => { for (const f of undo.splice(0)) try { f(); } catch { /* gone already */ } };
    let stream: MediaStream;
    let recorder: MediaRecorder;
    try {
      stream = await mic.open();
      undo.push(() => stream.getTracks().forEach((t) => t.stop()));
      if (mine !== turn) { giveBack(); return; }          // left while the browser asked
      recorder = mic.record(stream, kind.mime);
    } catch (e) {
      giveBack();
      if (mine === turn) rest(problemOf(e));
      return;
    }

    const chunks: Blob[] = [];
    let ending: 'stop' | 'full' | 'cut' | 'leave' | undefined;
    let loudest: number | undefined;
    const clock = keeping ? steady(mic) : mic.now;
    let began = clock();
    let took = 0;
    /** Seconds in which the microphone gave nothing: the recorder leaves them out. */
    let away = 0;
    let off: { at: number; since: number; ran: number } | undefined;
    let holes: readonly Hole[] = [];
    let why = '';
    let lostAt = 0;
    let offFor = 0;
    /** When the page ran last, and the last time it stood still. */
    let wallTicked = began;
    let stood = { from: -Infinity, to: -Infinity };
    /** When the microphone came back last: the time before that is counted. */
    let backAt = -Infinity;
    let visible = true;
    const seen: Omit<Seen, 'by' | 'seconds' | 'end' | 'lock'> = { hidden: [], muted: [], still: [], dark: { pieces: 0, bytes: 0 }, bytes: 0 };
    /** By the clock on the wall, to the tenth. */
    const wallAt = () => Math.max(0, Math.round((clock() - began) / 100) / 10);
    const opens = (L: [number, number?][], at = wallAt()) => { if (L.length < MANY) L.push([at]); };
    const closes = (L: [number, number?][]) => { const x = L.at(-1); if (x && x.length < 2) L[L.length - 1] = [x[0], wallAt()]; };
    since.at = wallAt;
    let started = false;
    let heardAt = 0;
    /** So much is recorded: without what the microphone did not give. */
    const sofar = () => (clock() - began) / 1000 - away - (off ? (clock() - off.since) / 1000 : 0);
    const listen = () => { const l = meter.level(); if (l !== undefined) loudest = Math.max(loudest ?? 0, l); if (l === undefined || l >= FLAT) heardAt = sofar(); return l ?? 0; };
    // what is handed out while it runs: nothing before it is long enough to be kept
    let begun = false;
    let lastAt = 0;
    const held: Piece[] = [];
    const handOut = () => {
      if (!keeping || ((ending ? took : sofar()) < MIN_SECONDS)) return;
      if (!begun) { begun = true; keeping.onBegin(line, kind.ext); }
      held.splice(0).forEach(keeping.onPiece);
    };

    let stopped = false;
    /** For so long, while the page ran, no sound was handed out; and that some was at all. */
    let quietFor = 0;
    let came = false;
    let waits: ReturnType<typeof setInterval> | undefined;
    /** No piece is to come any more. */
    const last = () => { clearInterval(waits); waits = undefined; if (begun) keeping?.onLast(line); };
    const over = () => {                                  // the one way out, once
      if (end !== finish) return;
      end = undefined;
      giveBack();
      if (keeping) { kept(); return; }
      if (ending === 'leave') { rest(); return; }
      const blob = new Blob(chunks, { type: recorder.mimeType || kind.mime });
      if (ending === 'cut' || !ending || !blob.size) { rest('cut'); return; }
      // a meter that never ran says nothing about the sound: then the Mac's own ear decides
      if (took < MIN_SECONDS || (loudest !== undefined && loudest < FLAT)) { rest('silent'); return; }
      rest(undefined, ending === 'full' ? true : undefined);
      onTake({ line, blob, ext: kind.ext, seconds: took });
    };
    /** All that is there. A piece that comes after it (a phone that was locked) hands it over once more. */
    const deliver = () => {
      handOut();
      const how = ending === 'stop' || ending === 'full' ? ending : 'cut';
      onTake({
        line, blob: new Blob(chunks, { type: recorder.mimeType || kind.mime }), ext: kind.ext, seconds: took, how, ...(holes.length ? { holes } : {}),
        ...(how === 'cut' && ending !== 'leave' && why !== LEFT ? { taken: lostAt || (mic.wall ?? mic.now)(), ...(why === LONG_OFF ? { away: offFor } : {}) } : {}),
        seen: { by: mic.by?.() ?? '', seconds: endedAt, ...seen, lock: [...lock], end: how === 'cut' ? why || 'the recorder stopped by itself' : how },
      });
    };
    let endedAt = 0;
    const kept = () => {
      if (!ending) { took = sofar(); endedAt = wallAt(); }                         // the browser stopped it by itself
      const [asked, some] = [ending === 'stop' || ending === 'full', took >= MIN_SECONDS && chunks.length > 0];
      if (!some && begun) keeping?.onNothing(line);
      rest(ending === 'leave' || (asked && some) ? undefined : asked && chunks.length ? 'silent' : !some && why === STAYED_OFF ? 'busy' : 'cut', ending === 'full' && some ? true : undefined);
      if (some) deliver();
      if (stopped) { last(); return; }
      let ticks = LAST_TICKS;
      waits = setInterval(() => { if (--ticks <= 0) last(); }, 1000);
    };
    /** The microphone gives sound again: what is missing is said, and the recording goes on. */
    const back = (missing = true) => {
      if (!off) return;
      const seconds = (clock() - off.since) / 1000;
      const at = off.at;
      away += seconds;
      off = undefined;
      backAt = clock();
      closes(seen.muted);
      heardAt = sofar();
      if (missing && seconds >= HOLE_SECONDS) holes = [...holes, { at, seconds }];
      set({ off: undefined, holes: holes.length ? holes : undefined });
    };
    /** Too few bytes for the time since the page went out of sight, or stood still, and nobody said why: a phone that sleeps gives no event.
     *  Looked at with the second piece after that, since the first can still have what lay in the recorder. */
    let even = { at: 0, bytes: 0 };
    let first: { at: number; bytes: number } | undefined;
    let doubt: { at: number; from: { at: number; bytes: number }; pieces: number } | undefined;
    const doubts = () => { if (came && !doubt) doubt = { at: sofar(), from: even, pieces: 0 }; };
    const weigh = () => {
      const now = { at: sofar(), bytes: seen.bytes };
      if (!first) first = now;
      if (!doubt) { even = now; return; }
      if (!visible || off || ++doubt.pieces < 2) return;
      const { at, from } = doubt;
      doubt = undefined;
      const rate = from.at - first.at >= STEADY_SECONDS ? (from.bytes - first.bytes) / (from.at - first.at) : 0;
      const missing = rate ? now.at - from.at - (now.bytes - from.bytes) / rate : 0;
      even = now;
      if (missing < GUESS_SECONDS || missing < (now.at - from.at) / 2) return;
      away += missing;
      holes = [...holes, { at, seconds: missing, guess: true }];
      set({ holes });
    };
    const finish = (how: 'stop' | 'full' | 'cut' | 'leave', because = '') => {
      if (keeping && ending) return;                       // its last piece is on its way, whatever comes now
      offFor = off ? (clock() - off.since) / 1000 : 0;
      lostAt = (mic.wall ?? mic.now)() - offFor * 1000;
      if (off) back(how !== 'cut');
      if (ending) { if (how === 'leave') { ending = how; over(); } return; }     // stopped already: what comes now takes nothing away
      ending = how;
      why = because;
      took = sofar();
      endedAt = wallAt();
      if (!started || (!keeping && (how === 'cut' || how === 'leave'))) { try { if (recorder.state !== 'inactive') recorder.stop(); } catch { /* it ended by itself */ } over(); return; }
      set({ phase: 'stopping' });
      let ticks = keeping ? END_TICKS : 1;
      const late = setInterval(() => { if (--ticks <= 0) over(); }, END_MS / ticks);
      undo.push(() => clearInterval(late));
      // one that ended by itself has its last piece still to give
      try { recorder.stop(); } catch { if (!keeping) over(); }
    };
    end = finish;

    recorder.ondataavailable = (e) => {
      if (e.data.size) chunks.push(e.data);
      if (!keeping) return;
      if (e.data.size) { quietFor = 0; came = true; seen.bytes += e.data.size; if (!visible) { seen.dark.pieces++; seen.dark.bytes += e.data.size; } if (!ending) weigh(); }
      // what comes now was put together after the last time, so it has everything up to then; the last one has it all
      if (e.data.size) held.push({ line, blob: e.data, ext: kind.ext, upTo: ending ? took : lastAt, at: ending ? took : sofar() });
      lastAt = sofar();
      if (end === finish) handOut(); else if (e.data.size && took >= MIN_SECONDS) deliver();
    };
    recorder.onstop = () => { stopped = true; if (end === finish) over(); else if (keeping) last(); };                               // without our asking (the microphone went), `ending` is empty: cut off
    recorder.onerror = () => finish('cut', 'the recorder failed');
    // told only when the phone woke up: it is so since the page stood still
    const silenced = () => {
      if (off || ending) return;
      const t = clock();
      const [ran, from] = [Math.max(wallTicked, backAt), Math.max(stood.from, backAt)];
      const since = t - ran >= STILL_MS ? ran : t - stood.to < STILL_MS && stood.to - from >= STILL_MS ? from : t;
      off = { at: sofar() - (t - since) / 1000, since, ran: 0 };
      opens(seen.muted, Math.max(0, Math.round((since - began) / 100) / 10));
      set({ off: true });
    };
    /** Then it ends where the silence began, whether that is over or not. */
    const tooLong = () => { if (!off || clock() - off.since < LONG_OFF_MS) return false; finish('cut', LONG_OFF); return true; };
    for (const t of stream.getTracks()) {
      const gone = () => finish('cut', 'the microphone was taken away');
      const heard = () => { if (!tooLong()) back(); };
      const mute = keeping ? silenced : gone;
      t.addEventListener('ended', gone);
      t.addEventListener('mute', mute);
      if (keeping) t.addEventListener('unmute', heard);
      undo.push(() => { t.removeEventListener('ended', gone); t.removeEventListener('mute', mute); t.removeEventListener('unmute', heard); });
    }
    if (keeping && mic.sight) {
      undo.push(mic.sight({
        see: (v) => { if (v === visible) return; visible = v; if (v) { closes(seen.hidden); meter.wake?.(); if (off) off.ran = 0; } else { opens(seen.hidden); doubts(); } screen(v); },
        left: () => finish('cut', LEFT),
      }));
    } else undo.push(mic.hidden(() => finish('cut', LEFT)));
    if (end !== finish) { giveBack(); return; }            // out of sight already, while the browser asked
    try { meter.watch(stream); } catch { /* no meter: the bar stays still, and the recording goes on */ }
    try { if (keeping) recorder.start(keeping.every); else recorder.start(); } catch { finish('cut'); return; }
    started = true;
    began = clock();
    let ticked = mic.now();
    wallTicked = began;
    // one that is given and gives nothing: silence would be recorded, and no event tells of it
    if (keeping && stream.getTracks().some((t) => t.muted)) silenced();
    const tick = setInterval(() => {
      if (ending) return;
      if (keeping) {
        const ran = Math.min(1000, mic.now() - ticked);
        ticked = mic.now();
        if (clock() - wallTicked >= STILL_MS) {
          stood = { from: wallTicked, to: clock() };
          if (seen.still.length < MANY) seen.still.push([Math.max(0, Math.round((wallTicked - began) / 100) / 10), wallAt()]);
          if (!off) doubts();
        }
        wallTicked = clock();
        if (tooLong()) return;
        if (off && visible && (off.ran += ran) >= OFF_MS) { finish('cut', STAYED_OFF); return; }
        // in the dark a phone may hold them back until it is seen again
        if (!off && visible && came && (quietFor += ran) >= DEAD_MS) { finish('cut', 'no more sound came'); return; }
      }
      const s = sofar();
      const level = barOf(listen());
      if (s >= longest) finish('full');
      else run({ seconds: Math.floor(s), level, quiet: Math.floor(s - heardAt) });
      if (!begun) handOut();
    }, TICK_MS);
    undo.push(() => clearInterval(tick));
    set({ phase: 'recording', used: true });
  }

  /** The browser's question alone, with nothing recorded: the first tap on the page. True when it may be used. */
  async function allow(): Promise<boolean> {
    if (state.phase !== 'idle') return false;
    if (!mic.there() || !mic.type()) { set({ problem: 'none' }); return false; }
    const mine = ++turn;
    set({ phase: 'asking', line: undefined, problem: undefined, full: undefined, dims: undefined });
    try {
      (await mic.open()).getTracks().forEach((t) => t.stop());
      if (mine === turn) { set({ used: true }); rest(); }
      return true;
    } catch (e) {
      if (mine === turn) rest(problemOf(e));
      return false;
    }
  }

  return {
    start, allow,
    stop: () => end?.('stop'),
    /** The page goes: nothing is said, and nothing is kept but a talk (`Keeping`). */
    leave: () => { turn++; if (end) end('leave', LEFT); else if (state.phase === 'asking') rest(); },
    get: () => state,
    running: () => running,
    subscribe: (f: () => void) => { listeners.add(f); return () => { listeners.delete(f); }; },
  };
}
export type Recorder = ReturnType<typeof createRecorder>;
