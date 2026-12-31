'use client';
// The versions of a model side by side, the newest first, in one row that scrolls sideways when they do not fit: each a
// column of the same rows, so what two versions have in common stands at one height. Over them, always in sight, the dial
// that turns them all, the large view, and each column's version with its own Approve. The turntable, the checks, what was asked and what the Modeler says of
// it beside the pictures, then the sheet's items and the version in numbers. A picture opens full screen with the same
// picture of every other version next to it. What is missing says why, in its place.
import { useLayoutEffect, useRef, useState } from 'react';
import type { WorkshopVersion, WorkshopView, SheetFile, SheetItem } from '@/server/workshop/view';
import { zoomItems } from '@/components/media/Lightbox';
import { AlmaText } from '@/components/shell/AlmaText';
import { Btn, Card, Dot } from '@/components/shell/atoms';
import { IconCheck } from '@/components/shell/icons';
import { fmtDate, fmtNum } from '@/components/lib/format';
import { faceWords, rigWords } from '@/lib/workshop';
import { cn } from '@/lib/utils';
import { Checks } from './Checks';
import { modelFileUrl, turntableOf, turntableUrls } from './common';
import { Compare } from './Compare';
import { TurnBar, Turntable, type Turn } from './turn';

const Label = ({ children }: { children: React.ReactNode }) => <span className="lbl">{children}</span>;
const pathOf = (v: number, f: string): string => `v${v}/review/${f}`;

/** What is not there, and why. */
const Missing = ({ children, tall }: { children: React.ReactNode; tall?: boolean }) => (
  <div data-missing="" className={cn('flex w-full items-center justify-center rounded-lg border border-dashed border-edge-strong px-4 py-3 text-center text-[12.5px] leading-normal text-sub [overflow-wrap:anywhere]', tall && 'aspect-square')}>{children}</div>
);

/** Every version's picture of the same thing, this one first: the full-screen view steps from v2's side to v1's. */
function openAcross(view: WorkshopView, v: WorkshopVersion, key: string, f: SheetFile): void {
  const at = (x: WorkshopVersion) => x.items?.find((i) => i.key === key)?.files.filter((y) => y.kind === 'image') ?? [];
  const labels = at(v).map((x) => x.label);
  const order = [...labels.slice(labels.indexOf(f.label)), ...labels.slice(0, labels.indexOf(f.label))];
  const versions = [v, ...view.versions.filter((x) => x !== v)];
  zoomItems(order.flatMap((label) => versions.flatMap((x) => at(x).filter((y) => y.label === label).map((y) => ({ src: modelFileUrl(view.id, pathOf(x.v, y.file), undefined, x.files), alt: `v${x.v} · ${label}` })))), 0);
}

function Item({ view, v, item }: { view: WorkshopView; v: WorkshopVersion; item: SheetItem }) {
  const pictures = item.files.filter((f) => f.kind === 'image');
  const clips = item.files.filter((f) => f.kind === 'video');
  return (
    <div data-item={item.key} className="flex min-w-0 flex-col gap-2">
      <Label>{item.title}</Label>
      {pictures.length > 0 && (
        <div className={cn('grid gap-1.5', pictures.length > 1 && 'grid-cols-2')}>
          {pictures.map((f) => (
            <button key={f.file} type="button" onClick={() => openAcross(view, v, item.key, f)} aria-label={`See v${v.v}, ${f.label}, full size`}
              className="relative block w-full cursor-zoom-in overflow-hidden rounded-lg border border-line bg-tile p-0">
              {/* eslint-disable-next-line @next/next/no-img-element */}
              <img src={modelFileUrl(view.id, pathOf(v.v, f.file), 960, v.files)} alt={`v${v.v}, ${f.label}`} width={f.w} height={f.h} loading="lazy" className="block h-auto w-full" />
              {pictures.length > 1 && <span className="absolute bottom-1 left-1 rounded-[4px] bg-black/60 px-1.5 py-px text-[10.5px] text-ink-3">{f.label}</span>}
            </button>
          ))}
        </div>
      )}
      {clips.length > 0 && (
        <div className="grid grid-cols-2 gap-1.5">
          {clips.map((f) => (
            <figure key={f.file} className="m-0 flex min-w-0 flex-col gap-1">
              <video src={modelFileUrl(view.id, pathOf(v.v, f.file), undefined, v.files)} controls muted loop playsInline preload="metadata" aria-label={`v${v.v}, ${f.label}`} className="block w-full rounded-lg border border-line bg-black" />
              <figcaption className="truncate text-[11.5px] text-sub">{f.label}</figcaption>
            </figure>
          ))}
        </div>
      )}
      {item.missing && (item.files.length ? <span className="text-[12px] leading-snug text-warn [overflow-wrap:anywhere]">{item.missing}</span> : <Missing>{item.missing}</Missing>)}
    </div>
  );
}

