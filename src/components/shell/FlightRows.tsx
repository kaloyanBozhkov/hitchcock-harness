'use client';
// The running tray's generations in flight: one chip per take sent and not back, in the style of the
// sub-agent chips beside them. A chip fades and slides in when the take goes out and out when its video lands (the
// film state's next frame, from the watcher); nothing snaps. The minutes since it was sent tick on a local clock.
import { useEffect, useState } from 'react';
import { cn } from '@/lib/utils';
import { Dot } from './atoms';
import { flightWords, type FlightRow } from './inFlight';

/** The current time, moved on every 30 s while `on`. */
export function useMinuteClock(on: boolean): number {
  const [now, setNow] = useState(() => Date.now());
  useEffect(() => {
    if (!on) return;
    // eslint-disable-next-line react-hooks/set-state-in-effect -- the clock catches up when the rows come back
    setNow(Date.now());
    const id = setInterval(() => setNow(Date.now()), 30_000);
    return () => clearInterval(id);
  }, [on]);
  return now;
}

type Shown = { row: FlightRow; leaving: boolean; entered: boolean };

/** The rows as drawn: the current ones, and for 220 ms the ones that just left, fading out. */
function useShown(rows: FlightRow[]): [Shown[], (key: string) => void] {
  const [shown, setShown] = useState<Shown[]>(() => rows.map((row) => ({ row, leaving: false, entered: true })));
  const [seen, setSeen] = useState(rows);
  if (seen !== rows) {
    setSeen(rows);
    const now = new Map(rows.map((r) => [r.key, r]));
    const next: Shown[] = [];
    for (const s of shown) {
      const r = now.get(s.row.key);
      next.push(r ? { row: r, leaving: false, entered: s.entered || !s.leaving } : { ...s, leaving: true });
    }
    for (const r of rows) if (!shown.some((s) => s.row.key === r.key)) next.push({ row: r, leaving: false, entered: false });
    setShown(next);
  }
  // a frame after a row is drawn, its entering look turns into its open look (the transition runs)
  useEffect(() => {
    if (!shown.some((s) => !s.entered && !s.leaving)) return;
    const id = requestAnimationFrame(() => setShown((xs) => xs.map((s) => (s.leaving ? s : { ...s, entered: true }))));
    return () => cancelAnimationFrame(id);
  }, [shown]);
  const gone = (key: string) => setShown((xs) => xs.filter((s) => !(s.leaving && s.row.key === key)));
  // with reduced motion there is no transition to end: a row that left goes at once
  useEffect(() => {
    if (!shown.some((s) => s.leaving) || !window.matchMedia('(prefers-reduced-motion: reduce)').matches) return;
    const t = setTimeout(() => setShown((xs) => xs.filter((s) => !s.leaving)), 0);
    return () => clearTimeout(t);
  }, [shown]);
  return [shown, gone];
}

export function FlightRows({ rows, now }: { rows: FlightRow[]; now: number }) {
  const [shown, gone] = useShown(rows);
  return (
    <>
      {shown.map(({ row, leaving, entered }) => {
        const w = flightWords(row, now);
        const open = entered && !leaving;
        return (
          <span key={row.key} data-flight={row.stale ? 'stale' : 'rendering'} title={`${w.what} · ${w.when}`}
            onTransitionEnd={(e) => { if (leaving && e.propertyName === 'opacity') gone(row.key); }}
            className={cn('inline-flex min-h-6 min-w-0 max-w-full flex-none items-center gap-1.5 rounded-[6px] border border-edge bg-panel px-2 py-[3px] text-[11.5px] leading-[16px] transition-[opacity,transform] duration-200 ease-out motion-reduce:transition-none',
              row.stale ? 'border-dashed text-sub' : 'text-ink-3', open ? 'translate-y-0 opacity-100' : '-translate-y-1 opacity-0')}>
            <Dot state={row.stale ? 'waiting' : 'running'} />
            {/* one line when the column is wide enough; in a narrow one the time goes under, nothing is cut */}
            <span className="min-w-0">{w.what} <span className="whitespace-nowrap text-sub">· {w.when}</span></span>
          </span>
        );
      })}
    </>
  );
}
