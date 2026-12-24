'use client';
// The versions of a model side by side, the newest first (stacked on a phone): each a column of the same rows, so what
// two versions have in common stands at one height. The turntable, the checks, what was asked and what the Modeler says of
// it beside the pictures, then the sheet's items and the version in numbers. A picture opens full screen with the same
// picture of every other version next to it. What is missing says why, in its place.
import type { WorkshopVersion, WorkshopView, SheetFile, SheetItem } from '@/server/workshop/view';
import { zoomItems } from '@/components/media/Lightbox';
import { AlmaText } from '@/components/shell/AlmaText';
import { Btn, Card, Dot } from '@/components/shell/atoms';
import { IconCheck } from '@/components/shell/icons';
import { fmtDate, fmtNum } from '@/components/lib/format';
import { faceWords, rigWords } from '@/lib/workshop';
import { cn } from '@/lib/utils';
import { Checks } from './Checks';
import { modelFileUrl } from './common';
import { Turntable, type Turn } from './turn';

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
  zoomItems(order.flatMap((label) => versions.flatMap((x) => at(x).filter((y) => y.label === label).map((y) => ({ src: modelFileUrl(view.id, pathOf(x.v, y.file)), alt: `v${x.v} · ${label}` })))), 0);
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
              <img src={modelFileUrl(view.id, pathOf(v.v, f.file), 960)} alt={`v${v.v}, ${f.label}`} width={f.w} height={f.h} loading="lazy" className="block h-auto w-full" />
              {pictures.length > 1 && <span className="absolute bottom-1 left-1 rounded-[4px] bg-black/60 px-1.5 py-px text-[10.5px] text-ink-3">{f.label}</span>}
            </button>
          ))}
        </div>
      )}
      {clips.length > 0 && (
        <div className="grid grid-cols-2 gap-1.5">
          {clips.map((f) => (
            <figure key={f.file} className="m-0 flex min-w-0 flex-col gap-1">
              <video src={modelFileUrl(view.id, pathOf(v.v, f.file))} controls muted loop playsInline preload="metadata" aria-label={`v${v.v}, ${f.label}`} className="block w-full rounded-lg border border-line bg-black" />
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
    ['Made', s.madeFrom && [MADE[s.madeFrom.kind] ?? s.madeFrom.kind, s.madeFrom.service, s.madeFrom.cost].filter(Boolean).join(' · ')],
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

/** One version. `rows`: how many rows the columns share; none when it stands alone, and then its words are beside it. */
function Version({ view, v, keys, t, alone, onApprove }: { view: WorkshopView; v: WorkshopVersion; keys: string[]; t: Turn; alone: boolean; onApprove?: () => void }) {
  const turntable = v.items?.find((i) => i.key === 'turntable');
  const clip = turntable?.files[0];
  const other = !!v.noSheet && !!v.items;
  const head = (
      <div className="flex min-h-7 min-w-0 flex-wrap items-center gap-x-2 gap-y-1">
        <span className="text-[16px] font-semibold tracking-[-0.01em]">v{v.v}</span>
        {v.current ? <span className="inline-flex h-5 flex-none items-center gap-1 rounded-[10px] bg-ink px-[7px] text-[11px] font-medium text-bg"><IconCheck size={11} />Approved</span>
          : v.approved && <span className="text-[12px] text-sub">approved before</span>}
        {onApprove && <Btn onClick={onApprove} className="h-7 px-2.5 text-[12.5px]">Approve v{v.v}</Btn>}
        <span className="ml-auto text-[12px] text-mute">{fmtDate(v.handed)}</span>
      </div>
  );
  const picture = (
    <div className="flex min-w-0 flex-col gap-2">
      {clip ? <Turntable v={v.v} src={modelFileUrl(view.id, pathOf(v.v, clip.file))} poster={clip.poster ? modelFileUrl(view.id, pathOf(v.v, clip.poster)) : undefined} label={`v${v.v}, the turntable`} t={t} />
        : <Missing tall>{v.noSheet ? <span><b className="font-medium text-ink">Handed in without a review sheet.</b><br />{v.noSheet}</span> : v.sheetProblem ? `v${v.v}: ${v.sheetProblem}.` : turntable?.missing ?? 'No review sheet with this version.'}</Missing>}
      {other && <span data-other-files="" className="rounded-lg border border-warn/50 px-2.5 py-2 text-[12px] leading-snug text-ink-2">These pictures are of other files than this version. It was handed in without a sheet of its own: {v.noSheet}</span>}
    </div>
  );
  const items = keys.map((k) => { const i = v.items?.find((x) => x.key === k); return i ? <Item key={k} view={view} v={v} item={i} /> : <div key={k} />; });
  const tone = cn(v.current && 'border-ink/60');
  if (alone) {
    return (
      <Card as="article" aria-label={`v${v.v}`} data-version={v.v} className={cn('@container flex flex-col gap-4 p-4', tone)}>
        {head}
        <div className="grid items-start gap-x-6 gap-y-4 @[600px]:grid-cols-2">{picture}<div className="flex min-w-0 flex-col gap-4"><Checks v={v} /><Words v={v} /></div></div>
        <div className="grid items-start gap-x-6 gap-y-5 @[600px]:grid-cols-2">{items}<Facts v={v} /></div>
      </Card>
    );
  }
  return (
    <Card as="article" aria-label={`v${v.v}`} data-version={v.v} style={{ gridRow: `span ${keys.length + 5}` }} className={cn('grid grid-rows-subgrid content-start gap-4 p-4', tone)}>
      {head}{picture}<Checks v={v} /><Words v={v} />{items}<Facts v={v} />
    </Card>
  );
}

/** The version being made: its place beside the others, with what was asked. */
export function Making({ view, children, alone }: { view: WorkshopView; children: React.ReactNode; alone: boolean }) {
  const o = view.open;
  if (!o) return null;
  return (
    <Card as="article" dashed aria-label={`v${o.v}, being made`} data-making={o.v} className={cn('flex min-w-0 flex-col gap-4 self-start p-4', !alone && 'row-span-4')}>
      <div className="flex items-center gap-2"><span className="text-[16px] font-semibold tracking-[-0.01em]">v{o.v}</span><span className="ml-auto text-[12px] text-mute">round {o.round} · {fmtDate(o.at)}</span></div>
      {children}
      <div className="flex flex-col gap-1.5">
        <Label>{o.round === 1 ? 'The idea' : o.by === 'owner' ? 'Your notes' : 'What Alma asked for'}</Label>
        <p className="m-0 whitespace-pre-wrap text-[13px] leading-normal text-ink-2 [overflow-wrap:anywhere]">{o.asked}</p>
      </div>
      {o.round === 1 && view.source.length > 0 && <span className="flex items-baseline gap-2 text-[12px] leading-normal text-sub [overflow-wrap:anywhere]"><Dot state="done" size={4} />With: {view.source.join(', ')}</span>}
    </Card>
  );
}

export function Versions({ view, t, making, onApprove }: { view: WorkshopView; t: Turn; making?: React.ReactNode; onApprove: (v: number) => void }) {
  const cols = view.versions.length + (view.open ? 1 : 0);
  const alone = cols === 1;
  // the items every version has a row for, in the sheet's own order; the turntable has its place above
  const keys = [...new Set(view.versions.flatMap((v) => v.items?.map((i) => i.key) ?? []))].filter((k) => k !== 'turntable');
  const newest = view.versions[0]?.v;
  return (
    <div className={cn('grid items-start gap-4 max-[760px]:grid-cols-1', alone ? 'grid-cols-1' : 'grid-cols-[repeat(auto-fit,minmax(226px,1fr))]')}>
      {view.open && <Making view={view} alone={alone}>{making}</Making>}
      {view.versions.map((v) => (
        <Version key={v.v} view={view} v={v} keys={keys} t={t} alone={alone}
          // the newest one's button is in the bar at the foot, with the notes
          onApprove={v.current || view.discarded || (v.v === newest && !view.open) ? undefined : () => onApprove(v.v)} />
      ))}
    </div>
  );
}
