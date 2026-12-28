'use client';
// A scene heard and seen: its rough clip at the top, and all of its lines that have a sound one after the other, the line that
// plays lit and in view. Which files, in what order and with what pauses is heard.ts's.
import { useCallback, useEffect, useRef, useState, useSyncExternalStore } from 'react';
import type { RecordScene, RecordSheet } from '@/server/record/state';
import { mediaUrl, useReleasingRef } from '@/components/media/Media';
import { hush, onSoundStart, onSoundStop, startSound, useSoundHeld } from '@/components/media/Sound';
import { createRow, soundOfLine, turnAfter, type Playing, type Row, type Turn } from './heard';
import { plural, Tap } from './parts';
import { sceneWords } from './scene';
import type { Pending } from './useRecord';

type SoundOf = (line: RecordScene['lines'][number]) => ReturnType<typeof soundOfLine>;
/** What plays a scene through, the line it is at, and what each line sounds like now. */
export interface Through { row: Row; playing?: Playing; soundOf: SoundOf }

/** The page's one row. The line it is at comes into view. */
export function useThrough(sheet: RecordSheet | null | undefined, pending: ReadonlyMap<string, Pending>): Through {
  const soundOf: SoundOf = (l) => soundOfLine(l, !!sheet?.characters.find((c) => c.id === l.character)?.own, pending.get(l.id));
  const look = (id: string, last?: Turn) => { const scene = sheet?.scenes.find((s) => s.id === id); return scene && turnAfter(scene, soundOf, last); };
  const [row] = useState(() => createRow({ start: startSound, hush, stopped: onSoundStop, taken: onSoundStart }));
  // the page as it is when a line's turn comes, not as it was at the press
  useEffect(() => { row.sees(look); });
  const playing = useSyncExternalStore(row.subscribe, row.get, () => undefined);
  useEffect(() => () => row.stop(), [row]);
  const line = playing?.line;
  useEffect(() => {
    if (line) document.querySelector(`[data-line="${line}"]`)?.scrollIntoView({ block: 'center', behavior: matchMedia('(prefers-reduced-motion: reduce)').matches ? 'auto' : 'smooth' });
  }, [line]);
  useSoundHeld(playing?.path);
  return { row, playing, soundOf };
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

const Sign = ({ stop }: { stop: boolean }) => <svg width="11" height="11" viewBox="0 0 10 10" fill="currentColor" aria-hidden="true">{stop ? <rect x="1.5" y="1.5" width="7" height="7" rx="1" /> : <path d="M2 1l7 4-7 4z" />}</svg>;

/** Every line of the scene that has a sound, one after the other: does the talk work? Only where there are two or more to hear. */
export function PlayScene({ scene, off, through: { row, playing, soundOf } }: { scene: RecordScene; off: boolean; through: Through }) {
  const heard = scene.lines.filter(soundOf).length;
  const on = playing?.scene === scene.id;
  if (heard < 2 && !on) return null;
  const whole = heard === scene.lines.length;
  return (
    <div className="flex flex-wrap items-center gap-x-3 gap-y-1">
      <Tap disabled={off} onClick={() => (on ? row.stop() : row.play(scene.id))} className="px-4"><Sign stop={on} />{on ? 'Stop' : whole ? 'Play the scene' : 'Play the scene so far'}</Tap>
      {!whole && <span className="text-[13px] text-sub">{heard} of {plural(scene.lines.length, 'line')}</span>}
    </div>
  );
}

/** Stop, at the foot of the page while a scene plays: its own button goes out of view with the lines. */
export function StopBar({ sheet, through: { row, playing } }: { sheet: RecordSheet; through: Through }) {
  const scene = playing && sheet.scenes.find((s) => s.id === playing.scene);
  if (!scene) return null;
  return (
    <div className="flex items-center gap-3 border-t border-line bg-bg px-4 py-2">
      <span className="min-w-0 flex-1 text-[13px] leading-normal text-sub [overflow-wrap:anywhere]">{sceneWords(scene)}, line <span className="tabular-nums">{scene.lines.findIndex((l) => l.id === playing.line) + 1}</span> of <span className="tabular-nums">{scene.lines.length}</span></span>
      <Tap onClick={row.stop} aria-label="Stop the scene" className="flex-none px-4"><Sign stop />Stop</Tap>
    </div>
  );
}
