'use client';
// The phone's notes at a stop (the user, on an iPhone with Wispr Flow, the dictation keyboard: "when I
// stop, the moment where I stop should be the moment where I can leave a note about it"; after a note play goes on by
// itself; "It should collect as markers on the timeline that you sent together when you finish the pass"). What a note
// is and what Alma reads: notesForAlma.ts. Here: the note box with its moment, the stops it follows, the flags on the
// phone's lane, the one button that sends the pass, and a list of the events a phone gives (`?notedebug=1`).
//
// A stop is any end of play: the pause button, the end of the film, a frame step, a tap on the lane, and a pause the
// page did not make (ownPause.ts). The ones the page did not make, while it plays:
//   - a `pause` event on the player's element (iOS pauses the page's media when the microphone starts for dictation,
//     for a call or another app's sound), not at the file's end;
//   - the page hidden (`visibilitychange`; Wispr Flow can open its own app to start a recording).
// Each is a stop at the frame the player was showing (the file's own clock for one file), so the note's moment is the
// exact frame the picture stopped on. A `play` the page did not ask for while it is stopped (iOS can resume media
// after an interruption ends) is paused again, so dictating never starts the film behind the user's back.
//
// Dictation with Wispr Flow, the orders handled:
//   A. pause first: tap pause (the box takes focus inside that tap, so the keyboard comes up) → the note's moment is
//      that frame → tap Wispr's record → words land in the box → Save (or the keyboard's send) → the marker, and play
//      goes on from there.
//   B. focus first, while it plays: tap the box (the film keeps playing; the chip follows the playhead) → the keyboard
//      → tap record → iOS pauses the media (`pause` event, or the page hidden while Wispr's app starts the session) →
//      that frame is the note's moment, the box keeps its focus → words → Save → the marker, play goes on.
//   B'. the same with no event at all: the first words in the box while it plays stop the film there.
// A stop that comes while the box already holds words moves the note to that stop.
import { useCallback, useEffect, useLayoutEffect, useMemo, useRef, useState, useSyncExternalStore } from 'react';
import type { Timeline, TimelineMarker, TimelineTrack } from '@/server/types';
import { smpte } from '@/components/lib/format';
import { useSendAsUser } from '@/components/release/AskAlma';
import { usePendingSends } from '@/components/data/thread';
import type { PendingSend } from '@/components/data/pendingSends';
import { Reveal } from '@/components/shell/Reveal';
import { cn } from '@/lib/utils';
import { flagPlaces } from './bookmarks';
import { pausedByPage, ownPause } from './ownPause';
import { markSent, noteKey, passId, passLabel, passText, sentNote, waitingNote, waitingNotes, withNote } from './notesForAlma';

// ---- the events, for `?notedebug=1` (what the user's phone does, to be read off the screen)
type Ev = { t: number; what: string };
let evs: Ev[] = [];
let debugOn = false;
const subs = new Set<() => void>();
const t0 = typeof performance !== 'undefined' ? performance.now() : 0;
/** Notes one event in the debug list (only while `?notedebug=1` is on). */
export function noteEvent(what: string): void {
  if (!debugOn) return;
  evs = [...evs.slice(-59), { t: Math.round(performance.now() - t0), what }];
  for (const s of subs) s();
}
const subscribe = (cb: () => void) => { subs.add(cb); return () => { subs.delete(cb); }; };

type AskState = 'sending' | 'sent' | 'failed';
const sleep = (ms: number) => new Promise((r) => setTimeout(r, ms));

interface CutApi {
  current?: Timeline;
  commit: (edit: { tracks: TimelineTrack[]; markers: TimelineMarker[]; base?: string }, note: string) => Promise<boolean>;
}