const MADE: Record<string, string> = { built: 'by hand in Blender', generated: 'by a 3D generator', user: 'from a file of yours', asset: 'from a library of ready models', kit: 'from the kit' };
const ON: Record<string, string> = { generated: 'on a generated model', user: 'on a file of yours', asset: 'on a ready model', built: 'on another model' };

function Facts({ v }: { v: WorkshopVersion }) {
  const s = v.stats ?? {};
  const held = s.imported ?? s.triangles;
  const over = held !== undefined && s.budget !== undefined && held > s.budget;
  const rows: [string, React.ReactNode][] = [
    ['Height', s.height === undefined ? undefined : `${fmtNum(s.height)} m`],
    ['Rig', rigWords(v.rig)],
    ['Mouth', faceWords(v.face)],
    ['Triangles', s.triangles === undefined ? undefined : <>{s.triangles.toLocaleString('en-US')}{s.budget !== undefined && held !== undefined && <span className={cn('block text-[11.5px]', over ? 'text-warn' : 'text-sub')}>{held !== s.triangles ? `${held.toLocaleString('en-US')} as imported, ` : ''}{over ? 'over' : 'within'} the style’s {s.budget.toLocaleString('en-US')}</span>}</>],
    ['Materials', s.materials],
    ['Made', s.madeFrom && [MADE[s.madeFrom.kind] ?? s.madeFrom.kind, s.madeFrom.on && (s.madeFrom.on.model ? `on ${s.madeFrom.on.model}` : ON[s.madeFrom.on.kind]), s.madeFrom.service, s.madeFrom.cost].filter(Boolean).join(' · ')],
    ['Spent so far', s.cost && `€${s.cost.eur.toFixed(2)} of €${s.cost.cap.toFixed(0)}`],
  ];
  return (
    <div className="flex min-w-0 flex-col gap-1.5">
      <Label>In numbers</Label>
      <dl className="m-0 flex flex-col text-[12.5px]">
        {rows.filter(([, x]) => x !== undefined && x !== '').map(([k, x]) => (
          <div key={k} className="flex items-baseline justify-between gap-3 border-t border-line py-1.5 first:border-t-0"><dt className="flex-none text-sub">{k}</dt><dd className="m-0 min-w-0 text-right tabular-nums [overflow-wrap:anywhere]">{x}</dd></div>
        ))}
      </dl>
    </div>
  );
}

function Words({ v }: { v: WorkshopVersion }) {
  return (
    <div className="flex min-w-0 flex-col gap-3.5">
      <div className="flex flex-col gap-1.5">
        <Label>{v.round === 1 ? 'The idea' : v.by === 'owner' ? 'Your notes' : 'What Alma asked for'}</Label>
        <p className="m-0 whitespace-pre-wrap text-[13px] leading-normal text-ink-2 [overflow-wrap:anywhere]">{v.asked}</p>
      </div>
      <div className="flex flex-col gap-1.5">
        <Label>What the Modeler says</Label>
        {v.notes ? <div data-notes="" className="scroll max-h-[320px] overflow-y-auto text-[13px] leading-normal text-ink-3"><AlmaText text={v.notes} film="library" /></div> : <span className="text-[12.5px] text-mute">It left no notes with this version.</span>}
      </div>
    </div>
  );
}

/** A column's version, in the row over the pictures that stays in sight: its number, what it is, and its own Approve. */
function Head({ view, v, onApprove }: { view: WorkshopView; v: WorkshopVersion; onApprove?: () => void }) {
  return (
    // relative: it holds its own sr-only words, which would else widen the page as the row scrolls
    <div data-head={v.v} className="relative flex min-h-9 min-w-0 flex-wrap items-center gap-x-2 gap-y-1 px-1 py-1">
      <h2 className="m-0 text-[16px] font-semibold tracking-[-0.01em]">v{v.v}</h2>
      {v.current ? <span className="inline-flex h-5 flex-none items-center gap-1 rounded-[10px] bg-ink px-[7px] text-[11px] font-medium text-bg"><IconCheck size={11} />{v.forYou ? 'Approved for you' : 'Approved'}</span>
        : v.approved && <span className="text-[12px] text-sub">approved before</span>}
      {onApprove && <Btn data-ask={`approve-${v.v}`} onClick={onApprove} className="h-7 px-2.5 text-[12.5px]">Approve v{v.v}{v.current ? ' again' : ''}</Btn>}
      <span className="ml-auto text-[12px] text-mute max-[760px]:hidden">{fmtDate(v.handed)}</span>
      <span className="sr-only">of {view.name}</span>
    </div>
  );
}

