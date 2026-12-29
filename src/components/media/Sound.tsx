'use client';
// Sound in the pages: one player for the whole app, so only one thing plays at a time. A row shows a round
// play button and, while it is the one playing, a thin line that fills and takes a click to seek. Nothing
// loads until the button is pressed (the media route streams with byte ranges).
import { useEffect, useSyncExternalStore } from 'react';
import { cn } from '@/lib/utils';
import { mediaUrl } from './Media';

interface Now { src: string; playing: boolean; t: number; d: number; failed?: boolean }
const IDLE: Now = { src: '', playing: false, t: 0, d: 0 };
let now: Now = IDLE;
let audio: HTMLAudioElement | undefined;
/** The one before it, when another version of a sound took over (switchSound): it may still be heard for a moment. */
let before: HTMLAudioElement | undefined;
/** Where the player goes on once it knows its file, and is not to say another place until it is there. */
let goesOnAt: number | undefined;
const subs = new Set<() => void>();
const set = (p: Partial<Now>) => { now = { ...now, ...p }; subs.forEach((f) => f()); };
const subscribe = (f: () => void) => { subs.add(f); return () => { subs.delete(f); }; };

/** A player. What it tells counts only while it is the one of the page. */
function makePlayer(): HTMLAudioElement {
  const a = new Audio();
  a.preload = 'none';
  const on = (type: string, f: () => void) => a.addEventListener(type, () => { if (a === audio) f(); });
  on('timeupdate', () => {
    if (goesOnAt !== undefined) return;
    const place = placeIn(now.src);
    if (place && a.currentTime >= place.to) { a.pause(); a.currentTime = place.from; }      // a browser keeps to the end only the first time
    set({ t: a.currentTime });
  });
  on('durationchange', () => set({ d: Number.isFinite(a.duration) ? a.duration : 0 }));
  on('play', () => set({ playing: true, failed: false }));
  // a file that comes to its end is paused, too
  on('pause', () => { if (!a.paused) return; set({ playing: false }); if (!a.ended) tell('paused'); });
  on('ended', () => { set({ playing: false, t: 0 }); tell('end'); });
  on('error', () => { before?.pause(); set({ playing: false, failed: true }); tell('broke'); });
  // at its place: only then it is heard, in the other's stead. A phone may forget a place given too early, so it is given twice
  const go = () => { if (goesOnAt !== undefined) a.currentTime = Math.min(before && !before.paused && !before.muted ? before.currentTime : goesOnAt, a.duration || goesOnAt); };
  on('loadedmetadata', go);
  on('canplay', () => { if (goesOnAt !== undefined && !a.seeking) go(); });
  on('seeked', () => arrive(a));
  return a;
}
const player = (): HTMLAudioElement => (audio ??= makePlayer());
function arrive(a: HTMLAudioElement): void {
  if (goesOnAt === undefined || a !== audio) return;
  goesOnAt = undefined;
  before?.pause();
  a.muted = false;
}

/** How a sound stopped: at its end · it broke off, or its file does not play · paused, by the page or from outside it (a call, the
 *  lock screen, headphones pulled out). */
export type Stopped = 'end' | 'broke' | 'paused';
const stops = new Set<(how: Stopped) => void>();
const tell = (how: Stopped) => stops.forEach((f) => f(how));
export function onSoundStop(f: (how: Stopped) => void): () => void { stops.add(f); return () => { stops.delete(f); }; }

// Other players of the page (a sound card's clip of the film): told to stop when a sound starts, so only one
// thing plays at a time; pauseSound stops the sound when one of them starts.
const others = new Set<() => void>();
export function onSoundStart(stop: () => void): () => void { others.add(stop); return () => { others.delete(stop); }; }
export function pauseSound(): void { before?.pause(); if (audio && !audio.paused) audio.pause(); }

/** Nothing plays any more, the page's other players included; `but`: the one that starts now. */
export function hush(but?: () => void): void { others.forEach((f) => { if (f !== but) f(); }); pauseSound(); }

/** Starts a file from its beginning, whatever the player had. `dead`: this file does not play; `refused`: the browser lets nothing
 *  play now, or it was paused before it began. */
export async function startSound(path: string): Promise<'plays' | 'dead' | 'refused'> {
  const [a, src] = [player(), srcOf(path)];
  before?.pause();
  goesOnAt = undefined;
  a.muted = false;
  a.src = src;
  set({ src, t: 0, d: 0, failed: false });
  try { await a.play(); return 'plays'; } catch (e) {
    if (now.src === src) set({ playing: false });
    return e instanceof DOMException && e.name === 'NotSupportedError' ? 'dead' : 'refused';
  }
}