export interface PhoneNotesApi {
  /** Notes can be left here (the cut is the working one, not an older version viewed). */
  on: boolean;
  /** The cut's markers, with the notes saved and still on their way drawn at once. */
  markers: TimelineMarker[];
  /** The notes waiting to go, and the state of their send. */
  waiting: number;
  ask?: AskState;
  /** "Sent to Alma: 3 notes.", for a moment after a pass went. */
  said?: string;
  error?: string;
  add: (f: number, text: string) => void;
  send: () => void;
}

/** The notes of the cut and the way they go to Alma (EditPage calls it; PhoneEdit draws it). */
export function usePhoneNotes(o: { film: string; cut: CutApi; fps: number; on: boolean; cutLabel: string; where: (f: number) => string | undefined }): PhoneNotesApi {
  const { film, fps, on } = o;
  const cutRef = useRef(o.cut);
  const ctx = useRef(o);
  useEffect(() => { cutRef.current = o.cut; ctx.current = o; });
  // the notes saved and not on the cut yet (each a step of the cut, one after the other)
  const [pending, setPending] = useState<{ id: number; m: TimelineMarker }[]>([]);
  const [error, setError] = useState<string>();
  const chain = useRef<Promise<unknown>>(Promise.resolve());
  const seq = useRef(0);
  /** One step of the cut made on its newest markers, tried again while the cut is busy with another (about 4 s). */
  const step = useCallback((make: (ms: TimelineMarker[]) => TimelineMarker[] | undefined, words: string) => {
    const run = async (): Promise<boolean> => {
      for (let i = 0; i < 16; i++) {
        const c = cutRef.current, cur = c.current;
        if (cur) {
          const ms = make(cur.markers ?? []);
          if (!ms) return true;
          if (await c.commit({ tracks: cur.tracks, markers: ms, base: cur.version }, words).catch(() => false)) return true;
        }
        await sleep(250);
      }
      return false;
    };
    const p = chain.current.then(run, run);
    chain.current = p;
    return p;
  }, []);

  const add = useCallback((f: number, text: string) => {
    const t = text.trim();
    if (!t) return;
    const m = withNote([], f, fps, t)[0];
    const id = ++seq.current;
    setError(undefined);
    setPending((p) => [...p, { id, m }]);
    noteEvent(`note saved at ${smpte(f / fps, fps)}`);
    void step((ms) => withNote(ms, f, fps, t), `note for Alma at ${smpte(f / fps, fps)}: ${m.text}`).then((ok) => {
      setPending((p) => p.filter((x) => x.id !== id));
      if (!ok) setError(`The note at ${smpte(f / fps, fps)} was not kept: “${m.text}”. Save it again.`);
    });
  }, [fps, step]);

  const cutMarkers = o.cut.current?.markers;
  const markers = useMemo(() => {
    const have = new Set((cutMarkers ?? []).map(noteKey));
    const extra = pending.map((p) => p.m).filter((m) => !have.has(noteKey(m)));
    return extra.length ? [...(cutMarkers ?? []), ...extra].sort((a, b) => a.at - b.at) : cutMarkers ?? [];
  }, [cutMarkers, pending]);

  // ---- the pass: every waiting note in one message, as the user's own (the touch screen's one-tap send, as "Ask Alma
  // to use it": once; a failed send says so and the button sends that same message again)
  const sendAs = useSendAsUser(film);
  const { pending: held0, retry } = usePendingSends();
  const held = useMemo(() => {
    const m = new Map<string, PendingSend>();
    for (const p of held0) for (const c of p.context.selected) if (c.id.startsWith('phone-notes:')) m.set(c.id, p);
    return m;
  }, [held0]);
  const [asks, setAsks] = useState<Record<string, AskState>>({});
  // each pass sent from here: its notes' keys, and whether they are marked sent on the cut yet
  const [passes, setPasses] = useState<Record<string, { keys: string[]; marked?: true }>>({});
  const marking = useRef(new Set<string>());
  const [said, setSaid] = useState<string>();
  const stateOf = useCallback((id: string): AskState | undefined => {
    const p = held.get(id);
    return p ? (p.state === 'failed' ? 'failed' : p.state === 'sent' ? 'sent' : 'sending') : asks[id];
  }, [held, asks]);
  // the notes of a pass on its way are not offered again
  const going = useMemo(() => {
    const s = new Set<string>();
    for (const [id, p] of Object.entries(passes)) { const st = stateOf(id); if ((st === 'sending' || st === 'sent') && !p.marked) for (const k of p.keys) s.add(k); }
    return s;
  }, [stateOf, passes]);
  const waiting = useMemo(() => waitingNotes(cutMarkers ?? []).filter((m) => !going.has(noteKey(m))), [cutMarkers, going]);
  const id = waiting.length ? passId(waiting) : undefined;
  const ask = id ? stateOf(id) : undefined;
  // a pass that went: its notes marked sent on the cut, one step, once
  useEffect(() => {
    for (const [pid, p] of Object.entries(passes)) {
      if (p.marked || marking.current.has(pid) || stateOf(pid) !== 'sent') continue;
      marking.current.add(pid);
      const keys = new Set(p.keys), n = keys.size;
      noteEvent(`pass sent: ${n} notes`);
      void step((ms) => { const next = markSent(ms, keys, new Date().toISOString()); return next.some((m, i) => m !== ms[i]) ? next : undefined; },
        `sent ${n === 1 ? 'a note' : `${n} notes`} to Alma`).then(() => {
        setPasses((x) => ({ ...x, [pid]: { ...x[pid], marked: true } }));
        setSaid(`Sent to Alma: ${n === 1 ? 'one note' : `${n} notes`}.`);
      });
    }
  }, [stateOf, step, passes]);
  useEffect(() => { if (!said) return; const t = setTimeout(() => setSaid(undefined), 4000); return () => clearTimeout(t); }, [said]);
  // two taps in one frame: the second finds the first's mark
  const tapping = useRef(new Set<string>());
  useEffect(() => { tapping.current.clear(); });
  const send = useCallback(() => {
    if (!id || !waiting.length || tapping.current.has(id) || ask === 'sending' || ask === 'sent') return;
    tapping.current.add(id);
    const notes = waiting;
    setPasses((x) => ({ ...x, [id]: { keys: notes.map(noteKey) } }));
    // a copy of this same pass that did not go (the thread holds it as "Not sent"): that one goes again, not a second
    const failed = held.get(id);
    if (failed?.state === 'failed') { retry(failed.key); return; }
    setAsks((a) => ({ ...a, [id]: 'sending' }));
    const c = ctx.current;
    const text = passText(notes, { fps: c.fps, cut: c.cutLabel, where: c.where });
    void sendAs('', [{ id, label: passLabel(notes.length), command: text }]).catch(() => false)
      .then((ok) => setAsks((a) => ({ ...a, [id]: ok ? 'sent' : 'failed' })));
  }, [id, waiting, ask, held, retry, sendAs]);

  return { on, markers, waiting: waiting.length, ask, said, error, add, send };
}