/** What is wrong with the files or the approval of a version, over its pictures. */
function Wrong({ v }: { v: WorkshopVersion }) {
  const words = [v.changed && `v${v.v} is not what was handed in: ${v.changed}.`, v.noClick && (v.forYou ? `The app has no record that you let ${v.forYou.name} approve v${v.v} as it is now.` : `Your last click on Approve was not for v${v.v} as it is now.`)].filter(Boolean);
  return words.length ? <span data-wrong="" className="rounded-lg border border-bad/60 px-2.5 py-2 text-[12px] leading-snug text-ink-2 [overflow-wrap:anywhere]">{words.join(' ')}</span> : null;
}

/** One version. `rows`: how many rows the columns share; none when it stands alone, and then its words are beside it. */
function Version({ view, v, keys, t, rows }: { view: WorkshopView; v: WorkshopVersion; keys: string[]; t: Turn; rows?: number }) {
  const clip = turntableUrls(view.id, v);
  const other = !!v.noSheet && !!v.items;
  const picture = (
    <div className="flex min-w-0 flex-col gap-2">
      <Wrong v={v} />
      {clip ? <Turntable {...clip} label={`v${v.v}, the turntable`} t={t} />
        : <Missing tall>{v.noSheet ? <span><b className="font-medium text-ink">Handed in without a review sheet.</b><br />{v.noSheet}</span> : v.sheetProblem ? `v${v.v}: ${v.sheetProblem}.` : v.items?.find((i) => i.key === 'turntable')?.missing ?? 'No review sheet with this version.'}</Missing>}
      {other && <span data-other-files="" className="rounded-lg border border-warn/50 px-2.5 py-2 text-[12px] leading-snug text-ink-2">These pictures are of other files than this version. It was handed in without a sheet of its own: {v.noSheet}</span>}
    </div>
  );
  const items = keys.map((k) => { const i = v.items?.find((x) => x.key === k); return i ? <Item key={k} view={view} v={v} item={i} /> : <div key={k} />; });
  const tone = v.current ? 'border-ink/60' : undefined;
  if (!rows) {
    return (
      <Card as="article" aria-label={`v${v.v}`} data-version={v.v} className={cn('@container flex max-w-[1500px] flex-col gap-4 p-4', tone)}>
        <div className="grid items-start gap-x-6 gap-y-4 @[600px]:grid-cols-2">{picture}<div className="flex min-w-0 flex-col gap-4"><Checks v={v} /><Words v={v} /></div></div>
        <div className="grid items-start gap-x-6 gap-y-5 @[600px]:grid-cols-2">{items}<Facts v={v} /></div>
      </Card>
    );
  }
  return (
    <Card as="article" aria-label={`v${v.v}`} data-version={v.v} style={{ gridRow: `1 / span ${rows}` }} className={cn('grid snap-start grid-rows-subgrid content-start gap-4 p-4', tone)}>
      {picture}<Checks v={v} /><Words v={v} />{items}<Facts v={v} />
    </Card>
  );
}

/** The version being made: its place beside the others, with what was asked. */
function Making({ view, children, rows }: { view: WorkshopView; children: React.ReactNode; rows?: number }) {
  const o = view.open;
  if (!o) return null;
  return (
    <Card as="article" dashed aria-label={`v${o.v}, being made`} data-making={o.v} tabIndex={-1} style={rows ? { gridRow: `1 / span ${rows}` } : undefined} className="flex min-w-0 snap-start flex-col gap-4 self-start p-4 outline-none">
      {children}
      <div className="flex flex-col gap-1.5">
        <Label>{o.round === 1 ? 'The idea' : o.by === 'owner' ? 'Your notes' : 'What Alma asked for'}</Label>
        <p className="m-0 whitespace-pre-wrap text-[13px] leading-normal text-ink-2 [overflow-wrap:anywhere]">{o.asked}</p>
      </div>
      {o.round === 1 && view.source.length > 0 && <span className="flex items-baseline gap-2 text-[12px] leading-normal text-sub [overflow-wrap:anywhere]"><Dot state="done" size={4} />With: {view.source.join(', ')}</span>}
    </Card>
  );
}

