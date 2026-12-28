// The microphone of the record page: one recording at a time, and every way it can end. Not React, and the browser is handed in
// (`Mic`), so that each ending is tested without one (scripts/record-page-test.ts); useRecorder.ts is the page's side.
//
//   asked for on a tap ─ refused, no microphone, taken by another app ─────────────→ idle, with a `problem`
//          │
//      recording ─ Stop, or 3 minutes ─ sound heard ──────────────────────────────→ idle, and `onTake` has the recording
//          │                         └─ flat, or under half a second ─────────────→ idle, `silent`: thrown away
//          ├─ the screen locks, a call, another app, the microphone goes ──────────→ idle, `cut`: thrown away
//          └─ the page is left ────────────────────────────────────────────────────→ idle, thrown away
//
// Whatever the ending, it runs once, and gives back the microphone (the orange dot goes, and an iPhone plays to the
// loudspeaker again), the wake lock and the level meter.
export type Problem = 'none' | 'refused' | 'missing' | 'busy' | 'silent' | 'cut';
export interface RecorderState {
  phase: 'idle' | 'asking' | 'recording' | 'stopping';
  /** The line it records, or recorded last. */
  line?: string;
  problem?: Problem;
  /** The microphone was there once: it is not asked for at the top any more. */
  used?: true;
  /** It stopped by itself, at MAX_SECONDS. */
  full?: true;
}
/** What changes many times a second while it records, read apart so that only the bar is drawn again. */
export interface Running { /** Since it began, in whole seconds. */ seconds: number; /** 0 to 1, for the bar. */ level: number }
export interface Take { line: string; blob: Blob; ext: 'm4a' | 'webm'; seconds: number }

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
  meter: () => { watch: (stream: MediaStream) => void; level: () => number | undefined; close: () => void };
  /** Keeps the screen on; undefined where that cannot be. */
  awake: () => Promise<{ release: () => Promise<void> } | undefined>;
  /** Calls back when the page goes out of sight, at once when it is; returns what stops that. */
  hidden: (cb: () => void) => () => void;
  now: () => number;
}

export const MAX_SECONDS = 180;
const MIN_SECONDS = 0.5;
/** Quieter than this all along (about -60 dBFS) is no voice: the microphone is covered, or gives nothing. */
const FLAT = 0.001;
const TICK_MS = 60;
/** A recorder that does not end by then never will. */
const END_MS = 4000;

/** What a refused getUserMedia means. */
export function problemOf(e: unknown): Problem {
  const name = (e as { name?: string } | null)?.name;
  return name === 'NotAllowedError' || name === 'SecurityError' ? 'refused' : name === 'NotFoundError' || name === 'OverconstrainedError' ? 'missing' : 'busy';
}

/** The bar: quiet speech shows, a loud voice does not stick to the end. */
export const barOf = (rms: number): number => Math.min(1, Math.max(0, (20 * Math.log10(Math.max(rms, 1e-6)) + 60) / 50));

