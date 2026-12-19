'use client';
// Alma on the Experiments pages (the user, "in the Experiments tab, I need you to be there as
// well … The experiments should be done with her help"). The pages are outside any film, and there is one Alma per
// film, so her column there is a film's Alma, the same column as on that film's pages:
// - an experiment whose `film` names a film the harness knows: that film's Alma;
// - the list, or an experiment with no film or an unknown one: the film the user last had open in this browser
//   (lastPage.ts, hh-last-film), else the film last written in (the sidebar's order), else none: then the column says
//   to open a film first and offers the films to choose from.
// The header says whose Alma it is; where she was not fixed by the experiment, its film name is a menu of the films.
// The column and its providers sit beside the page, not around it, so a change of film draws the column again and the
// page stays as it is (the clips keep playing). The page tells the column what is on it (useExperimentsContext), and
// the column puts that in "Alma sees" as a film's page does: the pinned line and one chip the page keeps.
// On an experiment's page the column's film providers also draw the cards of that film waiting on the experiment
// (ExperimentAsks.tsx), put at the page's top with a portal, and that film's "Done picking" bar at the page's foot
//: one copy of the film's state serves the column and the cards.
import { useParams } from 'next/navigation';
import { createContext, useContext, useEffect, useLayoutEffect, useState, useSyncExternalStore } from 'react';
import { createPortal } from 'react-dom';
import type { ExperimentView } from '@/server/experiments';
import type { FilmRef } from '@/server/types';
import { useFilms } from '@/components/data/films';
import { FilmProvider } from '@/components/data/film';
import { ThreadProvider } from '@/components/data/thread';
import { UIProvider, useUIActions } from '@/components/data/ui';
import { useJson } from '@/components/pages/postCommon';
import { useSize } from '@/components/lib/sizes';
import { Edge } from '@/components/shell/Edge';
import { IconChevronDown } from '@/components/shell/icons';
import { keepLastFilm, LAST_FILM_EVENT, readLastFilm } from '@/components/shell/lastPage';
import type { FrameProps } from '@/components/shell/Shell';
import type { ExperimentsContext } from './context';
import { ChoicesTray } from '@/components/shell/ChoicesTray';
import { ExperimentAsks } from './ExperimentAsks';

// ---- The page's side: what is on it

const PageCtx = createContext<((c: ExperimentsContext | undefined) => void) | null>(null);

/** An Experiments page says what is on it; Alma's column puts it in "Alma sees" and sends it with every message. */
export function useExperimentsContext(c: ExperimentsContext): void {
  const set = useContext(PageCtx);
  const key = JSON.stringify(c);
  useLayoutEffect(() => { set?.(JSON.parse(key) as ExperimentsContext); }, [key, set]);
  useEffect(() => () => set?.(undefined), [set]);
}

// ---- The cards waiting on an experiment

const SlotCtx = createContext<((el: HTMLElement | null) => void) | null>(null);

/** The experiment's page gives the place at its top where the cards waiting on it go (ExperimentAsks.tsx): they are
 *  drawn inside the column's film providers and put there with a portal. */
export function useAsksSlot(): (el: HTMLElement | null) => void {
  return useContext(SlotCtx) ?? noSlot;
}
const noSlot = () => undefined;

// ---- Which film's Alma

const subLast = (cb: () => void) => { window.addEventListener(LAST_FILM_EVENT, cb); window.addEventListener('storage', cb); return () => { window.removeEventListener(LAST_FILM_EVENT, cb); window.removeEventListener('storage', cb); }; };

interface Whose { film?: string; title?: string; bound: boolean; reading: boolean }

function useWhose(): Whose {
  const id = useParams<{ id?: string }>()?.id;
  const { films, loaded, recent } = useFilms();
  // the same address as the experiment's page reads, so the two make one request
  const { data, error } = useJson<ExperimentView>(id ? `/api/experiments/${encodeURIComponent(id)}` : undefined);
  const last = useSyncExternalStore(subLast, readLastFilm, () => undefined);
  const find = (s?: string): FilmRef | undefined => (s ? films.find((f) => f.slug === s) : undefined);
  const own = find(data?.experiment?.film);
  if (own) return { film: own.slug, title: own.title, bound: true, reading: false };
  const reading = !loaded || (!!id && !data && !error);
  // until the experiment is read, no Alma: the last film's would show for a moment before the experiment's own
  if (reading) return { bound: false, reading };
  const lastFilm = find(last) ?? films.filter((f) => recent[f.slug]).sort((a, b) => (recent[b.slug] ?? '').localeCompare(recent[a.slug] ?? ''))[0];
  return { film: lastFilm?.slug, title: lastFilm?.title, bound: false, reading };
}

