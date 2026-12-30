'use client';
// The library's moments (/library?tab=moments): things that worked in a film, as short clips that play without sound while they are in view,
// found by what they say. A tap opens one (MomentView.tsx), and the address names it, so that the phone's back button closes it.
import { useCallback, useEffect, useMemo, useRef, useState, useSyncExternalStore } from 'react';
import { flushSync } from 'react-dom';
import { useSearchParams } from 'next/navigation';
import { findTyped } from '@/lib/momentSearch';
import type { Moment, MomentShelf } from '@/server/library/moments';
import { Tap } from '@/components/record/parts';
import { IconPlay, IconSearch } from '@/components/shell/icons';
import { cn } from '@/lib/utils';
import { WayTile } from './Beats';
import { Loop } from './Loop';
import { MomentView } from './MomentView';

const CALM = '(prefers-reduced-motion: reduce)';
const savesData = (): boolean => !!(navigator as { connection?: { saveData?: boolean } }).connection?.saveData;
/** The owner's phone is to move little, or to load little: stills, each with a button. */
const useStills = (): boolean => useSyncExternalStore(
  (f) => { const m = window.matchMedia(CALM); m.addEventListener('change', f); return () => m.removeEventListener('change', f); },
  () => window.matchMedia(CALM).matches || savesData(), () => true,
);

function useShelf(): { shelf?: MomentShelf; error?: string; again: () => void } {
  const [shelf, setShelf] = useState<MomentShelf>();
  const [error, setError] = useState<string>();
  const read = useCallback(() => {
    fetch('/api/library/moments', { cache: 'no-store' })
      .then(async (r) => (r.ok ? ((await r.json()) as MomentShelf) : Promise.reject(new Error(String(r.status)))))
      .then((s) => { setShelf(s); setError(undefined); })
      .catch(() => setError('The moments could not be read. Is your Mac awake?'));
  }, []);
  useEffect(read, [read]);
  return { shelf, error, again: read };
}

/** A clip in the grid. */
function Tile({ m, stills, rest, onRefused, onOpen }: { m: Moment; stills: boolean; /** Another one is open over it. */ rest: boolean; onRefused: () => void; onOpen: () => void }) {
  const [wanted, setWanted] = useState(false);
  const [gone, setGone] = useState(false);
  const clip = gone ? undefined : m.clip;
  return (
    <li data-moment={m.id} className="relative min-w-0">
      <button type="button" onClick={onOpen} className="flex w-full min-w-0 cursor-pointer flex-col gap-2 border-0 bg-transparent p-0 text-left">
        <span className="relative block aspect-[4/5] w-full overflow-hidden rounded-[10px] border border-edge bg-tile">
          {clip ? (
            <Loop clip={clip} plays={!rest && (!stills || wanted)} onRefused={onRefused} onGone={() => setGone(true)} />
          ) : <span className="absolute inset-0 flex items-center overflow-hidden p-4 text-[17px] leading-snug text-ink-2 [overflow-wrap:anywhere]">{m.means}</span>}
        </span>
        <span className="flex min-w-0 flex-col gap-0.5">
          <span className="text-[15px] font-medium leading-snug text-ink [overflow-wrap:anywhere]">{m.name}</span>
          {clip && <span className="text-[13px] leading-normal text-sub [overflow-wrap:anywhere]">{m.means}</span>}
        </span>
      </button>
      {clip && stills && (
        <span className="pointer-events-none absolute inset-x-0 top-0 flex aspect-[4/5] items-end justify-end p-2">
          <button type="button" aria-label={`${wanted ? 'Stop' : 'Play'} the clip of ${m.name}`} onClick={() => setWanted(!wanted)} className="pointer-events-auto flex size-11 cursor-pointer items-center justify-center rounded-full border border-white/30 bg-black/65 text-white">
            {wanted ? <span aria-hidden="true" className="size-3 rounded-[2px] bg-white" /> : <IconPlay size={14} />}
          </button>
        </span>
      )}
    </li>
  );
}

const inAddress = (): string | undefined => new URLSearchParams(window.location.search).get('m') ?? undefined;
/** So many were opened here one after the other, since the shelf: the phone's back button goes one back, and All moments all of them. */
const STEPS = 'moments';
const steps = (): number => Number((window.history.state as Record<string, unknown> | null)?.[STEPS]) || 0;
const addressOf = (id?: string): string => `/library?tab=moments${id ? `&m=${id}` : ''}`;

