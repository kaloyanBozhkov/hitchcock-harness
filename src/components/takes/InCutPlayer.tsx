'use client';
// The new take played in the cut, with what comes before and after it, until the user stops it. The Edit page's own player (edit/Viewer.tsx: two
// <video> elements, the next stretch loaded ahead, the live mix of the sound tracks, the clock that waits for both) plays
// the cut as "Use in the film" would leave it (incut.ts inCutPlan), from the shot before the take, on through the take
// and the film after it, until the user stops it or the film ends. Nothing is written: the cut is a copy in memory.
// Under the picture, one thin bar: the shot before · the new take (marked) · the film after; a tap on the bar plays from
// there, "From the take" from the take's first frame. Full screen is the Edit page's (edit/phoneFull.ts): the picture's
// own box, so the same player plays on; its controls fade while it plays, and leaving gives the focus back to the button.
// At the end the last frame stays on screen. A take with no place in the cut plays alone, with one line saying why.
import { forwardRef, useCallback, useEffect, useImperativeHandle, useMemo, useRef, useState } from 'react';
import type { Timeline } from '@/server/types';
import { Viewer } from '@/components/edit/Viewer';
import { PlannedView } from '@/components/edit/PlannedView';
import { usePhoneFull } from '@/components/edit/phoneFull';
import { IconPlay } from '@/components/shell/icons';
import { cn } from '@/lib/utils';
import { barScale, fOf, partAt, xOf, type InCutPlan, type Part } from './incut';

export interface PlayHandle { toggle: () => void; stop: () => void; full: () => void }

const clock = (s: number) => `${Math.floor(s / 60)}:${(s % 60).toFixed(1).padStart(4, '0')}`;
const PART_WORDS: Record<Part, string> = { before: 'The shot before', take: 'The new take', between: 'The film between', after: 'The film after' };

