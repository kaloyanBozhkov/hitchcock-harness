'use client';
// The board's Cast row: three boxes, Speaking characters,
// Non-speaking characters (silent ones and groups of extras) and Objects, each "n of m done" with a small face or
// picture per member carrying its own mark; under them, always shown, the stages line (Faces, Clothing, Sheets,
// Voices, Elements, Props), each with its count; a stage opens the same step as before, a box opens the Cast tab at
// its group. On the phone the boxes stack with the faces at the right and the stages wrap onto two rows of three.
// A mark or count cross-fades when it changes; nothing reflows.
import { groupLine, groupMark, KINDS, type CastByKind, type CastKind, type CastStage } from '@/components/lib/castKinds';
import type { FlowKey } from '@/components/lib/derive';
import { cn } from '@/lib/utils';
import { Avatar, CastGlyph, type ToRepo } from './parts';

const EMPTY_LINE = 'listed when the script is locked';

function GroupBox({ cast, kind, on, toRepo, onOpen, locked }: { cast: CastByKind; kind: CastKind; on: boolean; toRepo: ToRepo; onOpen: (k: CastKind) => void; locked: boolean }) {
  const g = cast.groups[kind];
  const empty = !g.members.length;
  const m = empty ? 'todo' : groupMark(g);
  const line = empty ? (locked || cast.listed ? 'none' : EMPTY_LINE) : groupLine(g);
  const shown = g.members.filter((x) => !x.notUsed);
  const names = shown.map((x) => x.name);
  const namesWords = names.length > 2 ? `${names.slice(0, 2).join(', ')} and ${names.length - 2} more` : names.join(', ');
  return (
    <button type="button" data-cast-box={kind} aria-pressed={on} onClick={() => onOpen(kind)} aria-label={`${g.title}, ${line}`}
      className={cn('box-border flex min-w-0 cursor-pointer flex-col justify-center gap-[3px] rounded-lg border px-[11px] py-[7px] text-left transition-[background-color,border-color,box-shadow] duration-200 max-[760px]:flex-row max-[760px]:items-center max-[760px]:gap-3 max-[760px]:py-2.5',
        on ? 'border-ink bg-[#141416] shadow-[inset_0_0_0_1px_#FAFAFA]' : empty ? 'border-dashed border-edge-strong bg-transparent hover:bg-panel' : 'border-edge bg-panel hover:bg-raised')}>
      <span className="flex min-w-0 flex-1 flex-col gap-[3px]">
        <span className={cn('truncate text-[12.5px] font-medium', empty && !on ? 'text-sub' : 'text-ink')}>{g.title}</span>
        <span key={line} className={cn('flex min-w-0 items-center gap-[5px] text-[11px] duration-200 animate-in fade-in-0 motion-reduce:animate-none', m === 'now' ? 'text-warn' : 'text-sub')}>
          <CastGlyph m={m} /><span className="truncate max-[760px]:whitespace-normal">{line}</span>
        </span>
      </span>
      {shown.length > 0 && (
        <span className="flex min-w-0 items-center gap-2 pt-[3px] max-[760px]:flex-none max-[760px]:pt-0">
          <span className="flex flex-none items-center gap-[5px]">
            {shown.slice(0, 5).map((x) => <Avatar key={x.id} m={x} toRepo={toRepo} size={22} mark={x.state === 'done' ? 'done' : x.state === 'now' ? 'now' : x.state === 'run' ? 'run' : 'todo'} />)}
          </span>
          <span className="min-w-0 truncate text-[11px] text-sub max-[760px]:hidden">{namesWords}</span>
        </span>
      )}
    </button>
  );
}

function Stage({ st, on, onOpen }: { st: CastStage; on: boolean; onOpen: () => void }) {
  return (
    <button type="button" data-stage={st.key} aria-pressed={on} onClick={onOpen} aria-label={`${st.label}, ${st.done} of ${st.of}`}
      className={cn('inline-flex min-w-0 cursor-pointer items-center gap-[5px] whitespace-nowrap rounded-md px-1.5 py-1 text-[11.5px] transition-colors duration-200 hover:bg-raised max-[760px]:h-11 max-[760px]:justify-center max-[760px]:rounded-full max-[760px]:border max-[760px]:px-2 max-[760px]:text-[12.5px]',
        on ? 'bg-raised max-[760px]:border-ink' : 'max-[760px]:border-edge')}>
      <span key={st.mark} className="inline-flex duration-200 animate-in fade-in-0 motion-reduce:animate-none"><CastGlyph m={st.of ? st.mark : 'todo'} /></span>
      <span className={cn('font-medium', st.of ? 'text-ink' : 'text-sub')}>{st.label}</span>
      {st.of > 0 && <span key={`${st.done}/${st.of}`} className="text-sub tabular-nums duration-200 animate-in fade-in-0 motion-reduce:animate-none"><span className="max-[760px]:hidden">{st.done} of {st.of}</span><span className="min-[761px]:hidden">{st.done}/{st.of}</span></span>}
    </button>
  );
}

/** The row's boxes and the stages line, as two cells of the board's grid (the label column is the board's). */
export function CastRow({ cast, open, castOn, toRepo, onOpen, onCast, locked }: {
  cast: CastByKind; open: FlowKey | 'cast'; castOn?: CastKind; toRepo: ToRepo; onOpen: (k: FlowKey) => void; onCast: (k?: CastKind) => void; locked: boolean;
}) {
  return (
    <>
      <div data-cast-row className="col-span-4 grid grid-cols-3 gap-2 max-[760px]:col-span-2 max-[760px]:grid-cols-1">
        {KINDS.map((k) => <GroupBox key={k} cast={cast} kind={k} on={open === 'cast' && castOn === k} toRepo={toRepo} onOpen={onCast} locked={locked} />)}
      </div>
      <span aria-hidden="true" className="max-[760px]:hidden" />
      <div data-stages className="col-span-4 flex min-w-0 items-center justify-between gap-x-1 overflow-hidden rounded-lg border border-edge px-2.5 py-1 max-[760px]:col-span-2 max-[760px]:grid max-[760px]:grid-cols-3 max-[760px]:gap-1.5 max-[760px]:border-0 max-[760px]:p-0">
        <span className="text-[11px] text-mute max-[760px]:col-span-3 max-[760px]:pb-0.5">Stages</span>
        {cast.stages.map((st) => (
          <Stage key={st.key} st={st} on={st.key === 'props' ? open === 'cast' && castOn === 'object' : open === st.key}
            onOpen={() => (st.key === 'props' ? onCast('object') : onOpen(st.key as FlowKey))} />
        ))}
      </div>
    </>
  );
}