/** The place a sound's address ends with, "#t=12.3,15.6" in seconds: only that is played. */
const placeIn = (src: string): { from: number; to: number } | undefined => { const m = /#t=([\d.]+),([\d.]+)$/.exec(src); return m ? { from: Number(m[1]), to: Number(m[2]) } : undefined; };

function toggle(src: string, at?: number) {
  const a = player();
  const place = placeIn(src);
  others.forEach((f) => f());
  if (now.src !== src) {
    before?.pause();
    goesOnAt = undefined;
    a.muted = false;
    a.src = src;
    set({ src, t: 0, d: 0, failed: false });
    if (at) { const go = () => { if (a.duration) a.currentTime = at * a.duration; }; a.addEventListener('loadedmetadata', go, { once: true }); }
    void a.play().catch(() => set({ playing: false }));
  } else if (at !== undefined && a.duration) { a.currentTime = at * a.duration; if (a.paused) void a.play().catch(() => set({ playing: false })); }
  else if (a.paused) {
    if (place && a.currentTime >= place.to - 0.05) a.currentTime = place.from;              // heard to its end: again
    void a.play().catch(() => set({ playing: false }));
  } else pauseSound();
}

/** Goes on with another version of the sound (cleaned, say) at the same place, playing or not; nothing while another one is the
 *  player's. The one that plays is heard until the other is at its place. Two plain <audio>, and no Web Audio: on an iPhone that is
 *  silent when the switch at its side is. Only from a press: a phone lets no other sound begin. For the same reason nothing goes on by
 *  itself after a switch while it is quiet (a scene between two lines): no tap has started the player that is next. */
export function switchSound(from: string, to: string): void {
  const src = srcOf(to);
  if (!audio || now.src !== srcOf(from) || now.src === src) return;
  const [was, next] = [audio, before ?? makePlayer()];
  const on = !was.paused;
  goesOnAt ??= was.ended ? 0 : was.currentTime;
  if (!goesOnAt && !on) goesOnAt = undefined;
  next.pause();
  [audio, before] = [next, was];
  next.src = src;
  next.muted = on && goesOnAt !== undefined;
  set({ src, playing: on, t: now.t, failed: false });
  if (!on) { tell('paused'); return; }
  // a switch right after this one takes the player's file away, which is no failure of the new one
  void next.play().catch(() => { if (audio === next && next.paused) { was.pause(); set({ playing: false }); } });
  setTimeout(() => { if (now.src === src) arrive(next); }, 2000);                                    // one that never says it is there is heard all the same
}

/** A sound's address: a file of the film repo's through the media route, or an address of the app's own (a library model's
 *  voice, /api/workshop/…) or of this page's (a recording not sent up yet, blob:…) as it is. */
const srcOf = (path: string): string => (/^(?:\/api\/|blob:)/.test(path) ? path : mediaUrl(path));

/** Plays this file (from `at`, a fraction of it, when given), or pauses it when it plays and no place is given. */
export const playSound = (path: string, at?: number): void => toggle(srcOf(path), at);

// The play buttons drawn now, per file. When the last button of the file that plays goes (the page was left, the
// card was folded away), the sound stops: it played on with no control anywhere on screen to stop it.
const drawn = new Map<string, number>();
function useDrawn(src: string): void {
  useEffect(() => {
    drawn.set(src, (drawn.get(src) ?? 0) + 1);
    return () => {
      const n = (drawn.get(src) ?? 1) - 1;
      if (n > 0) { drawn.set(src, n); return; }
      drawn.delete(src);
      // a moment later, so a button drawn again at once (a list re-sorting) keeps it playing
      setTimeout(() => { if (!drawn.has(src) && now.src === src) pauseSound(); }, 100);
    };
  }, [src]);
}

/** One more control of this file, for as long as it is given: it plays on when its own button goes or gets another file. */
export const useSoundHeld = (path: string | undefined): void => useDrawn(path === undefined ? '' : srcOf(path));

/** Gives back the memory of a recording of this page's (blob:), which cannot be played after it; not while the player has it. */
export function freeSound(url: string): void {
  // a moment later: whoever is about to play it has the file's new address by then
  setTimeout(() => {
    if (now.src !== url) { URL.revokeObjectURL(url); return; }
    const undo = subscribe(() => { if (now.src !== url) { undo(); URL.revokeObjectURL(url); } });
  }, 1000);
}

/** This file's player state, or the idle one while something else (or nothing) plays. */
export function useSound(src: string): Now {
  return useSyncExternalStore(subscribe, () => (now.src === src ? now : IDLE), () => IDLE);
}

/** Whether this very file is playing. */
export const usePlaying = (path: string): boolean => useSound(srcOf(path)).playing;

const clock = (s: number) => `${Math.floor(s / 60)}:${String(Math.floor(s % 60)).padStart(2, '0')}`;

/** The round play button for one sound file; `path` is relative to the film repo (as for Media). */
export function PlayButton({ path, label, disabled, className }: { path: string; label: string; disabled?: boolean; className?: string }) {
  const src = srcOf(path);
  const s = useSound(src);
  useDrawn(src);
  return (
    <button type="button" disabled={disabled} onClick={(e) => { e.stopPropagation(); toggle(src); }} aria-label={`${s.playing ? 'Pause' : 'Play'} ${label}`} aria-pressed={s.playing}
      className={cn('flex size-8 flex-none cursor-pointer items-center justify-center rounded-full border bg-transparent p-0 text-ink hover:bg-raised', s.src ? 'border-ink' : 'border-edge-strong', className)}>
      {s.playing
        ? <svg width="10" height="10" viewBox="0 0 10 10" fill="currentColor" aria-hidden="true"><rect x="1.5" y="1" width="2.5" height="8" rx="0.5" /><rect x="6" y="1" width="2.5" height="8" rx="0.5" /></svg>
        : <svg width="10" height="10" viewBox="0 0 10 10" fill="currentColor" aria-hidden="true" className="ml-px"><path d="M2 1l7 4-7 4z" /></svg>}
    </button>
  );
}

/** Listen, as a word: a tall button with the sound's length, for a finger. */
export function ListenButton({ path, seconds, label, disabled, className }: { path: string; seconds: number; label: string; disabled?: boolean; className?: string }) {
  const src = srcOf(path);
  const s = useSound(src);
  const heard = Math.max(0, s.t - (placeIn(src)?.from ?? 0));
  useDrawn(src);
  return (
    <button type="button" disabled={disabled} onClick={() => toggle(src)} aria-label={`${s.playing ? 'Pause' : 'Listen to'} ${label}`}
      className={cn('inline-flex min-h-11 cursor-pointer items-center gap-2 rounded-full border border-edge-strong bg-transparent px-3 text-[15px] font-medium text-ink disabled:cursor-not-allowed disabled:opacity-50', className)}>
      <svg width="11" height="11" viewBox="0 0 10 10" fill="currentColor" aria-hidden="true">{s.playing ? <><rect x="1.5" y="1" width="2.5" height="8" rx="0.5" /><rect x="6" y="1" width="2.5" height="8" rx="0.5" /></> : <path d="M2 1l7 4-7 4z" />}</svg>
      {s.failed ? 'It did not play' : s.playing ? 'Pause' : 'Listen'}
      <span className="font-mono text-[13px] tabular-nums text-sub">{clock(s.src && (s.playing || heard > 0) ? heard : seconds)}</span>
    </button>
  );
}

/** The line that fills while this file plays, with the time; nothing while it does not. Click to seek. */
/** `idle`: while another file (or none) plays, a quiet line in its place, with the file's length when known (as drawn). */
export function PlayLine({ path, className, idle, seconds }: { path: string; className?: string; idle?: boolean; seconds?: number }) {
  const s = useSound(srcOf(path));
  if (!s.src) return !idle ? null : (
    <span className={cn('flex items-center gap-2', className)} aria-hidden="true">
      <span className="h-0.5 min-w-0 flex-1 rounded-full bg-edge-strong" />
      {seconds !== undefined && <span className="flex-none font-mono text-[10.5px] tabular-nums text-sub">{clock(seconds)}</span>}
    </span>
  );
  if (s.failed) return <span role="alert" className={cn('text-[11.5px] text-bad', className)}>This file did not play</span>;
  const frac = s.d ? Math.min(1, s.t / s.d) : 0;
  return (
    <span className={cn('flex items-center gap-2', className)}>
      <span role="slider" tabIndex={0} aria-label="Position" aria-valuemin={0} aria-valuemax={Math.round(s.d)} aria-valuenow={Math.round(s.t)}
        onClick={(e) => { const r = e.currentTarget.getBoundingClientRect(); if (audio && s.d) audio.currentTime = ((e.clientX - r.left) / r.width) * s.d; }}
        onKeyDown={(e) => { if (!audio) return; if (e.key === 'ArrowRight') audio.currentTime = Math.min(s.d, audio.currentTime + 5); if (e.key === 'ArrowLeft') audio.currentTime = Math.max(0, audio.currentTime - 5); }}
        className="relative block h-3 min-w-0 flex-1 cursor-pointer">
        <span className="absolute inset-x-0 top-[5px] h-0.5 rounded-full bg-edge-strong" />
        <span className="absolute left-0 top-[5px] h-0.5 rounded-full bg-ink" style={{ width: `${frac * 100}%` }} />
      </span>
      <span className="flex-none font-mono text-[10.5px] tabular-nums text-sub">{clock(s.t)}{s.d ? ` / ${clock(s.d)}` : ''}</span>
    </span>
  );
}
