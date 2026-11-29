'use client';
// The small parts the cast views share: the board's marks with a dash for "not
// needed", a member's round face or square picture with its mark, a row's small tile with its label, a scene chip.
import { Media } from '@/components/media/Media';
import { IconCheck } from '@/components/shell/icons';
import { cn } from '@/lib/utils';
import type { CastMark, CastMember, CastTile } from '@/components/lib/castKinds';

export type ToRepo = (rel?: string) => string | undefined;

/** The four marks of the board's key (FlowBoard's StepGlyph, drawn the same) and a dash for "not needed". */
export function CastGlyph({ m, className }: { m: CastMark; className?: string }) {
  if (m === 'done') return <IconCheck size={11} aria-hidden="true" className={cn('flex-none text-ok', className)} />;
  if (m === 'now') return <span aria-hidden="true" className={cn('flex size-[11px] flex-none items-center justify-center', className)}><span className="size-[7px] rounded-full bg-warn" /></span>;
  if (m === 'run') return <span aria-hidden="true" className={cn('box-border size-[10px] flex-none animate-spin rounded-full border-[1.5px] border-edge-strong border-t-ink-3 [animation-duration:1.4s] motion-reduce:animate-none', className)} />;
  if (m === 'none') return <span aria-hidden="true" className={cn('flex w-[11px] flex-none justify-center text-mute', className)}>–</span>;
  return <span aria-hidden="true" className={cn('flex size-[11px] flex-none items-center justify-center', className)}><span className="box-border size-[9px] rounded-full border border-dashed border-mute" /></span>;
}
export const MARK_WORD: Record<CastMark, string> = { done: 'done', now: 'yours to look at', run: 'being made', todo: 'not yet', none: 'not needed' };

/** A member's face (round) or picture (square, an object or a group), with its mark at the corner when asked. */
export function Avatar({ m, toRepo, size = 22, mark }: { m: CastMember; toRepo: ToRepo; size?: number; mark?: CastMark }) {
  const round = m.kind !== 'object' && !m.group;
  return (
    <span className="relative inline-flex flex-none" style={{ width: size, height: size }} title={m.name}>
      {m.avatar
        ? <Media path={toRepo(m.avatar)} w={size * 4} alt={m.name} missingLabel="" className={cn('size-full border border-edge bg-raised', round ? 'rounded-full' : 'rounded-[5px]')} />
        : <span className={cn('box-border size-full border border-dashed border-edge-strong', round ? 'rounded-full' : 'rounded-[5px]')} />}
      {mark && mark !== 'none' && (
        <span className="absolute -bottom-[3px] -right-[3px] flex size-[11px] items-center justify-center rounded-full bg-bg">
          <CastGlyph m={mark} className="scale-[0.8]" />
        </span>
      )}
    </span>
  );
}

const play = (
  <span aria-hidden="true" className="absolute inset-0 m-auto flex size-[18px] items-center justify-center rounded-full bg-black/70">
    <svg width="7" height="8" viewBox="0 0 7 8" fill="#FAFAFA"><path d="M0 0l7 4-7 4z" /></svg>
  </span>
);
const wave = (
  <svg width="16" height="12" viewBox="0 0 16 12" aria-hidden="true" stroke="#A1A1AA" strokeWidth="1.4" strokeLinecap="round"><path d="M2 5v2M5 3v6M8 1v10M11 3v6M14 5v2" /></svg>
);

/** One small tile of a row: its picture (a still, a video's frame with a play mark, a sound's wave; a dashed box when
 *  there is none yet, a dash when it is not needed), its count badge, and its label with its mark under it. */
export function TileView({ t, toRepo, size = 42, label = true, hot }: { t: CastTile; toRepo: ToRepo; size?: number; label?: boolean; hot?: boolean }) {
  const none = t.mark === 'none';
  return (
    <span data-cast-tile={t.key} data-mark={t.mark} className="flex w-max min-w-[42px] flex-none flex-col items-center gap-1" title={`${t.label}: ${MARK_WORD[t.mark]}`}>
      <span className={cn('relative block overflow-hidden rounded-[6px] transition-[border-color,box-shadow] duration-200', hot && 'ring-1 ring-warn')} style={{ width: size, height: size }}>
        {t.path && t.media !== 'audio' && t.media !== 'none'
          ? <Media path={toRepo(t.path)} w={size * 4} t={0.5} alt={t.label} missingLabel="" className="size-full border border-edge bg-raised" />
          : <span className={cn('box-border flex size-full items-center justify-center rounded-[6px] border', none ? 'border-dashed border-edge text-mute' : t.media === 'audio' && t.mark === 'done' ? 'border-edge bg-panel' : 'border-dashed border-edge-strong')}>
            {none ? <span className="text-[11px]">–</span> : t.media === 'audio' && t.mark === 'done' ? wave : null}
          </span>}
        {t.path && t.media === 'video' && play}
        {t.badge && <span className="absolute bottom-0.5 right-0.5 rounded-[3px] bg-black/80 px-[3px] text-[9.5px] font-medium leading-[13px] text-ink tabular-nums">{t.badge}</span>}
      </span>
      {label && (
        <span className={cn('flex items-center gap-[3px] whitespace-nowrap text-[10.5px]', t.mark === 'now' ? 'text-warn' : 'text-sub')}>
          <CastGlyph m={t.mark} className="scale-90" />{t.label}
        </span>
      )}
    </span>
  );
}

/** A scene a look or an object is used from: "S5". */
export function SceneChip({ id }: { id: string }) {
  return <span className="inline-flex h-[18px] items-center rounded-[4px] border border-edge px-1.5 font-mono text-[10.5px] text-ink-3">{id}</span>;
}

/** A quiet tag beside a name: "From the library", "Group of extras", "3 looks". */
export function Tag({ children, className }: { children: React.ReactNode; className?: string }) {
  return <span className={cn('inline-flex h-[20px] flex-none items-center whitespace-nowrap rounded-full border border-edge px-2 text-[11.5px] text-sub', className)}>{children}</span>;
}