/** The films to choose from: in progress first, then delivered, each by title. */
function FilmOptions({ films }: { films: FilmRef[] }) {
  const group = (s: FilmRef['status']) => films.filter((f) => f.status === s).sort((a, b) => a.title.localeCompare(b.title));
  return (
    <>
      {[['In progress', group('in-progress')], ['Delivered', group('delivered')]].map(([label, list]) => (list as FilmRef[]).length ? (
        <optgroup key={label as string} label={label as string}>
          {(list as FilmRef[]).map((f) => <option key={f.slug} value={f.slug}>{f.title}</option>)}
        </optgroup>
      ) : null)}
    </>
  );
}

/** The thread header's first line: "Alma · <film>". Where the film was not fixed by the experiment, the film's name is
 *  a menu of the films; the one chosen is noted as the film last open. */
function WhoseHead({ w }: { w: Whose }) {
  const { films } = useFilms();
  const why = w.bound ? `This experiment is of ${w.title}, so ${w.title}’s Alma answers here.` : `The Alma of ${w.title}, the film you had open last. Choose another film’s Alma here.`;
  return (
    <span data-exp-whose={w.film} data-exp-bound={w.bound ? '' : undefined} className="flex min-w-0 items-center gap-1 text-[13px] font-semibold" title={why}>
      <span className="flex-none">Alma ·</span>
      {w.bound ? (
        <span className="truncate">{w.title}</span>
      ) : (
        // the film's name as it reads, with the native menu laid over it unseen: the menu opens on a click or a tap, and
        // the name keeps its own width (a native menu is as wide as its longest film)
        <span className="relative -ml-1 flex min-w-0 items-center gap-1 rounded-[6px] px-1 py-0.5 transition-colors hover:bg-raised has-[:focus-visible]:bg-raised">
          <span className="truncate">{w.title}</span>
          <IconChevronDown size={13} className="flex-none text-sub" />
          <label className="sr-only" htmlFor="exp-alma-film">Whose Alma answers on this page</label>
          <select id="exp-alma-film" value={w.film} onChange={(e) => keepLastFilm(e.target.value)}
            className="absolute inset-0 size-full cursor-pointer appearance-none opacity-0">
            <FilmOptions films={films} />
          </select>
        </span>
      )}
    </span>
  );
}

/** Puts what the page says into the film's "Alma sees": the pinned line, the page's chip, and the box's words. */
function Bridge({ page }: { page?: ExperimentsContext }) {
  const { setPinned, setHint, addChip, removeChip } = useUIActions();
  const pinned = page?.pinned ?? 'Experiments';
  useLayoutEffect(() => { setPinned(pinned); }, [pinned, setPinned]);
  // whose Alma she is is said in the header and on the phone's bar; the box keeps to what to ask
  const placeholder = page?.kind === 'experiment' ? 'Ask Alma about this experiment…' : 'Plan an experiment with Alma…';
  useLayoutEffect(() => { setHint({ placeholder, quick: [] }); }, [placeholder, setHint]);
  const chip = page?.chip;
  const chipKey = chip ? JSON.stringify(chip) : '';
  // the chip is the page's: it goes when the page, or this film's column, does; a chip taken out by its cross comes back
  // on the next change of what the page shows (as the Edit page's Seedance marks do)
  useEffect(() => {
    if (!chipKey) return;
    const c = JSON.parse(chipKey) as NonNullable<ExperimentsContext['chip']>;
    addChip(c);
    return () => removeChip(c.id);
  }, [chipKey, addChip, removeChip]);
  return null;
}

