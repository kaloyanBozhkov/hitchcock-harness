'use client';
// Pieces shared by the Workshop's list, its forms and a model's page: the status word, the checks in one line, a choice in a form, the
// file route's address, a read that stays fresh while Alma works, and a press of one of its buttons.
import { useCallback, useEffect, useRef, useState } from 'react';
import { almaFetch } from '@/components/data/almaOutbox';
import { forgetGet } from '@/components/lib/sharedGet';
import { NO_ANSWER, useJson } from '@/components/pages/postCommon';
import { Dot } from '@/components/shell/atoms';
import type { ModelStatus } from '@/server/library/models';
import type { WorkshopVersion, WorkshopView } from '@/server/workshop/view';
import type { Tone, Verdict } from '@/lib/workshop';
import { fmtDate } from '@/components/lib/format';
import { cn } from '@/lib/utils';

const STATUS: Record<ModelStatus, { word: string; dot: 'running' | 'waiting' | 'done' }> = {
  draft: { word: 'Draft', dot: 'running' }, 'in review': { word: 'In review', dot: 'waiting' }, approved: { word: 'Approved', dot: 'done' },
};
export function StatusChip({ status, className }: { status: ModelStatus; className?: string }) {
  const s = STATUS[status];
  return (
    <span data-model-status={status} className={cn('inline-flex h-5 flex-none items-center gap-1.5 rounded-[10px] border border-edge-strong bg-bg px-[7px] text-[11px] font-medium text-ink', className)}>
      <Dot state={s.dot} />{s.word}
    </span>
  );
}

/** The small ring of something that waits for the owner. */
export const WaitRing = ({ className }: { className?: string }) => <span aria-hidden="true" className={cn('box-border size-[7px] flex-none rounded-full border-[1.5px] border-ink bg-bg', className)} />;

/** One of a few choices, as a pressed chip. */
export function Choice({ on, className, children, ...rest }: Omit<React.ButtonHTMLAttributes<HTMLButtonElement>, 'aria-pressed' | 'type'> & { on: boolean }) {
  return (
    <button type="button" aria-pressed={on} {...rest}
      className={cn('inline-flex h-8 cursor-pointer items-center rounded-lg border px-3 text-[13px] font-medium disabled:cursor-not-allowed disabled:border-dashed disabled:text-mute max-[760px]:h-10', on ? 'border-sub bg-raised text-ink' : 'border-edge text-sub hover:text-ink', className)}>
      {children}
    </button>
  );
}

/** A text field of the Workshop's forms, but for its border and size. */
export const FIELD = 'w-full rounded-lg border bg-well text-ink outline-none transition-colors duration-150 placeholder:text-mute focus:border-edge-strong';

const TONE: Record<Tone, string> = { ok: 'bg-ok', warn: 'bg-warn', bad: 'bg-bad', unknown: 'border border-dashed border-sub' };
/** A check's mark: green passed, amber a warning, red failed, a dashed ring for not checked or not known. */
export const ToneDot = ({ tone, className }: { tone: Tone; className?: string }) => <span aria-hidden="true" className={cn('box-border inline-block size-2 flex-none rounded-full', TONE[tone], className)} />;

export function VerdictLine({ v, className }: { v: Verdict; className?: string }) {
  return (
    <span data-verdict={v.tone} className={cn('flex min-w-0 items-baseline gap-2', className)}>
      <ToneDot tone={v.tone} className="translate-y-[0.5px]" />
      <span className={cn('min-w-0', v.tone === 'bad' ? 'text-bad' : 'text-ink-2')}>{v.words}</span>
    </span>
  );
}

/** The address of a file of a model (`w`: a WebP thumbnail that wide). `files`: its version's sum, so that a version whose
 *  files changed is drawn anew and never from the browser's copy of what it was. */
export function modelFileUrl(id: string, file: string, w?: number, files?: string): string {
  const q = new URLSearchParams({ f: file });
  if (files) q.set('of', files.slice(7, 23));
  if (w) q.set('w', String(w));
  return `/api/workshop/${encodeURIComponent(id)}/file?${q.toString()}`;
}

/** The files of a version's turntable, as paths in the model; undefined without one. */
export function turntableOf(v: WorkshopVersion): { src: string; poster?: string } | undefined {
  const f = v.items?.find((i) => i.key === 'turntable')?.files[0];
  return f && { src: `v${v.v}/review/${f.file}`, ...(f.poster ? { poster: `v${v.v}/review/${f.poster}` } : {}) };
}

/** The addresses of a version's turntable: the video, and the still that stands there before it is seen, as wide as a thumbnail gets. */
export function turntableUrls(id: string, v: WorkshopVersion): { src: string; poster?: string } | undefined {
  const clip = turntableOf(v);
  return clip && { src: modelFileUrl(id, clip.src, undefined, v.files), ...(clip.poster ? { poster: modelFileUrl(id, clip.poster, 960, v.files) } : {}) };
}

const EVERY_MS = 5000;
/** Since when a read fails, and what the server said when it did answer. */
export interface Lost { since: string; said?: string }
/** A Workshop read, made again every few seconds while the page is in view (a version lands from the Modeler's side), and
 *  at once by `again`. The same answer draws nothing. `lost`: since when it could not be read, and what the server
 *  said if it did answer, while something older shows. */