/** The note box under the player, the pass's button under it, and what the stops do. */
export function PhoneNoteBox({ notes, box, frame, fps, playing, full, onStop, onResume }: {
  notes: PhoneNotesApi;
  /** The picture's box: the player's elements are in it. */
  box: React.RefObject<HTMLDivElement | null>;
  frame: number; fps: number; playing: boolean; full: boolean;
  /** Stop play at frame `f` (the playhead moves there). */
  onStop: (f: number) => void;
  /** Play on from the playhead. */
  onResume: () => void;
}) {
  const input = useRef<HTMLInputElement>(null);
  const [text, setText] = useState('');
  // the note's moment: set at every stop; while stopped with nothing written it follows the playhead; while it plays
  // with nothing written there is none (the chip shows where the playhead is)
  const [pin, setPin] = useState<number>();
  const was = useRef(playing);
  const live = useRef({ playing, frame, full, text });
  useLayoutEffect(() => { live.current = { playing, frame, full, text }; });
  const onStopRef = useRef(onStop);
  useLayoutEffect(() => { onStopRef.current = onStop; });
  const has = !!text.trim();
  useEffect(() => {
    const stopped = was.current && !playing;
    was.current = playing;
    // the note's moment follows the player's stops; playing with nothing written, there is none yet
    if (!playing && (stopped || !has)) setPin(frame);
    // eslint-disable-next-line react-hooks/set-state-in-effect -- as above
    else if (playing && !has) setPin(undefined);
    if (stopped) noteEvent(`stop at ${smpte(frame / fps, fps)}${has ? ' (box has words: note moved here)' : ''}`);
  }, [playing, frame, has, fps]);

  // the pauses the page did not make, and a play it did not ask for
  useEffect(() => {
    const el = box.current;
    if (!el) return;
    const media = (e: Event) => (e.target instanceof HTMLMediaElement ? e.target : undefined);
    const onPause = (e: Event) => {
      const m = media(e);
      if (!m) return;
      const own = pausedByPage(m);
      noteEvent(`pause event${own ? ' (the page\'s own)' : ''}${m.ended ? ' (ended)' : ''} at ${m.currentTime.toFixed(3)} s, page ${live.current.playing ? 'playing' : 'stopped'}`);
      if (!live.current.playing || own || m.ended) return;
      // one file: its own clock is the frame on screen; the live cut: the playhead
      const f = m instanceof HTMLVideoElement && m.dataset.file ? Math.round(m.currentTime * fps) : live.current.frame;
      noteEvent(`→ stopped by the system at ${smpte(f / fps, fps)}`);
      onStopRef.current(f);
    };
    const onPlay = (e: Event) => {
      const m = media(e);
      if (!m) return;
      noteEvent(`play event at ${m.currentTime.toFixed(3)} s, page ${live.current.playing ? 'playing' : 'stopped'}`);
      if (live.current.playing) return;
      // the system resumed it (an interruption ended): the page is stopped, so it stays stopped
      queueMicrotask(() => { if (!live.current.playing) { ownPause(m); noteEvent('→ paused again: the page is stopped'); } });
    };
    const other = (e: Event) => { const m = media(e); if (m) noteEvent(`${e.type} event at ${m.currentTime.toFixed(3)} s`); };
    el.addEventListener('pause', onPause, true);
    el.addEventListener('play', onPlay, true);
    for (const k of ['playing', 'ended', 'waiting', 'stalled']) el.addEventListener(k, other, true);
    return () => {
      el.removeEventListener('pause', onPause, true);
      el.removeEventListener('play', onPlay, true);
      for (const k of ['playing', 'ended', 'waiting', 'stalled']) el.removeEventListener(k, other, true);
    };
  }, [box, fps]);
  // the page hidden while it plays (Wispr's app starting a recording, a call, the lock button): a stop there
  useEffect(() => {
    const vis = () => {
      noteEvent(`visibilitychange: ${document.visibilityState}`);
      if (document.visibilityState === 'hidden' && live.current.playing) { noteEvent(`→ stopped: page hidden at ${smpte(live.current.frame / fps, fps)}`); onStopRef.current(live.current.frame); }
    };
    const win = (e: Event) => noteEvent(`window ${e.type}`);
    document.addEventListener('visibilitychange', vis);
    for (const k of ['blur', 'focus', 'pagehide', 'pageshow']) window.addEventListener(k, win);
    const vv = window.visualViewport;
    const vvr = () => noteEvent(`viewport ${Math.round(vv?.height ?? 0)} px high`);
    vv?.addEventListener('resize', vvr);
    return () => {
      document.removeEventListener('visibilitychange', vis);
      for (const k of ['blur', 'focus', 'pagehide', 'pageshow']) window.removeEventListener(k, win);
      vv?.removeEventListener('resize', vvr);
    };
  }, [fps]);
  // the user's own pause tap (the play button while it plays): the box takes focus inside that same tap, the one moment
  // iOS lets a page bring the keyboard up; not in full screen, where the keyboard would cover the picture
  useEffect(() => {
    const tap = (e: MouseEvent) => {
      const b = (e.target as Element | null)?.closest?.('[data-phone-edit] button[aria-label="Pause"]');
      if (!b || b.closest('[data-phone-full-bar]') || live.current.full) return;
      noteEvent('pause tapped: the box takes focus');
      input.current?.focus({ preventScroll: true });
    };
    document.addEventListener('click', tap, true);
    return () => document.removeEventListener('click', tap, true);
  }, []);

  const save = () => {
    const t = text.trim();
    if (!t) return;
    notes.add(pin ?? frame, t);
    setText('');
    input.current?.blur();
    if (!playing) onResume();
  };
  const at = pin ?? frame;
  const tc = smpte(at / fps, fps);
  return (
    <div className="flex w-full flex-col">
      <form data-phone-note onSubmit={(e) => { e.preventDefault(); save(); }}
        className="flex h-10 w-full items-center gap-2 rounded-[10px] border border-edge bg-bg pl-1.5 pr-1 transition-colors duration-200 focus-within:border-sub">
        <span data-note-at={tc} data-pinned={pin !== undefined || undefined}
          className={cn('inline-flex h-7 flex-none items-center rounded-[7px] px-2 font-mono text-[11.5px] tabular-nums transition-colors duration-200',
            pin !== undefined ? 'bg-raised text-ink' : 'text-mute')}>at {tc}</span>
        <input ref={input} data-note-input value={text} enterKeyHint="send" aria-label="Note at this moment" placeholder="Note at this moment…"
          onChange={(e) => {
            const v = e.target.value;
            // words while it plays (no stop came, or none reached the page): it stops there, the note is about that moment
            if (live.current.playing && !text.trim() && v.trim()) { noteEvent('words while playing: stop here'); onStop(live.current.frame); }
            setText(v);
          }}
          onFocus={() => noteEvent(`note box focus (${live.current.playing ? 'playing' : 'stopped'})`)}
          onBlur={() => noteEvent('note box blur')}
          className="h-full min-w-0 flex-1 bg-transparent text-[14px] text-ink outline-none placeholder:text-mute" />
        <button type="submit" data-note-save data-empty={!has || undefined}
          className={cn('inline-flex h-8 flex-none cursor-pointer items-center rounded-[8px] bg-ink px-3 text-[13px] font-medium text-bg transition-opacity duration-200', !has && 'opacity-40')}>Save</button>
      </form>
      {notes.error && <p role="alert" data-note-error className="m-0 pt-1.5 text-[12px] text-warn duration-200 animate-in fade-in-0">{notes.error}</p>}
      <Reveal open={notes.waiting > 0 || !!notes.said}>
        <div className="pt-2">
          {notes.waiting > 0 ? (
            <button type="button" data-notes-send={notes.ask ?? 'open'} onClick={notes.send} disabled={notes.ask === 'sending' || notes.ask === 'sent'}
              className="flex h-10 w-full cursor-pointer items-center justify-center rounded-[10px] border border-edge-strong text-[14px] font-medium text-ink transition-opacity duration-200 disabled:cursor-default disabled:opacity-50">
              <span key={notes.ask === 'sending' ? 's' : 'o'} className="duration-200 animate-in fade-in-0">
                {notes.ask === 'sending' ? 'Sending notes to Alma…' : `Send notes to Alma · ${notes.waiting}`}
              </span>
            </button>
          ) : (
            <p role="status" data-notes-sent className="m-0 flex h-10 items-center justify-center text-[13px] text-sub duration-200 animate-in fade-in-0">{notes.said}</p>
          )}
          {notes.ask === 'failed' && notes.waiting > 0 && <p role="alert" data-notes-failed className="m-0 pt-1.5 text-[12px] text-warn duration-200 animate-in fade-in-0">The notes did not go to Alma. Tap Send notes to Alma to send them again.</p>}
        </div>
      </Reveal>
      <NoteDebug />
    </div>
  );
}

