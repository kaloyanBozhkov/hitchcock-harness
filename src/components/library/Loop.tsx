'use client';
// A moment's clip, small: it goes round without a sound, on the shelf (Moments.tsx) and beside the shots of a way to tell something (Beats.tsx).
import { useEffect, useRef, useState } from 'react';
import type { Beat, Moment } from '@/server/library/moments';
import { mediaUrl } from '@/components/media/Media';
import { cn } from '@/lib/utils';

type Clip = NonNullable<Moment['clip']>;
/** The clip, and its still at a second: with the file's own time, so that a new one is not the old one from the browser's memory. */
export const clipUrl = (c: Clip, w?: number, t = 1): string => `${mediaUrl(c.path, w ? { w, t } : {})}&v=${c.v}`;

/** The second at which a beat's still is taken: when a moment comes several times in a way to tell something, each time further on in its clip. */
export function secondOf(beats: readonly Beat[], i: number, clip: Clip): number | undefined {
  if (!clip.seconds) return undefined;
  const same = beats.flatMap((b, k) => (b.moment === beats[i].moment ? [k] : []));
  return Math.round(((same.indexOf(i) + 0.5) / same.length) * clip.seconds * 100) / 100;
}

/** It loads and plays only while it is in view and may (`plays`). `onRefused`: the phone lets nothing play by itself. `onGone`: there is nothing to show. */
export function Loop({ clip, plays, at, onRefused, onGone, className }: { clip: Clip; plays: boolean; /** The still's second: the clip begins there, too. */ at?: number; onRefused: () => void; onGone?: () => void; className?: string }) {
  const box = useRef<HTMLSpanElement>(null);
  const video = useRef<HTMLVideoElement>(null);
  const [seen, setSeen] = useState(false);
  const [moves, setMoves] = useState(false);
  useEffect(() => {
    const o = new IntersectionObserver((es) => setSeen(es.at(-1)!.isIntersecting), { threshold: 0.35 });
    if (box.current) o.observe(box.current);
    return () => o.disconnect();
  }, []);
  const on = plays && seen;
  // once it was in view it stays loaded, so that scrolling back loads nothing again
  const [loaded, setLoaded] = useState(false);
  if (on && !loaded) setLoaded(true);
  useEffect(() => {
    const v = video.current;
    if (!v) return;
    if (!on) { v.pause(); return; }
    v.muted = true;
    v.play().catch((e: unknown) => { if ((e as { name?: string }).name === 'NotAllowedError') onRefused(); });
  }, [on, loaded, onRefused]);
  return (
    <span ref={box} className={cn('absolute inset-0 block', className)}>
      {/* eslint-disable-next-line @next/next/no-img-element -- the media route already serves a sized still */}
      <img src={clipUrl(clip, 320, at)} alt="" loading="lazy" decoding="async" draggable={false} onError={onGone} className="absolute inset-0 size-full object-cover" />
      {loaded && <video ref={video} src={clipUrl(clip)} muted loop playsInline disableRemotePlayback preload="auto" aria-hidden="true" tabIndex={-1} onLoadedMetadata={(e) => { if (at) e.currentTarget.currentTime = at; }} onPlaying={() => setMoves(true)} className={cn('absolute inset-0 size-full object-cover transition-opacity duration-200 motion-reduce:transition-none', moves ? 'opacity-100' : 'opacity-0')} />}
    </span>
  );
}
