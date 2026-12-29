'use client';
// Where a talk begins (/talk), and the earlier ones. It can stay on the phone's home screen.
import Link from 'next/link';
import { useRouter } from 'next/navigation';
import { useCallback, useEffect, useId, useState } from 'react';
import type { TalkCard, TalkList, TalkView } from '@/lib/talk';
import { Btn, Card } from '@/components/shell/atoms';
import { clock, Note, plural } from '@/components/record/parts';
import { AWAY, fetchJson, post } from './road';
import { unsentWords } from './say';
import { Stray } from './Stray';
import { sendLeft, useAsksBeforeClosing, useUnsent } from './useTalk';

const AGAIN_MS = 4000;
const STATE: Record<TalkCard['state'], string> = { open: 'not done yet', done: 'done', complete: 'written down' };
const day = (at: string): string => { const d = new Date(at); return Number.isNaN(d.getTime()) ? '' : d.toLocaleDateString('en-GB', { day: 'numeric', month: 'short', year: 'numeric' }); };

export function TalkStart() {
  const router = useRouter();
  const [list, setList] = useState<TalkList>();
  const [error, setError] = useState<string>();
  /** Why no talk was started. */
  const [failed, setFailed] = useState<string>();
  const [title, setTitle] = useState('');
  const [starting, setStarting] = useState(false);
  const field = useId();
  const unsent = useUnsent();
  useAsksBeforeClosing([...unsent.values()].flat().some((s) => s.loose));

  const read = useCallback(async () => {
    const { status, data } = await fetchJson<TalkList>('/api/talks');
    if (status === 200 && data?.talks) { setList(data); setError(undefined); } else setError(data?.error ?? AWAY);
  }, []);
  useEffect(() => {
    const look = () => { if (document.visibilityState === 'visible') void read(); };
    look();
    document.addEventListener('visibilitychange', look);
    return () => document.removeEventListener('visibilitychange', look);
  }, [read, unsent.size]);
  // the Mac may be back
  useEffect(() => {
    if (!error) return;
    const t = setInterval(() => { if (document.visibilityState === 'visible') void read(); }, AGAIN_MS);
    return () => clearInterval(t);
  }, [error, read]);

  useEffect(() => {
    const look = () => { if (document.visibilityState === 'visible') sendLeft(); };
    look();
    document.addEventListener('visibilitychange', look);
    const t = setInterval(look, AGAIN_MS);
    return () => { clearInterval(t); document.removeEventListener('visibilitychange', look); };
  }, []);

  const start = async (e: React.FormEvent) => {
    e.preventDefault();
    if (starting) return;
    setStarting(true);
    setFailed(undefined);
    const about = title.trim();
    const { data } = await post<TalkView>('/api/talks', about ? { title: about } : {});
    if (data?.slug) { setTitle(''); router.push(`/talk/${data.slug}`); } else setFailed(data?.error ?? AWAY);
    setStarting(false);
  };

  // a talk with sound that is only here is named also when the Mac can't say which talks there are
  const rows: (Pick<TalkCard, 'slug' | 'title'> & Partial<TalkCard>)[] = [...[...unsent].filter(([s, x]) => !list?.talks.some((t) => t.slug === s) && x.some((y) => y.trouble !== 'gone')).map(([slug]) => ({ slug, title: 'The talk you just recorded' })), ...(list?.talks ?? [])];
  return (
    <main className="mx-auto flex min-h-dvh w-full max-w-[480px] flex-col gap-6 px-4 pb-8 pt-[max(24px,env(safe-area-inset-top))]">
      <header className="flex flex-col gap-1.5">
        <h1 className="m-0 text-[28px] font-semibold leading-tight tracking-[-0.02em]">Talk first</h1>
        <p className="m-0 text-[17px] leading-normal text-sub">Tell it the way you’d tell a friend. The pictures come later.</p>
      </header>
      <form onSubmit={(e) => void start(e)} className="flex flex-col gap-3">
        <label htmlFor={field} className="text-[15px] leading-normal text-ink-3">What is it about? <span className="text-sub">(you can leave it empty)</span></label>
        <input id={field} value={title} maxLength={80} autoComplete="off" enterKeyHint="go" onChange={(e) => setTitle(e.target.value)}
          className="min-h-12 w-full rounded-[9px] border border-edge-strong bg-well px-3 text-[17px] text-ink" />
        {(failed ?? error) && <Note alert>{failed ?? error}</Note>}
        {list?.room === false && <Note alert>Your Mac has no room for a recording. Free some space first.</Note>}
        <Btn type="submit" primary disabled={starting} className="h-auto min-h-16 w-full justify-center rounded-full text-[20px] font-semibold">Start a talk</Btn>
      </form>
      {[...unsent].map(([slug, sending]) => <Stray key={slug} slug={slug} sending={sending} />)}
      {rows.length > 0 && (
        <section aria-labelledby={`${field}-earlier`} className="flex flex-col gap-2">
          <h2 id={`${field}-earlier`} className="m-0 text-[15px] font-medium text-sub">Earlier talks</h2>
          <Card as="div">
            <ul role="list" className="m-0 list-none p-0">
              {rows.map((t) => (
                <li key={t.slug} className="border-b border-line last:border-b-0">
                  <Link href={`/talk/${t.slug}`} className="flex min-h-11 flex-col gap-0.5 px-4 py-3 hover:bg-raised">
                    <span className="text-[17px] font-medium leading-snug [overflow-wrap:anywhere]">{t.title}</span>
                    <span className="text-[13px] leading-normal text-sub">{[t.at && day(t.at), t.parts ? `${plural(t.parts, 'part')}, ${clock(t.seconds ?? 0)}` : unsent.has(t.slug) ? '' : 'nothing recorded yet', t.state && STATE[t.state]].filter(Boolean).join(' · ')}</span>
                    {unsent.has(t.slug) && <span className="text-[13px] leading-normal text-warn">{unsentWords(unsent.get(t.slug)!)}</span>}
                  </Link>
                </li>
              ))}
            </ul>
          </Card>
        </section>
      )}
    </main>
  );
}
