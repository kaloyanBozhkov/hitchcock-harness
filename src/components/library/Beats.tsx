'use client';
// A way to tell something: shots in their order, and beside each the moment that goes with it. On the shelf as a row of small pictures, and open as
// a list, where a tap on a shot leads to its moment.
import type { Beat, Moment } from '@/server/library/moments';
import { plural } from '@/components/record/parts';
import { IconChevronRight } from '@/components/shell/icons';
import { cn } from '@/lib/utils';
import { clipUrl, Loop, secondOf } from './Loop';

/** "2 to 6 seconds". */
export const long = (s: number[]): string => `${s.join(' to ')} second${s.at(-1) === 1 ? '' : 's'}`;
const big = (s: string): string => s.replace(/^./, (c) => c.toUpperCase());
const momentOf = (all: readonly Moment[], b: Beat): Moment | undefined => all.find((x) => x.id === b.moment);
const FRAME = 'relative block aspect-[4/5] overflow-hidden rounded-md border border-edge bg-tile';
/** A shot that no moment goes with: its number. */
const Empty = ({ n }: { n: number }) => <span className="absolute inset-0 flex items-center justify-center text-[13px] tabular-nums text-mute">{n}</span>;

/** Whose it is, when it is only for one universe. */
export const OnlyFor = ({ m }: { m: Moment }) => m.universe && <span data-only-for="" className="text-[13px] leading-normal text-ink-3 [overflow-wrap:anywhere]">Only for {m.universe}</span>;

/** On the shelf. */
export function WayTile({ m, all, onOpen }: { m: Moment; all: readonly Moment[]; onOpen: () => void }) {
  return (
    <li data-moment={m.id} className="min-w-0">
      <button type="button" onClick={onOpen} className="flex w-full min-w-0 cursor-pointer flex-col gap-2.5 border-0 bg-transparent p-0 text-left">
        <span aria-hidden="true" className="flex w-full gap-1.5">
          {m.beats.map((b, i) => {
            const clip = momentOf(all, b)?.clip;
            // eslint-disable-next-line @next/next/no-img-element -- the media route already serves a sized still
            return <span key={i} className={cn(FRAME, 'min-w-0 max-w-[72px] flex-1')}><Empty n={i + 1} />{clip && <img src={clipUrl(clip, 160, secondOf(m.beats, i, clip))} alt="" loading="lazy" decoding="async" draggable={false} onError={(e) => { e.currentTarget.hidden = true; }} className="absolute inset-0 size-full object-cover" />}</span>;
          })}
        </span>
        <span className="flex min-w-0 flex-col gap-0.5">
          <span className="text-[15px] font-medium leading-snug text-ink [overflow-wrap:anywhere]">{m.name}</span>
          <span className="text-[13px] leading-normal text-sub [overflow-wrap:anywhere]">{m.means}</span>
          <span className="text-[13px] leading-normal text-mute">{plural(m.beats.length, 'shot')}{m.seconds && `, ${long(m.seconds)}`}</span>
          <OnlyFor m={m} />
        </span>
      </button>
    </li>
  );
}

/** Open: each shot, how long it is, and its moment. */
export function Beats({ m, all, stills, onRefused, onShow }: { m: Moment; all: readonly Moment[]; stills: boolean; onRefused: () => void; onShow: (id: string) => void }) {
  return (
    <ol role="list" className="m-0 flex list-none flex-col gap-2 p-0">
      {m.beats.map((b, i) => {
        const its = momentOf(all, b);
        const row = (
          <>
            <span className={cn(FRAME, 'w-[72px] flex-none self-start')}><Empty n={i + 1} />{its?.clip && <Loop clip={its.clip} plays={!stills} at={secondOf(m.beats, i, its.clip)} onRefused={onRefused} />}</span>
            <span className="flex min-w-0 flex-1 flex-col justify-center gap-0.5">
              <span className="text-[16px] leading-snug text-ink-2 [overflow-wrap:anywhere]">{big(b.what)}</span>
              {b.seconds && <span className="text-[13px] leading-normal text-sub">{long(b.seconds)}</span>}
              {its && <span className="flex items-center gap-1 text-[13px] font-medium leading-normal text-ink">{its.name}<IconChevronRight size={14} /></span>}
            </span>
          </>
        );
        const line = 'flex w-full items-stretch gap-3 rounded-lg p-0 text-left';
        return <li key={i}>{its ? <button type="button" onClick={() => onShow(its.id)} className={cn(line, 'cursor-pointer border-0 bg-transparent')}>{row}</button> : <div className={line}>{row}</div>}</li>;
      })}
    </ol>
  );
}