export function useFresh<T>(url: string | undefined): { data?: T; error?: string; lost?: Lost; again: () => void } {
  const [n, setN] = useState(0);
  useEffect(() => {
    const look = () => { if (document.visibilityState === 'visible') setN((x) => x + 1); };
    const t = setInterval(look, EVERY_MS);
    document.addEventListener('visibilitychange', look);
    return () => { clearInterval(t); document.removeEventListener('visibilitychange', look); };
  }, []);
  const { data, error } = useJson<T>(url, String(n));
  const again = useCallback(() => { if (url) forgetGet(url); setN((x) => x + 1); }, [url]);
  // the time it went quiet, kept until it answers again
  const [since, setSince] = useState<string>();
  if (error && data && !since) setSince(new Date().toTimeString().slice(0, 5));
  if (!error && since) setSince(undefined);
  return { data, error, again, ...(error && data && since ? { lost: { since, ...(error === NO_ANSWER ? {} : { said: error }) } } : {}) };
}

/** What shows is from before a read that failed: the server is away, or it answered that it cannot. */
export function LostLine({ lost }: { lost?: Lost }) {
  if (!lost) return null;
  return (
    <p role="alert" data-lost="" className="m-0 flex items-baseline gap-2 rounded-[9px] border border-warn/60 px-4 py-3 text-[13px] leading-normal">
      <ToneDot tone="warn" />
      <span>{lost.said ? `This could not be read again since ${lost.since}: ${lost.said.replace(/\.$/, '')}. What you see may be old.` : `The app’s server has not answered since ${lost.since}. What you see may be old, and buttons will not work until it is back.`}</span>
    </p>
  );
}

/** Scrolls something of a Workshop page into view, as little as it takes, clear of the bar at the foot (which is drawn over the
 *  page) and of the header; and puts the keyboard there when asked. `top`: to the top of the page, for a place that is gone to. */
export function bringIntoView(el: HTMLElement | null | undefined, focus = false, top = false): void {
  if (!el) return;
  const bar = document.querySelector<HTMLElement>('[data-decide]');
  if (!bar?.contains(el)) {
    // on a phone the page also runs on behind the message box, which its padding makes room for
    const page = el.closest('main');
    const under = page ? Math.max(bar ? page.getBoundingClientRect().bottom - bar.getBoundingClientRect().top : 0, Number.parseFloat(getComputedStyle(page).paddingBottom) || 0) : 0;
    el.style.scrollMarginBottom = `${Math.round(under) + 16}px`;
    // the desktop's header stays at the top of the page; on a phone that one is not drawn, and the other scrolls away
    const over = Math.max(0, ...[...(page?.querySelectorAll('header') ?? [])].filter((h) => getComputedStyle(h).position === 'sticky').map((h) => h.offsetHeight));
    el.style.scrollMarginTop = `${over + 16}px`;
    const tall = el.offsetHeight > window.innerHeight * 0.6;
    el.scrollIntoView({ block: tall || top ? 'start' : 'nearest', behavior: matchMedia('(prefers-reduced-motion: reduce)').matches ? 'auto' : 'smooth' });
  }
  if (focus) el.focus({ preventScroll: true });
}

/** A second question in the place of the button that asked for it: the keyboard goes to its safe answer, Escape is that
 *  answer, and on the way out the keyboard goes back to the button (`back`, found again by its mark). */
export function Question({ label, back, onNo, children, className, ...rest }: { label: string; back: string; onNo: () => void; children: React.ReactNode; className?: string } & Record<`data-${string}`, string | number>) {
  const box = useRef<HTMLDivElement>(null);
  useEffect(() => {
    bringIntoView(box.current);
    box.current?.querySelector<HTMLElement>('[data-no]')?.focus({ preventScroll: true });
    return () => { requestAnimationFrame(() => { if (!document.activeElement || document.activeElement === document.body) (document.querySelector<HTMLElement>(`[data-ask="${back}"]`) ?? document.querySelector<HTMLElement>('[data-decide]'))?.focus({ preventScroll: true }); }); };
  }, [back]);
  return (
    <div ref={box} role="alertdialog" aria-label={label} onKeyDown={(e) => { if (e.key === 'Escape') { e.stopPropagation(); onNo(); } }} className={cn('flex flex-wrap items-center gap-x-3 gap-y-2', className)} {...rest}>{children}</div>
  );
}

/** " at 22:54", with its day when that was not today. */
export function whenAt(at?: string): string {
  if (!at) return '';
  const d = new Date(at);
  return ` at ${d.toTimeString().slice(0, 5)}${d.toDateString() === new Date().toDateString() ? '' : `, ${fmtDate(at)}`}`;
}

export interface Pressed { view?: WorkshopView; untold?: string; deleted?: boolean; error?: string }
/** A press of one of the Workshop's buttons. `tells`: the ones that message Alma, so her column says "Sending" at once. */
export async function press<T extends object = Pressed>(url: string, body: object = {}, tells = false, method: 'POST' | 'PUT' = 'POST'): Promise<T & { error?: string }> {
  const init = { method, headers: { 'content-type': 'application/json' }, body: JSON.stringify(body) };
  try {
    const r = await (tells ? almaFetch('library', url, init) : fetch(url, init));
    const j = (await r.json().catch(() => ({}))) as T & { error?: string };
    return r.ok ? j : { ...({} as T), error: j.error ?? `It did not work (${r.status})` };
  } catch {
    return { ...({} as T), error: NO_ANSWER };
  }
}

/** The same for a yes or a no to a price, whose line at the top of the page has a button of its own. */
export const untoldJobWords = (why: string, yes: boolean): string => (yes
  ? `Your yes is saved, but Alma did not get the message (${why}). Nothing is made or paid until she does: press “Tell Alma again” below.`
  : `Your no is saved and nothing was paid, but Alma did not get the message (${why}). Tell her in the thread what you want instead.`);
/** Alma did not get a message a button sent: what was done holds, and how to go on. */
export const untoldWords = (why: string): string => `It is saved, but Alma did not get the message (${why}). Press “Ask Alma to go on” on the model’s page to send it again.`;
