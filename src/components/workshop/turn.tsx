'use client';
// The turntables of a model's versions, turned as one: every version shows the same side at the same moment, so two can
// be told apart at a glance. Drag any of them, or the dial, to turn them all by hand; Turn them plays them all, round
// and round. A turntable is one turn (six seconds, front first), silent. One that does not load keeps its still.
import { useCallback, useEffect, useRef, useState } from 'react';
import { useReleasingRef } from '@/components/media/Media';
import { Btn } from '@/components/shell/atoms';
import { IconPlay, IconStop } from '@/components/shell/icons';
import { cn } from '@/lib/utils';

const SIDES = ['front', 'three-quarter', 'side', 'back, angled', 'back', 'back, angled', 'other side', 'three-quarter'];
/** The side shown at a part of the turn (0 to 1), in words. */
export const sideAt = (at: number): string => SIDES[Math.round((((at % 1) + 1) % 1) * 8) % 8];

export function useTurn() {
  const clips = useRef(new Map<number, HTMLVideoElement>());
  const [playing, setPlaying] = useState(false);
  const [at, setAt] = useState(0);
  const register = useCallback((v: number, el: HTMLVideoElement | null) => { if (el) clips.current.set(v, el); else clips.current.delete(v); }, []);
  const ready = () => [...clips.current.values()].filter((el) => !el.error && el.duration > 0);
  /** Every version to the same part of the turn. */
  const to = useCallback((part: number) => {
    const p = ((part % 1) + 1) % 1;
    setAt(p);
    for (const el of clips.current.values()) {
      el.pause();
      // the last frame is the one before the first: never the very end, which some browsers draw as nothing
      if (el.duration > 0) el.currentTime = Math.min(p * el.duration, el.duration - 0.01);
    }
  }, []);
  const stop = () => { for (const el of clips.current.values()) el.pause(); setPlaying(false); };
  const start = () => {
    const list = ready();
    if (!list.length) return;
    for (const el of list) { el.currentTime = Math.min(at * el.duration, el.duration - 0.01); void el.play().catch(() => undefined); }
    setPlaying(true);
  };
  useEffect(() => {
    if (!playing) return;
    const t = setInterval(() => {
      const list = ready();
      const lead = list.find((el) => !el.paused);
      if (!lead) return;
      const part = lead.currentTime / lead.duration;
      setAt(part);
      for (const el of list) {
        const off = Math.abs(el.currentTime / el.duration - part);
        // the ends of the turn are the same place
        if (el !== lead && Math.min(off, 1 - off) > 0.03) el.currentTime = part * el.duration;
      }
    }, 120);
    return () => clearInterval(t);
  }, [playing]);
  return { at, playing, register, start, stop, turn: (part: number) => { setPlaying(false); to(part); } };
}
export type Turn = ReturnType<typeof useTurn>;

export function Turntable({ v, src, poster, label, t }: { v: number; src: string; poster?: string; label: string; t: Turn }) {
  const own = useRef<HTMLVideoElement | null>(null);
  const release = useReleasingRef(own);
  const { register, at } = t;
  const [failed, setFailed] = useState(false);
  useEffect(() => { register(v, own.current); return () => register(v, null); }, [v, register]);
  const from = useRef<{ x: number; at: number; w: number } | undefined>(undefined);
  return (
    <div className="relative overflow-hidden rounded-lg border border-line bg-tile">
      <video ref={release} src={src} poster={poster} muted loop playsInline preload="auto" aria-label={label} data-turntable={v}
        onError={() => setFailed(true)} onLoadedMetadata={(e) => { if (at) e.currentTarget.currentTime = at * e.currentTarget.duration; }}
        onPointerDown={(e) => { if (failed) return; e.currentTarget.setPointerCapture(e.pointerId); from.current = { x: e.clientX, at, w: e.currentTarget.clientWidth || 1 }; }}
        onPointerMove={(e) => { const f = from.current; if (f && Math.abs(e.clientX - f.x) > 2) t.turn(f.at + (e.clientX - f.x) / f.w); }}
        onPointerUp={() => { from.current = undefined; }} onPointerCancel={() => { from.current = undefined; }}
        className={cn('block aspect-square w-full touch-pan-y select-none object-contain', !failed && 'cursor-ew-resize')} />
      {failed && <span className="absolute inset-x-2 bottom-2 rounded-md bg-black/70 px-2 py-1 text-center text-[11.5px] text-ink-3">This turntable could not be played; this is its front.</span>}
    </div>
  );
}

/** The dial over the versions: turn them all, or play. */
export function TurnBar({ t, many }: { t: Turn; many: boolean }) {
  return (
    <div data-turn-bar="" className="sticky top-14 z-10 -my-2 flex items-center gap-3 bg-bg/90 py-2 backdrop-blur max-[760px]:top-0">
      {t.playing ? <Btn onClick={t.stop} className="w-[104px] justify-center"><IconStop size={11} />Stop</Btn>
        : <Btn onClick={t.start} className="w-[104px] justify-center"><IconPlay size={11} />{many ? 'Turn them' : 'Turn it'}</Btn>}
      <input type="range" min={0} max={359} step={1} value={Math.round(t.at * 360) % 360} onChange={(e) => t.turn(Number(e.target.value) / 360)}
        aria-label={many ? 'Turn every version together' : 'Turn it'} aria-valuetext={sideAt(t.at)} className="h-8 min-w-0 max-w-[320px] flex-1 cursor-pointer accent-ink" />
      <span className="w-[88px] flex-none text-[12.5px] text-sub">{sideAt(t.at)}</span>
      {many && <span className="min-w-0 truncate text-[12.5px] text-mute max-[1100px]:hidden">Drag any of them: they turn together.</span>}
    </div>
  );
}