/** The markers as flags on the phone lane's ruler: a note waiting for Alma amber, one sent grey, a bookmark or the
 *  desktop's marker quiet; each fades in where it lands, and a tap goes there. `z`: px a frame. */
export function PhoneNoteFlags({ markers, fps, z, onGo }: { markers: TimelineMarker[]; fps: number; z: number; onGo: (f: number) => void }) {
  const places = flagPlaces({ markers, fps }, z);
  const seen = new Map<string, number>();
  return (
    <>
      {places.map((p) => {
        const m = markers[p.i];
        const kind = waitingNote(m) ? 'waiting' : sentNote(m) ? 'sent' : 'marker';
        // one key a marker for as long as it lives, so a note turned sent changes colour in place
        const k0 = `${m.at}|${m.text}`;
        const n = seen.get(k0) ?? 0;
        seen.set(k0, n + 1);
        return (
          <button key={`${k0}|${n}`} type="button" data-phone-flag={kind} data-at={smpte(m.at, fps)} onClick={() => onGo(Math.round(m.at * fps))}
            title={`${smpte(m.at, fps)} · ${m.text.trim() || 'Bookmark'}${kind === 'sent' ? ' · sent to Alma' : ''}`}
            className="absolute bottom-0 top-0 z-[2] flex -translate-x-[5px] cursor-pointer items-end pb-[2px] duration-300 animate-in fade-in-0 zoom-in-75 motion-reduce:animate-none"
            style={{ left: p.x }}>
            <span className={cn('h-2.5 w-2 flex-none transition-colors duration-300 [clip-path:polygon(0_0,100%_0,100%_60%,50%_100%,0_60%)]',
              kind === 'waiting' ? 'bg-warn' : kind === 'sent' ? 'bg-mute' : 'bg-sub')} />
            {p.label && kind !== 'marker' && (
              <span className={cn('ml-1 truncate rounded-[3px] bg-bg/90 px-1 text-[10px] leading-[12px] transition-colors duration-300', kind === 'waiting' ? 'text-warn' : 'text-mute')}
                style={{ maxWidth: Math.min(p.labelW, 110) }}>{p.label}</span>
            )}
          </button>
        );
      })}
    </>
  );
}

