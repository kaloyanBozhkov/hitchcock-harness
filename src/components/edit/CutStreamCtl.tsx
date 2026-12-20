'use client';
// The phone's play control while the cut's stream is being made (useCutStream.ts): in the play button's
// place, "Preparing · N%" (the same pill as Render480's "Rendering the 480p"), and the play button back the moment the
// stream is there. A build guessed long (over 30 s: a long cut nothing of which is made yet) waits for a press:
// "Prepare to play · about N s". Each swap fades.
import { cn } from '@/lib/utils';
import type { CutStream } from './useCutStream';

export function CutStreamCtl({ ctl, big }: { ctl: NonNullable<CutStream['ctl']>; big?: boolean }) {
  const h = big ? 'h-11' : 'h-9';
  return (
    <span data-cut-stream={ctl.state} key={ctl.state} className="inline-flex max-w-full items-center duration-200 animate-in fade-in-0">
      {ctl.state === 'prepare' ? (
        <button type="button" onClick={ctl.go} data-stream-prepare
          className={cn('inline-flex flex-none cursor-pointer items-center rounded-full bg-ink px-4 text-[13px] font-medium text-bg transition-opacity duration-200 active:opacity-80', h)}>
          {`Prepare to play · about ${Math.max(1, Math.round(ctl.guess))} s`}
        </button>
      ) : (
        <span role="status" className={cn('inline-flex min-w-0 items-center rounded-full border border-edge-strong px-4 font-mono text-[12.5px] tabular-nums text-ink-3', h)}>
          {`Preparing · ${Math.round(ctl.percent)}%`}
        </span>
      )}
    </span>
  );
}
