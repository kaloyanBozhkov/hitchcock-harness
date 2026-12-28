'use client';
// A scene heard and seen: its rough clip at the top, and all of its lines that have a sound one after the other, the line that
// plays lit and in view. Which files, in what order and with what pauses is heard.ts's.
import { useCallback, useEffect, useRef, useState, useSyncExternalStore } from 'react';
import type { RecordCharacter, RecordScene } from '@/server/record/state';
import { mediaUrl, useReleasingRef } from '@/components/media/Media';
import { hush, onSoundEnd, onSoundStart, startSound } from '@/components/media/Sound';
import { createRow, soundOfLine, turnsOf, type Playing, type Row } from './heard';
import { plural, Tap } from './parts';
import type { RecordStore } from './useRecord';

/** What plays a scene through, and the line it is at. */
export interface Through { row: Row; playing?: Playing }

/** The page's one row. The line it is at comes into view. */
export function useThrough(): Through {
  const [row] = useState(() => createRow({ start: startSound, hush, ended: onSoundEnd, taken: onSoundStart }));
  const playing = useSyncExternalStore(row.subscribe, row.get, () => undefined);
  useEffect(() => () => row.stop(), [row]);
  const line = playing?.line;
  useEffect(() => {
    if (line) document.querySelector(`[data-line="${line}"]`)?.scrollIntoView({ block: 'center', behavior: matchMedia('(prefers-reduced-motion: reduce)').matches ? 'auto' : 'smooth' });
  }, [line]);
  return { row, playing };
}

/** The newest quick look at the scene, in the page and not over the whole screen. It is one of the page's players: a line that is
 *  played, or recorded, stops it, and it stops them. */
export function Clip({ path, off }: { path: string; off: boolean }) {
  const video = useRef<HTMLVideoElement>(null);
  const release = useReleasingRef<HTMLVideoElement>(video);
  const stop = useCallback(() => video.current?.pause(), []);
  useEffect(() => onSoundStart(stop), [stop]);
  return (
    <figure className="m-0">
      <video key={path} ref={release} src={mediaUrl(path)} poster={mediaUrl(path, { w: 640 })} controls={!off} playsInline disablePictureInPicture preload="metadata" aria-label="Rough clip of this scene"
        onPlay={() => hush(stop)} className="block max-h-[60dvh] min-h-40 w-full rounded-t-[8px] bg-black object-contain" />
      <figcaption className="px-4 pt-2 text-[13px] text-sub">Rough clip, 480p</figcaption>
    </figure>
  );
}

/** Every line of the scene that has a sound, one after the other: does the talk work? Only where there are two or more to hear. */
export function PlayScene({ scene, all, store, off, through: { row, playing } }: { scene: RecordScene; all: Map<string, RecordCharacter>; store: RecordStore; off: boolean; through: Through }) {
  const turns = turnsOf(scene, (l) => soundOfLine(l, !!all.get(l.character)?.own, store.pending.get(l.id)));
  const on = playing?.scene === scene.id;
  if (turns.length < 2 && !on) return null;
  const whole = turns.length === scene.lines.length;
  return (
    <div className="flex flex-wrap items-center gap-x-3 gap-y-1">
      <Tap disabled={off} onClick={() => (on ? row.stop() : row.play(scene.id, turns))} className="px-4">
        <svg width="11" height="11" viewBox="0 0 10 10" fill="currentColor" aria-hidden="true">{on ? <rect x="1.5" y="1.5" width="7" height="7" rx="1" /> : <path d="M2 1l7 4-7 4z" />}</svg>
        {on ? 'Stop' : whole ? 'Play the scene' : 'Play the scene so far'}
      </Tap>
      {!whole && <span className="text-[13px] text-sub">{turns.length} of {plural(scene.lines.length, 'line')}</span>}
    </div>
  );
}