export function Moments() {
  const { shelf, error, again } = useShelf();
  const [asked, setAsked] = useState('');
  const [refused, setRefused] = useState(false);
  const stills = useStills() || refused;
  const first = useSearchParams().get('m') ?? undefined;
  const [open, setOpen] = useState(first);
  useEffect(() => {
    const back = () => setOpen(inAddress());
    window.addEventListener('popstate', back);
    return () => window.removeEventListener('popstate', back);
  }, []);
  const found = useMemo(() => findTyped(shelf?.moments ?? [], asked), [shelf, asked]);
  const [effects, ways] = [found.filter((m) => m.kind === 'effect'), found.filter((m) => m.kind === 'story')];
  const shown = shelf?.moments.find((m) => m.id === open);
  const field = useRef<HTMLInputElement>(null);
  const noSound = useCallback(() => setRefused(true), []);

  // at once, inside the tap: a phone lets a clip be heard only then
  const show = (id: string) => {
    window.history.pushState({ [STEPS]: steps() + 1 }, '', addressOf(id));
    flushSync(() => setOpen(id));
  };
  const close = () => {
    if (steps()) { window.history.go(-steps()); return; }
    window.history.replaceState(null, '', addressOf());
    setOpen(undefined);
  };

  return (
    <div className="flex flex-col gap-5">
      {/* a computer has it under the title */}
      <p className="m-0 text-[15px] leading-normal text-sub min-[761px]:hidden">Find one by what it says before you make something new.</p>
      <label className="flex max-w-[480px] flex-col gap-2">
        <span className="text-[15px] text-ink-3">What should it say?</span>
        <span className="relative">
          <span className="pointer-events-none absolute left-3.5 top-1/2 -translate-y-1/2 text-mute"><IconSearch size={16} /></span>
          <input ref={field} type="search" value={asked} onChange={(e) => setAsked(e.target.value)} placeholder="messages pouring in" autoComplete="off" enterKeyHint="search"
            className="min-h-12 w-full rounded-[10px] border border-edge-strong bg-well pl-10 pr-3 text-[17px] text-ink placeholder:text-mute" />
        </span>
      </label>
      {error && <p role="alert" className="m-0 flex flex-wrap items-center gap-x-3 text-[15px] leading-normal text-warn">{error}<button type="button" onClick={again} className="min-h-11 cursor-pointer border-0 bg-transparent px-1 text-[15px] text-ink underline underline-offset-4">Try again</button></p>}
      {!shelf && !error && <p className="m-0 text-[15px] text-sub">Opening the shelf…</p>}
      <p role="status" className="m-0 text-[15px] leading-normal text-sub empty:sr-only">{!shelf ? '' : !shelf.moments.length ? 'There are no moments here yet.' : !found.length ? 'Nothing here says that yet.' : ''}</p>
      {!!shelf?.moments.length && !found.length && <Tap onClick={() => { setAsked(''); field.current?.focus(); }} className="-mt-2 self-start px-4">Show all</Tap>}
      {effects.length > 0 && (
        <ul role="list" className="m-0 grid list-none grid-cols-2 gap-x-3 gap-y-6 p-0 min-[761px]:grid-cols-[repeat(auto-fill,minmax(200px,1fr))] min-[761px]:gap-x-5">
          {effects.map((m) => <Tile key={m.id} m={m} stills={stills} rest={!!shown} onRefused={noSound} onOpen={() => show(m.id)} />)}
        </ul>
      )}
      {ways.length > 0 && (
        <section aria-labelledby="ways" className={cn('flex flex-col gap-4', effects.length > 0 && 'mt-4')}>
          <div className="flex flex-col gap-1">
            <h2 id="ways" className="m-0 text-[20px] font-semibold leading-tight tracking-[-0.01em]">Ways to tell it</h2>
            <p className="m-0 text-[15px] leading-normal text-sub">What comes after what, shot by shot.</p>
          </div>
          <ul role="list" className="m-0 grid list-none gap-x-8 gap-y-7 p-0 min-[761px]:grid-cols-[repeat(auto-fill,minmax(380px,1fr))]">
            {ways.map((m) => <WayTile key={m.id} m={m} all={shelf!.moments} onOpen={() => show(m.id)} />)}
          </ul>
        </section>
      )}
      {!!shelf?.broken.length && (
        <p className="m-0 text-[13px] leading-normal text-sub [overflow-wrap:anywhere]">Left out, since the card can’t be read: {shelf.broken.map((b) => `${b.id} (${b.why})`).join('; ')}.</p>
      )}
      <MomentView m={shown} all={shelf?.moments ?? []} stills={stills} onRefused={noSound} onShow={show} onClose={close} />
    </div>
  );
}
