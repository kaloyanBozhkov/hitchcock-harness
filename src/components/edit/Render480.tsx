'use client';
// The phone's play control while the cut has no one file to play. Played live from its separate clips the cut stutters on a phone and its
// words glitch, so there is no live play there: in the play button's place, "Render it in 480p". A press asks for the
// version's 480p (cut/renders/v<n>-proxy.mp4, the existing render); the progress shows in the same place, and when the
// file lands the page puts the normal play button back, which plays that one file. Nothing starts by itself.
// The Edit page's phone player (EditPage.tsx PhoneRender480) and the New takes page's "in the cut" player
// (takes/use480.ts) both draw it; each swap fades.
import { cn } from '@/lib/utils';

/** Where the 480p stands, as this control shows it: not asked yet, being made (its percent), or failed. */
export interface R480 { state: 'ask' | 'running' | 'failed'; percent?: number; error?: string }

export function Render480({ r, onAsk, big }: { r: R480; onAsk: () => void; big?: boolean }) {
  const h = big ? 'h-11' : 'h-9';
  return (
    <span data-render480={r.state} key={r.state} className="inline-flex max-w-full items-center duration-200 animate-in fade-in-0">
      {r.state === 'ask' ? (
        <button type="button" onClick={onAsk} data-phone-render
          className={cn('inline-flex flex-none cursor-pointer items-center rounded-full bg-ink px-4 text-[13px] font-medium text-bg transition-opacity duration-200 active:opacity-80', h)}>Render it in 480p</button>
      ) : r.state === 'running' ? (
        <span role="status" className={cn('inline-flex min-w-0 items-center rounded-full border border-edge-strong px-4 font-mono text-[12.5px] tabular-nums text-ink-3', h)}>
          {`Rendering the 480p · ${Math.round(r.percent ?? 0)}%`}
        </span>
      ) : (
        <span role="status" className={cn('inline-flex min-w-0 items-center truncate px-1 text-[12.5px] text-bad', h)} title={r.error}>The 480p failed: see Renders on the desktop</span>
      )}
    </span>
  );
}