/** Alma's column when no film can answer yet: one quiet line, and the films to choose from. */
function NoFilmThread({ reading }: { reading: boolean }) {
  const { films } = useFilms();
  const threadW = useSize('thread');
  const line = reading ? 'Finding whose Alma answers here…' : 'Open a film first, or choose whose Alma answers here';
  const chooser = (id: string) => !reading && films.length ? (
    <>
      <label className="sr-only" htmlFor={id}>Whose Alma answers on this page</label>
      <select id={id} value="" onChange={(e) => e.target.value && keepLastFilm(e.target.value)}
        className="h-8 max-w-[220px] flex-none cursor-pointer truncate rounded-lg border border-edge bg-bg px-2 text-[12px] text-ink outline-none hover:bg-raised focus-visible:border-edge-strong">
        <option value="" disabled>Choose a film…</option>
        <FilmOptions films={films} />
      </select>
    </>
  ) : null;
  return (
    <aside aria-label="Thread with Alma" data-exp-nofilm="" style={{ '--thread-w': `${threadW}px` } as React.CSSProperties}
      className="relative flex min-w-0 flex-col bg-bg duration-200 animate-in fade-in motion-reduce:animate-none min-[761px]:h-full min-[761px]:w-[var(--thread-w)] min-[761px]:max-w-[60vw] min-[761px]:flex-none min-[761px]:border-l min-[761px]:border-line max-[760px]:fixed max-[760px]:inset-x-0 max-[760px]:bottom-0 max-[760px]:z-30 max-[760px]:border-t max-[760px]:border-line">
      <Edge name="thread" axis="x" sign={-1} label="The width of the thread" className="-left-[5px] max-[760px]:hidden" />
      <div className="flex h-14 flex-none items-center border-b border-line px-4 py-3 max-[760px]:hidden">
        <span className="truncate text-[13px] font-semibold">Alma</span>
      </div>
      <div className="flex min-h-0 flex-1 flex-col items-center justify-center gap-3 px-8 text-center max-[760px]:hidden">
        <div className="flex size-[30px] items-center justify-center rounded-full border border-edge text-[12px] font-semibold text-ink-3" aria-hidden="true">A</div>
        <p role="status" className="m-0 max-w-[280px] text-[13px] leading-normal text-sub">{line}</p>
        {chooser('exp-alma-choose')}
      </div>
      <div className="flex items-center gap-2 px-4 pb-[max(12px,env(safe-area-inset-bottom))] pt-3 text-[12.5px] text-sub min-[761px]:hidden">
        <span className="min-w-0 flex-1">{line}</span>
        {chooser('exp-alma-choose-phone')}
      </div>
    </aside>
  );
}

/** The Experiments pages' frame: the page, and beside it the Alma that answers there. */
export function ExperimentsThread({ frame: Frame, children }: { frame: React.ComponentType<FrameProps>; children: React.ReactNode }) {
  const w = useWhose();
  const [page, setPage] = useState<ExperimentsContext>();
  const film = w.film;
  const id = useParams<{ id?: string }>()?.id;
  // where the page puts the cards waiting on it, and the foot of the page, for that film's "Done picking" bar
  const [slot, setSlot] = useState<HTMLElement | null>(null);
  const [foot, setFoot] = useState<HTMLElement | null>(null);
  const expId = id ? decodeURIComponent(id) : undefined;
  // the column's providers wrap the column only (Shell's Frame, wrapThread), so a change of film leaves the page be
  const wrap = film ? (col: React.ReactNode) => (
    <FilmProvider key={film} film={film}>
      <ThreadProvider film={film}>
        <UIProvider film={film}>
          <Bridge page={page} />
          {expId && slot && createPortal(<ExperimentAsks id={expId} />, slot)}
          {expId && foot && createPortal(<ChoicesTray film={film} />, foot)}
          {/* another film's Alma fades in in place of the last (on a phone the column is a sheet of its own: as drawn) */}
          <div className="flex flex-none duration-200 animate-in fade-in motion-reduce:animate-none max-[760px]:contents">{col}</div>
        </UIProvider>
      </ThreadProvider>
    </FilmProvider>
  ) : undefined;
  return (
    <PageCtx.Provider value={setPage}>
      <SlotCtx.Provider value={setSlot}>
        <Frame film={film} borrowed threadHead={film ? <WhoseHead w={w} /> : undefined} threadWho={film ? `Alma · ${w.title}` : undefined} wrapThread={wrap}
          thread={film ? undefined : <NoFilmThread reading={w.reading} />}
          // a box-less place: the bar inside it is the page's last child, as on a film's page, so it sticks to the foot
          foot={expId ? <div ref={setFoot} className="contents" /> : undefined}>
          {children}
        </Frame>
      </SlotCtx.Provider>
    </PageCtx.Provider>
  );
}