export function createRecorder(mic: Mic, onTake: (t: Take) => void) {
  let state: RecorderState = { phase: 'idle' };
  let running: Running = { seconds: 0, level: 0 };
  const listeners = new Set<() => void>();
  const set = (p: Partial<RecorderState>) => { state = { ...state, ...p }; listeners.forEach((f) => f()); };
  const run = (r: Running) => { running = r; listeners.forEach((f) => f()); };
  const rest = (problem?: Problem, full?: true) => set({ phase: 'idle', problem, full });
  /** Ends what runs now; undefined while nothing does. */
  let end: ((how: 'stop' | 'full' | 'cut' | 'leave') => void) | undefined;
  /** Each start has its number, so that a microphone that comes late is given back. */
  let turn = 0;

  async function start(line: string): Promise<void> {
    if (state.phase !== 'idle') return;
    const kind = mic.there() ? mic.type() : undefined;
    if (!kind) { set({ line, problem: 'none' }); return; }
    const mine = ++turn;
    run({ seconds: 0, level: 0 });
    set({ phase: 'asking', line, problem: undefined, full: undefined });
    const meter = mic.meter();
    const undo: (() => void)[] = [() => meter.close()];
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
    let began = mic.now();
    let took = 0;
    const listen = () => { const l = meter.level(); if (l !== undefined) loudest = Math.max(loudest ?? 0, l); return l ?? 0; };

    const over = () => {                                  // the one way out, once
      if (end !== finish) return;
      end = undefined;
      giveBack();
      if (ending === 'leave') { rest(); return; }
      const blob = new Blob(chunks, { type: recorder.mimeType || kind.mime });
      if (ending === 'cut' || !ending || !blob.size) { rest('cut'); return; }
      // a meter that never ran says nothing about the sound: then the Mac's own ear decides
      if (took < MIN_SECONDS || (loudest !== undefined && loudest < FLAT)) { rest('silent'); return; }
      rest(undefined, ending === 'full' ? true : undefined);
      onTake({ line, blob, ext: kind.ext, seconds: took });
    };
    const finish = (how: 'stop' | 'full' | 'cut' | 'leave') => {
      if (ending) { if (how === 'leave') { ending = how; over(); } return; }     // stopped already: what comes now takes nothing away
      ending = how;
      took = (mic.now() - began) / 1000;
      if (how === 'cut' || how === 'leave') { try { if (recorder.state !== 'inactive') recorder.stop(); } catch { /* it ended by itself */ } over(); return; }
      set({ phase: 'stopping' });
      const late = setTimeout(over, END_MS);
      undo.push(() => clearTimeout(late));
      try { recorder.stop(); } catch { over(); }
    };
    end = finish;

    recorder.ondataavailable = (e) => { if (e.data.size) chunks.push(e.data); };
    recorder.onstop = over;                               // without our asking (the microphone went), `ending` is empty: cut off
    recorder.onerror = () => finish('cut');
    for (const t of stream.getTracks()) {
      const gone = () => finish('cut');
      t.addEventListener('ended', gone);
      t.addEventListener('mute', gone);
      undo.push(() => { t.removeEventListener('ended', gone); t.removeEventListener('mute', gone); });
    }
    undo.push(mic.hidden(() => finish('cut')));
    if (end !== finish) { giveBack(); return; }            // out of sight already, while the browser asked
    try { meter.watch(stream); } catch { /* no meter: the bar stays still, and the recording goes on */ }
    try { recorder.start(); } catch { finish('cut'); return; }
    began = mic.now();
    const tick = setInterval(() => {
      if (ending) return;
      const s = (mic.now() - began) / 1000;
      const level = barOf(listen());
      if (s >= MAX_SECONDS) finish('full');
      else run({ seconds: Math.floor(s), level });
    }, TICK_MS);
    undo.push(() => clearInterval(tick));
    set({ phase: 'recording', used: true });
    const lock = await mic.awake().catch(() => undefined);
    if (lock) { if (end === finish) undo.push(() => void lock.release().catch(() => undefined)); else void lock.release().catch(() => undefined); }
  }

  /** The browser's question alone, with nothing recorded: the first tap on the page. True when it may be used. */
  async function allow(): Promise<boolean> {
    if (state.phase !== 'idle') return false;
    if (!mic.there() || !mic.type()) { set({ problem: 'none' }); return false; }
    const mine = ++turn;
    set({ phase: 'asking', line: undefined, problem: undefined, full: undefined });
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
    /** The page goes: nothing is kept and nothing is said. */
    leave: () => { turn++; if (end) end('leave'); else if (state.phase === 'asking') rest(); },
    get: () => state,
    running: () => running,
    subscribe: (f: () => void) => { listeners.add(f); return () => { listeners.delete(f); }; },
  };
}
export type Recorder = ReturnType<typeof createRecorder>;