export const InCutPlayer = forwardRef<PlayHandle, {
  /** How the take plays in the cut; with `alone` instead, the take by itself (no place in the cut). */
  plan?: InCutPlan;
  alone?: Timeline;
  /** The film's frame as CSS aspect-ratio ("16 / 9"); `tall`: a 9:16 film; `phone`: the smaller height. */
  ratio: string; tall?: boolean; phone?: boolean;
  /** Told when playing stops after it played (pause, the end, another take): the take was looked at. */
  onPlayed?: () => void;
  /** The phone: the cut's one 480p file, played in place of the clips (relative to the film repo); and, while
   *  there is none, what stands in the play button's place ("Render it in 480p"): the cut is never played live there. */
  file?: string; playCtl?: React.ReactNode;
  /** The line under a take that plays alone, when it is not the usual one. */
  aloneWhy?: string;
}>(function InCutPlayer({ plan, alone, ratio, tall, phone, onPlayed, file, playCtl, aloneWhy }, ref) {
  const tl = plan?.tl ?? alone!;
  const fps = tl.fps;
  const start = plan?.start ?? 0;
  const end = plan?.end ?? Math.max(1, Math.round(((alone?.tracks[0]?.clips[0]?.out ?? 0.1)) * fps));
  const [frame, setFrame] = useState(start);
  const [rw, rh] = ratio.split('/').map((x) => Number(x.trim()));
  const r0 = rw > 0 && rh > 0 ? rw / rh : 9 / 16;
  const [rate, setRate] = useState(0);
  const playedRef = useRef(false);
  const resume = useRef<number | undefined>(undefined);
  const scale = useMemo(() => (plan ? barScale(plan) : { stops: [{ f: 0, x: 0 }, { f: end, x: 1 }] }), [plan, end]);

  // looked at: said once playing stops (never while it plays: nothing is sent while the cut plays)
  const cbPlayed = useRef(onPlayed);
  useEffect(() => { cbPlayed.current = onPlayed; });
  const told = useCallback(() => { if (playedRef.current) { playedRef.current = false; cbPlayed.current?.(); } }, []);
  useEffect(() => () => { if (resume.current) cancelAnimationFrame(resume.current); told(); }, [told]);

  const play = useCallback((from?: number) => {
    const f = from ?? (frame >= end - 1 ? start : frame);
    playedRef.current = true;
    if (from !== undefined || f !== frame) {
      // the player's clock starts from the frame it has when play begins: moved first, then played on the next frame
      setRate(0); setFrame(f);
      if (resume.current) cancelAnimationFrame(resume.current);
      resume.current = requestAnimationFrame(() => { resume.current = undefined; setRate(1); });
    } else setRate(1);
  }, [frame, end, start]);
  const stop = useCallback(() => {
    if (resume.current) { cancelAnimationFrame(resume.current); resume.current = undefined; }
    setRate(0);
    told();
  }, [told]);
  const playing = rate !== 0;
  // no live play of the cut where the play button is replaced (the phone with no 480p file yet)
  const blocked = !!playCtl;
  const toggle = useCallback(() => { if (rate !== 0) stop(); else if (!blocked) play(); }, [rate, stop, play, blocked]);

  // full screen (the Edit page's phone full screen, edit/phoneFull.ts, on the desktop too): the box itself, so the same
  // player plays on; the controls show while paused and for a moment after a move or a tap while it plays
  const box = useRef<HTMLDivElement>(null);
  const fsBtn = useRef<HTMLButtonElement>(null);
  const fs = usePhoneFull(box, r0 > 1);
  const [awake, setAwake] = useState(true);
  const awakeT = useRef<ReturnType<typeof setTimeout> | undefined>(undefined);
  const wake = useCallback(() => { setAwake(true); if (awakeT.current) clearTimeout(awakeT.current); awakeT.current = setTimeout(() => setAwake(false), 2400); }, []);
  useEffect(() => () => { if (awakeT.current) clearTimeout(awakeT.current); }, []);
  const ctl = !playing || awake;
  // the box comes back from full screen with a short fade, as it went, and the focus goes back to its button
  const [back, setBack] = useState(false);
  const wasFull = useRef(false);
  useEffect(() => {
    if (wasFull.current && !fs.full) { setBack(true); fsBtn.current?.focus({ preventScroll: true }); }
    wasFull.current = fs.full;
  }, [fs.full]);
  const fullToggle = useCallback(() => { if (fs.full) fs.leave(); else { wake(); setBack(false); void fs.enter(); } }, [fs, wake]);
  useImperativeHandle(ref, () => ({ toggle, stop, full: fullToggle }), [toggle, stop, fullToggle]);

  const seek = (f: number) => { if (rate !== 0 && !blocked) play(f); else setFrame(f); };
  const barRef = useRef<HTMLDivElement>(null);
  const fromBar = (clientX: number) => {
    const r = barRef.current?.getBoundingClientRect();
    if (!r || r.width <= 0) return;
    seek(Math.max(start, Math.min(end - 1, fOf(scale, (clientX - r.left) / r.width))));
  };

  const part: Part | undefined = plan ? partAt(plan, frame) : undefined;
  const high = phone ? 'min(40vh, 400px)' : 'min(56vh, 560px)';
  const boxStyle: React.CSSProperties = tall ? { aspectRatio: ratio, width: `min(100%, calc(${high} * ${r0.toFixed(4)}))` } : { aspectRatio: ratio, width: '100%', maxWidth: `calc(${high} * ${r0.toFixed(4)})` };
  const pct = (f: number) => `${(xOf(scale, f) * 100).toFixed(3)}%`;

  return (
    <div data-incut={plan ? 'cut' : 'alone'} data-part={part} className="flex flex-col gap-2.5">
      <div ref={box} data-incut-picture data-full={fs.full ? (fs.real ? 'screen' : 'page') : undefined} onPointerMove={fs.full ? wake : undefined}
        className={cn('group/pic overflow-hidden bg-black [&:fullscreen]:rounded-none [&:fullscreen]:border-0',
          fs.full ? 'fixed inset-0 z-[100] rounded-none border-0 duration-200 animate-in fade-in-0' : 'relative mx-auto max-w-full rounded-[10px] border border-edge',
          !fs.full && back && 'duration-200 animate-in fade-in-0', fs.full && !ctl && 'cursor-none')}
        style={fs.full ? undefined : boxStyle}>
        {/* the picture and what is drawn over it; turned a quarter for a wide film while the phone stands upright */}
        <div data-incut-stage onClick={fs.full ? () => { wake(); toggle(); } : undefined} className="absolute inset-0"
          style={fs.sideways ? { inset: 'auto', left: '50%', top: '50%', width: '100dvh', height: '100dvw', transform: 'translate(-50%, -50%) rotate(90deg)' } : undefined}>
          <Viewer key={file ?? 'clips'} tl={tl} frame={frame} rate={rate} total={end} file={file} onFrame={setFrame} onEnd={() => { setRate(0); setFrame(Math.max(start, end - 1)); told(); }} className={cn('absolute inset-0 size-full', file && 'duration-200 animate-in fade-in-0')} />
          {plan && !file && <PlannedView tl={tl} frame={frame} playing={rate !== 0} />}
          {part && (
            <span key={part} data-part-chip className={cn('pointer-events-none absolute left-2 top-2 rounded-[5px] bg-[rgba(9,9,11,0.78)] px-1.5 py-0.5 text-[11px] font-medium text-ink duration-200 animate-in fade-in-0', fs.full && 'left-[max(12px,env(safe-area-inset-left))] top-[max(12px,env(safe-area-inset-top))] transition-opacity', fs.full && !ctl && 'opacity-0')}>{PART_WORDS[part]}</span>
          )}
          {fs.full && (
            // full screen: play, where it is, the way back to the take; they fade while it plays
            <div onClick={(e) => e.stopPropagation()} data-incut-full-bar
              className={cn('absolute inset-x-0 bottom-0 z-[7] flex items-center gap-3 bg-gradient-to-t from-black/85 to-transparent px-4 pb-[max(16px,env(safe-area-inset-bottom))] pt-12 transition-opacity duration-300', ctl ? 'opacity-100' : 'pointer-events-none opacity-0')}>
              {playCtl ?? <button key="play" type="button" aria-label={playing ? 'Pause' : 'Play'} onClick={() => { toggle(); wake(); }} className="flex size-11 flex-none cursor-pointer items-center justify-center rounded-full bg-ink text-bg duration-200 animate-in fade-in-0">
                {playing ? <span className="flex gap-[3px]"><span className="h-3 w-[3px] bg-bg" /><span className="h-3 w-[3px] bg-bg" /></span> : <IconPlay size={13} />}
              </button>}
              {plan?.before && !blocked && <button type="button" onClick={() => { play(plan.take.from); wake(); }} className="inline-flex h-9 flex-none cursor-pointer items-center rounded-lg border border-white/20 bg-black/40 px-3 text-[12.5px] text-ink">From the take</button>}
              <span className="ml-auto flex-none font-mono text-[12px] tabular-nums text-ink">{clock(Math.max(0, frame - start) / fps)} / {clock((end - start) / fps)}</span>
            </div>
          )}
          <button ref={fsBtn} type="button" data-incut-full onClick={(e) => { e.stopPropagation(); fullToggle(); }}
            aria-label={fs.full ? 'Leave full screen' : 'Full screen'} title={fs.full ? 'Leave full screen (F or Esc)' : 'Full screen (F)'}
            className={cn('absolute z-[8] flex cursor-pointer items-center justify-center rounded-[8px] border border-white/15 bg-black/65 text-ink transition-opacity duration-300 hover:bg-black/85 focus-visible:opacity-100',
              phone ? 'size-10' : 'size-8',
              fs.full ? cn('right-[max(12px,env(safe-area-inset-right))] top-[max(12px,env(safe-area-inset-top))]', ctl ? 'opacity-100' : 'pointer-events-none opacity-0')
                : cn('bottom-2 right-2', phone ? 'opacity-100' : 'opacity-0 group-hover/pic:opacity-100'))}>
            <svg width="15" height="15" viewBox="0 0 16 16" fill="none" stroke="currentColor" strokeWidth="1.7" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true">
              {fs.full ? <path d="M6 3v3H3M13 6h-3V3M10 13v-3h3M3 10h3v3" /> : <path d="M3 6V3h3M10 3h3v3M13 10v3h-3M6 13H3v-3" />}
            </svg>
          </button>
        </div>
      </div>

      {/* the bar: where it is, the take's stretch marked; a tap plays (or, paused, stands) there */}
      <div ref={barRef} data-incut-bar role="slider" aria-label="Where it plays from" aria-valuemin={0} aria-valuemax={Math.round((end - start) / fps * 10) / 10} aria-valuenow={Math.round((frame - start) / fps * 10) / 10} tabIndex={-1}
        onPointerDown={(e) => { e.currentTarget.setPointerCapture(e.pointerId); fromBar(e.clientX); }}
        onPointerMove={(e) => { if (e.buttons && rate === 0) fromBar(e.clientX); }}
        className="group relative h-5 w-full cursor-pointer touch-none select-none max-[760px]:h-7">
        <div className="absolute inset-x-0 top-1/2 h-[3px] -translate-y-1/2 rounded-full bg-edge" />
        {plan?.pieces.map((s, i) => (
          <div key={i} data-take-span className="absolute top-1/2 h-[7px] -translate-y-1/2 rounded-[2px] bg-ink-3 transition-colors duration-200 group-hover:bg-ink" style={{ left: pct(s.from), width: `calc(${pct(s.to)} - ${pct(s.from)})`, minWidth: 3 }} />
        ))}
        {plan?.before && <div aria-hidden="true" className="absolute top-1/2 h-[9px] w-px -translate-y-1/2 bg-mute" style={{ left: pct(plan.before.to) }} />}
        <div data-playhead className="absolute top-1/2 h-3.5 w-[2px] -translate-x-1/2 -translate-y-1/2 rounded-full bg-ink shadow-[0_0_0_2px_rgba(0,0,0,0.6)]" style={{ left: pct(frame) }} />
      </div>
      {plan && (
        <div data-parts className="-mt-1.5 flex items-center gap-1.5 text-[11px] text-mute">
          {plan.before && <><span className={cn('transition-colors duration-200', part === 'before' && 'text-ink')}>the shot before</span><span aria-hidden="true">·</span></>}
          <span className={cn('transition-colors duration-200', part === 'take' && 'text-ink')}>the new take</span>
          {plan.after && <><span aria-hidden="true">·</span><span className={cn('transition-colors duration-200', (part === 'after' || part === 'between') && 'text-ink')}>the film after</span></>}
        </div>
      )}

      <div className="flex flex-wrap items-center gap-x-3 gap-y-2">
        {playCtl ?? <button key="play" type="button" onClick={toggle} data-play aria-pressed={playing}
          className={cn('inline-flex h-9 cursor-pointer items-center gap-2 rounded-lg bg-ink px-3.5 text-[13px] font-medium text-bg transition-opacity duration-200 hover:opacity-90 max-[760px]:h-11', phone && 'duration-200 animate-in fade-in-0')}>
          {playing ? <span aria-hidden="true" className="flex gap-[3px]"><span className="h-3 w-[3px] rounded-sm bg-bg" /><span className="h-3 w-[3px] rounded-sm bg-bg" /></span> : <IconPlay size={11} />}
          {playing ? 'Pause' : plan ? 'Play in the cut' : 'Play'}<kbd className="ml-0.5 font-sans text-[11px] font-normal opacity-60 max-[760px]:hidden">Enter</kbd>
        </button>}
        {plan?.before && !blocked && (
          <button type="button" onClick={() => play(plan.take.from)} data-from-take
            className="inline-flex h-9 cursor-pointer items-center rounded-lg border border-edge px-3 text-[12.5px] text-ink-3 transition-colors duration-200 hover:bg-raised hover:text-ink max-[760px]:h-11">From the take</button>
        )}
        <span data-clock className="ml-auto flex-none whitespace-nowrap font-mono text-[11.5px] tabular-nums text-sub">{clock(Math.max(0, frame - start) / fps)} / {clock((end - start) / fps)}</span>
      </div>
      {!plan && <p data-alone-why className="m-0 text-[12px] text-mute duration-200 animate-in fade-in-0">{aloneWhy ?? 'Not in the film yet: nothing before or after to play.'}</p>}
    </div>
  );
});