/** The two to look at first in the large view: the newest, and the approved one, else the one before. */
function firstTwo(view: WorkshopView): number[] {
  const can = view.versions.filter(turntableOf);
  const other = can.slice(1).find((v) => v.current) ?? can[1];
  return [can[0], other].flatMap((v) => (v ? [v.v] : []));
}

export function Versions({ view, t, making, onApprove }: { view: WorkshopView; t: Turn; making?: React.ReactNode; onApprove: (v: number) => void }) {
  const cols = view.versions.length + (view.open ? 1 : 0);
  // the items every version has a row for, in the sheet's own order; the turntable has its place above
  const keys = [...new Set(view.versions.flatMap((v) => v.items?.map((i) => i.key) ?? []))].filter((k) => k !== 'turntable');
  const rows = cols > 1 ? keys.length + 4 : undefined;
  const newest = view.versions[0]?.v;
  const turning = view.versions.filter(turntableOf).length;
  const [large, setLarge] = useState(false);
  // the names over the columns scroll sideways with them, and take them along when the keyboard moves there
  const heads = useRef<HTMLDivElement>(null);
  const row = useRef<HTMLDivElement>(null);
  const follow = (from: HTMLDivElement, to: HTMLDivElement | null) => { if (to && Math.abs(to.scrollLeft - from.scrollLeft) > 1) to.scrollLeft = from.scrollLeft; };
  // a version handed in, or a round opened, comes in at the left: a row still at its start shows it, one the owner has
  // scrolled stays where it is (a browser would otherwise keep the column it had in the first place)
  const start = useRef(true);
  const left = `${view.open?.v ?? ''}·${newest ?? ''}`;
  useLayoutEffect(() => { if (start.current && row.current) row.current.scrollLeft = 0; }, [left]);
  const across = 'grid grid-flow-col gap-4 auto-cols-[minmax(min(300px,82vw),1fr)] max-[760px]:gap-3';
  return (
    <div className="flex min-w-0 flex-col gap-2">
      {view.versions.length > 0 && (
        <div className="sticky top-14 z-10 flex min-w-0 flex-col gap-1 bg-bg/95 pb-1 pt-2 backdrop-blur max-[760px]:top-0">
          {turning > 0 && (
            <TurnBar t={t} many={turning > 1}>
              <Btn data-ask="large" onClick={() => setLarge(true)} className="ml-auto flex-none">{turning > 1 ? 'Compare large' : 'Larger'}</Btn>
            </TurnBar>
          )}
          <div ref={heads} onScroll={(e) => follow(e.currentTarget, row.current)} className={cn('overflow-x-hidden', across)}>
            {view.open && <div className="flex min-h-9 items-center gap-2 px-1 py-1"><h2 className="m-0 text-[16px] font-semibold tracking-[-0.01em]">v{view.open.v}</h2><span className="text-[12px] text-sub">being made</span></div>}
            {view.versions.map((v) => (
              <Head key={v.v} view={view} v={v}
                // the newest one's button is in the bar at the foot, with the notes
                onApprove={view.discarded || (v.current ? !v.noClick : v.v === newest && !view.open) ? undefined : () => onApprove(v.v)} />
            ))}
          </div>
        </div>
      )}
      {rows ? (
        <div ref={row} onScroll={(e) => { start.current = e.currentTarget.scrollLeft < 8; follow(e.currentTarget, heads.current); }} data-versions={view.versions.length} className={cn('scroll overflow-x-auto pb-2 [overflow-anchor:none] max-[760px]:snap-x', across)}>
          <Making view={view} rows={rows}>{making}</Making>
          {view.versions.map((v) => <Version key={v.v} view={view} v={v} keys={keys} t={t} rows={rows} />)}
        </div>
      ) : (
        <><Making view={view}>{making}</Making>{view.versions.map((v) => <Version key={v.v} view={view} v={v} keys={keys} t={t} />)}</>
      )}
      {large && <Compare view={view} t={t} first={firstTwo(view)} onClose={() => setLarge(false)} />}
    </div>
  );
}
