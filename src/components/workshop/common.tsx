'use client';
// Pieces shared by the Workshop's list and a model's page: the status word, the checks in one line, the file route's
// address, a read that stays fresh while Alma works, and a press of one of its buttons.
import { useCallback, useEffect, useState } from 'react';
import { almaFetch } from '@/components/data/almaOutbox';
import { forgetGet } from '@/components/lib/sharedGet';
import { useJson } from '@/components/pages/postCommon';
import { Dot } from '@/components/shell/atoms';
import type { ModelStatus } from '@/server/library/models';
import type { WorkshopView } from '@/server/workshop/view';
import type { Tone, Verdict } from '@/lib/workshop';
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

/** The address of a file of a model (`w`: a WebP thumbnail that wide). */
export function modelFileUrl(id: string, file: string, w?: number): string {
  const q = new URLSearchParams({ f: file });
  if (w) q.set('w', String(w));
  return `/api/workshop/${encodeURIComponent(id)}/file?${q.toString()}`;
}

const EVERY_MS = 5000;
/** A Workshop read, made again every few seconds while the page is in view (a version lands from the Modeler's side), and
 *  at once by `again`. The same answer draws nothing. */
export function useFresh<T>(url: string | undefined): { data?: T; error?: string; again: () => void } {
  const [n, setN] = useState(0);
  useEffect(() => {
    const look = () => { if (document.visibilityState === 'visible') setN((x) => x + 1); };
    const t = setInterval(look, EVERY_MS);
    document.addEventListener('visibilitychange', look);
    return () => { clearInterval(t); document.removeEventListener('visibilitychange', look); };
  }, []);
  const { data, error } = useJson<T>(url, String(n));
  const again = useCallback(() => { if (url) forgetGet(url); setN((x) => x + 1); }, [url]);
  return { data, error, again };
}

export interface Pressed { view?: WorkshopView; untold?: string; deleted?: boolean; error?: string }
/** A press of one of the Workshop's buttons. `tells`: the ones that message Alma, so her column says "Sending" at once. */
export async function press(url: string, body: object = {}, tells = false): Promise<Pressed> {
  const init = { method: 'POST', headers: { 'content-type': 'application/json' }, body: JSON.stringify(body) };
  try {
    const r = await (tells ? almaFetch('library', url, init) : fetch(url, init));
    const j = (await r.json().catch(() => ({}))) as Pressed;
    return r.ok ? j : { error: j.error ?? `It did not work (${r.status})` };
  } catch {
    return { error: 'The harness server is not answering' };
  }
}

/** Alma did not get a message a button sent: what was done holds, and how to go on. */
export const untoldWords = (why: string): string => `It is saved, but Alma did not get the message (${why}). Press “Ask Alma to go on” on the model’s page to send it again.`;