/** `?notedebug=1`: the events the phone gave, newest last, with the ms since the page opened, and a Copy button. */
function NoteDebug() {
  const [on, setOn] = useState(false);
  useEffect(() => {
    const yes = new URLSearchParams(window.location.search).get('notedebug') === '1';
    debugOn = yes;
    // eslint-disable-next-line react-hooks/set-state-in-effect -- read once from the address after mount
    setOn(yes);
    if (yes) noteEvent(`debug on · ${navigator.userAgent.replace(/^Mozilla\/5\.0 /, '').slice(0, 80)}`);
    return () => { debugOn = false; };
  }, []);
  const list = useSyncExternalStore(subscribe, () => evs, () => evs);
  if (!on) return null;
  const text = list.map((e) => `${(e.t / 1000).toFixed(2)} s  ${e.what}`).join('\n');
  return (
    <div data-note-debug className="mt-2 rounded-[8px] border border-edge bg-panel p-2">
      <div className="mb-1 flex items-center justify-between text-[11px] text-sub">
        <span>Note events (notedebug)</span>
        <span className="flex gap-3">
          <button type="button" className="cursor-pointer text-ink" onClick={() => void navigator.clipboard?.writeText(text).catch(() => undefined)}>Copy</button>
          <button type="button" className="cursor-pointer text-ink" onClick={() => { evs = []; for (const s of subs) s(); }}>Clear</button>
        </span>
      </div>
      <pre className="m-0 max-h-[180px] overflow-y-auto whitespace-pre-wrap break-words font-mono text-[10.5px] leading-[1.45] text-ink-3">{text || 'Nothing yet.'}</pre>
    </div>
  );
}
