'use client';
// The turntables of a model's versions, turned as one: every version shows the same side at the same moment, so two can
// be told apart at a glance. Drag any of them, or the dial, to turn them all by hand; Turn them plays them all, round
// and round. A turntable is one turn (six seconds, front first), silent. One that does not load keeps its still.
// Where the turn is lives outside React (makeTurn): it moves many times a second, and only the dial draws it.
import { useEffect, useRef, useState, useSyncExternalStore } from 'react';
import { useReleasingRef } from '@/components/media/Media';
import { Btn } from '@/components/shell/atoms';
import { IconPlay, IconStop } from '@/components/shell/icons';
import { cn } from '@/lib/utils';

const SIDES = ['front', 'three-quarter', 'side', 'back, angled', 'back', 'back, angled', 'other side', 'three-quarter'];
/** The side shown at a part of the turn (0 to 1), in words. */
export const sideAt = (at: number): string => SIDES[Math.round((((at % 1) + 1) % 1) * 8) % 8];
/** A clip to a part of the turn; never its very end, which some browsers draw as nothing. */
const seek = (el: HTMLVideoElement, part: number): void => { if (el.duration > 0) el.currentTime = Math.min(part * el.duration, el.duration - 0.01); };

export function makeTurn() {
  const clips = new Set<HTMLVideoElement>();
  const heard = new Set<() => void>();
  let now = { at: 0, playing: false };
  let timer: ReturnType<typeof setInterval> | undefined;
  const say = (next: Partial<typeof now>) => { now = { ...now, ...next }; for (const l of heard) l(); };
  const play = (el: HTMLVideoElement) => { seek(el, now.at); void el.play().catch(() => undefined); };
  const tick = () => {
    const list = [...clips].filter((el) => !el.error && el.duration > 0);
    const lead = list.find((el) => !el.paused);
    if (!lead) return;
    const part = lead.currentTime / lead.duration;
    say({ at: part });
    for (const el of list) {
      const off = Math.abs(el.currentTime / el.duration - part);
      // the ends of the turn are the same place
      if (el !== lead && Math.min(off, 1 - off) > 0.03) seek(el, part);
    }
  };
  const still = () => { clearInterval(timer); for (const el of clips) el.pause(); };
  return {
    get: () => now,
    subscribe: (l: () => void) => { heard.add(l); return () => { heard.delete(l); }; },
    /** A turntable on the page: it takes the side the others show, and turns when they do, a late one too. */
    join: (el: HTMLVideoElement) => {
      const enter = () => { if (now.playing) play(el); else seek(el, now.at); };
      clips.add(el);
      el.addEventListener('loadedmetadata', enter);
      if (el.readyState >= 1) enter();
      return () => { clips.delete(el); el.removeEventListener('loadedmetadata', enter); };
    },
    start: () => { clearInterval(timer); say({ playing: true }); for (const el of clips) play(el); timer = setInterval(tick, 120); },
    stop: () => { still(); say({ playing: false }); },
    /** By hand: every version to the same part of the turn. */
    turn: (part: number) => { still(); const at = ((part % 1) + 1) % 1; for (const el of clips) seek(el, at); say({ at, playing: false }); },
  };
}
export type Turn = ReturnType<typeof makeTurn>;

export function useTurn(): Turn {
  const [t] = useState(makeTurn);
  useEffect(() => t.stop, [t]);
  return t;
}
const useNow = (t: Turn) => useSyncExternalStore(t.subscribe, t.get, t.get);

/** Somebody turned it, or lets it turn. */
export const isTurned = (t: Pick<Turn, 'get'>): boolean => { const { at, playing } = t.get(); return playing || at > 0; };

/** Whether a turntable's video is to be loaded: once it was on the screen, or any of them was turned, for good. A page of many versions loads
 *  no more than what is looked at: some 2 MB each. */
function useWanted(box: React.RefObject<HTMLElement | null>, t: Turn): boolean {
  const [wanted, setWanted] = useState(false);
  useEffect(() => {
    if (wanted || !box.current) return;
    const want = () => setWanted(true);
    const io = new IntersectionObserver((es) => { if (es.some((e) => e.isIntersecting)) want(); });
    io.observe(box.current);
    // it also says that it stands still at the front, as when a page is left: nobody turned anything then
    const off = t.subscribe(() => { if (isTurned(t)) want(); });
    return () => { io.disconnect(); off(); };
  }, [wanted, box, t]);
  return wanted;
}

/** `closer`: the upper half, twice as large, to judge the head and the face. */
export function Turntable({ src, poster, label, t, closer, className }: { src: string; poster?: string; label: string; t: Turn; closer?: boolean; className?: string }) {
  const own = useRef<HTMLVideoElement | null>(null);
  const release = useReleasingRef(own);
  const box = useRef<HTMLDivElement>(null);
  const wanted = useWanted(box, t);
  const [failed, setFailed] = useState(false);
  useEffect(() => (own.current ? t.join(own.current) : undefined), [t]);
  const from = useRef<{ x: number; at: number; w: number } | undefined>(undefined);
  return (
    <div ref={box} className={cn('relative aspect-square overflow-hidden rounded-lg border border-line bg-tile', className)}>
      <video ref={release} src={src} poster={poster} muted loop playsInline preload={wanted ? 'auto' : 'metadata'} aria-label={label} data-turntable=""
        onError={() => setFailed(true)}
        onPointerDown={(e) => { if (failed) return; e.currentTarget.setPointerCapture(e.pointerId); from.current = { x: e.clientX, at: t.get().at, w: e.currentTarget.clientWidth || 1 }; }}
        onPointerMove={(e) => { const f = from.current; if (f && Math.abs(e.clientX - f.x) > 2) t.turn(f.at + (e.clientX - f.x) / f.w); }}
        onPointerUp={() => { from.current = undefined; }} onPointerCancel={() => { from.current = undefined; }}
        className={cn('block size-full origin-top touch-pan-y select-none object-contain transition-transform duration-300 ease-out motion-reduce:transition-none', closer && 'scale-[2]', !failed && 'cursor-ew-resize')} />
      {failed && <span className="absolute inset-x-2 bottom-2 rounded-md bg-black/70 px-2 py-1 text-center text-[11.5px] text-ink-3">This turntable could not be played; this is its front.</span>}
    </div>
  );
}

/** The dial: turn them all, or play. */
export function TurnBar({ t, many, children }: { t: Turn; many: boolean; children?: React.ReactNode }) {
  const { at, playing } = useNow(t);
  return (
    <div data-turn-bar="" className="flex min-w-0 items-center gap-3 max-[760px]:gap-2">
      <Btn onClick={playing ? t.stop : t.start} className="w-[104px] flex-none justify-center">{playing ? <><IconStop size={11} />Stop</> : <><IconPlay size={11} />{many ? 'Turn them' : 'Turn it'}</>}</Btn>
      <input type="range" min={0} max={359} step={1} value={Math.round(at * 360) % 360} onChange={(e) => t.turn(Number(e.target.value) / 360)}
        aria-label={many ? 'Turn every version together' : 'Turn it'} aria-valuetext={sideAt(at)} className="h-8 min-w-0 max-w-[320px] flex-1 cursor-pointer accent-ink" />
      <span className="w-[82px] flex-none text-[12.5px] text-sub max-[760px]:hidden">{sideAt(at)}</span>
      {children}
    </div>
  );
}
