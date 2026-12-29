'use client';
// A talk's page: read from the app, changed by its presses, and recorded into (recorder.ts hands the sound out in pieces, sending.ts
// brings them to the Mac). The talk's files on the Mac are the truth (/api/talks); the page keeps only sound that is not there yet.
// - Every press carries the `rev` it saw, one at a time and in order. An older page is refused, and looks again.
// - Read again when the page comes back into view, and every few seconds while there is something to wait for.
import { useCallback, useEffect, useMemo, useRef, useState, useSyncExternalStore } from 'react';
import { PART_SECONDS, type Coming, type Language, type TalkActs, type TalkView } from '@/lib/talk';
import { newPendingId } from '@/components/lib/uploads';
import { freeSound, hush } from '@/components/media/Sound';
import type { Keeping, Take } from '@/components/record/recorder';
import { useRecorder } from '@/components/record/useRecorder';
import { AWAY, fetchJson, post, roadTo } from './road';
import { createSending, type Sender, type Sending } from './sending';

const AWAY_MS = 4000;
const BUSY_MS = 1500;
/** Safari gives sound alone about every 10 s, whatever is asked. */
const PIECE_MS = 5000;

const NONE: readonly Sending[] = [];
let unsent: ReadonlyMap<string, readonly Sending[]> = new Map();
const watching = new Set<() => void>();
/** One for a talk, for as long as the app is open in this tab: what is on its way goes on when the owner looks at another page. */
const senders = new Map<string, Sender>();
function senderOf(slug: string, base: string): Sender {
  const had = senders.get(slug);
  if (had) return had;
  const s = createSending(roadTo(base), freeSound);
  senders.set(slug, s);
  s.subscribe(() => { unsent = new Map([...senders].map(([k, x]) => [k, x.get()] as const).filter(([, x]) => x.length)); watching.forEach((f) => f()); });
  return s;
}
const watch = (f: () => void) => { watching.add(f); return () => { watching.delete(f); }; };
const NOTHING: typeof unsent = new Map();
/** What is not on the Mac yet, by talk: of every talk that this tab recorded in. */
export const useUnsent = (): typeof unsent => useSyncExternalStore(watch, () => unsent, () => NOTHING);

/** The browser asks before the tab goes, while `open`. */
export function useAsksBeforeClosing(open: boolean): void {
  const warn = useRef(open);
  useEffect(() => { warn.current = open; }, [open]);
  useEffect(() => {
    const h = (e: BeforeUnloadEvent) => { if (warn.current) e.preventDefault(); };
    window.addEventListener('beforeunload', h);
    return () => window.removeEventListener('beforeunload', h);
  }, []);
}

type Said = { ok: true; view: TalkView } | { ok: false; away?: true; stale?: true; saved?: true; error: string };
async function said(a: ReturnType<typeof fetchJson<TalkView & { stale?: true; saved?: true }>>): Promise<Said> {
  const { status, data } = await a;
  if (status >= 200 && status < 300 && data?.parts) return { ok: true, view: data };
  if (status === 0 || (status >= 502 && status <= 504)) return { ok: false, away: true, error: AWAY };
  return { ok: false, error: data?.error ?? 'Your Mac did not take it.', ...(data?.stale ? { stale: true as const } : {}), ...(data?.saved ? { saved: true as const } : {}) };
}

/** What counted when a part was to be recorded again. */
interface Old { part: string; n: number; id: string; seconds: number }
/** What the owner recorded last on this page, and how it ended. `old`: it is that part again. `never`: they called it off. `ask`: it is so
 *  much shorter than the old one that they are asked which one counts; until then the old one does. */
export interface Last { take: string; seconds: number; how: 'stop' | 'full' | 'cut'; old?: Old; never?: true; ask?: true }
/** A new recording under this share of the old one's length does not take its place unasked. */
const SHORT = 1 / 3;

export function useTalk(slug: string) {
  const base = `/api/talks/${encodeURIComponent(slug)}`;
  const [sender] = useState(() => senderOf(slug, base));
  const sending = useSyncExternalStore(sender.subscribe, sender.get, () => NONE);
  const [view, setView] = useState<TalkView>();
  const [error, setError] = useState<string>();
  const [away, setAway] = useState(false);
  const [notice, setNotice] = useState<string>();
  const [last, setLast] = useState<Last>();
  /** The part that is recorded again now. */
  const [againId, setAgain] = useState<string>();
  const seen = useRef<TalkView>(undefined);
  /** Answers that changed something so far: one that was asked for before the last of them may be older, and is let go. */
  const changes = useRef(0);
  const queue = useRef<Promise<unknown>>(Promise.resolve());

  /** What was said last is that the text comes later: it is taken back when it is there. */
  const later = useRef(false);

  const show = useCallback((v: TalkView) => {
    seen.current = v; setView(v); setError(undefined); setAway(false);
    if (later.current && !v.behind) { later.current = false; setNotice(undefined); }
  }, []);
  const read = useCallback(async () => {
    const at = changes.current;
    const a = await said(fetchJson(base));
    if (at !== changes.current) return;
    if (a.ok) show(a.view);
    else { setError(a.error); setAway(!!a.away); }
  }, [base, show]);
  /** The talk as an answer has it that changed something; `at`: the changes when it was asked for. */
  const changed = useCallback((v: TalkView, at: number) => { const alone = at === changes.current && v.rev >= (seen.current?.rev ?? 0); changes.current++; if (alone) show(v); else void read(); }, [read, show]);

  useEffect(() => {
    const look = () => { if (document.visibilityState === 'visible') { sender.nudge(); void read(); } };
    look();
    document.addEventListener('visibilitychange', look);
    window.addEventListener('online', look);
    // two that land one after the other come in their order; a press that crosses one is read again
    const off = sender.onLanded((v) => changed(v, changes.current));
    return () => { document.removeEventListener('visibilitychange', look); window.removeEventListener('online', look); off(); };
  }, [changed, read, sender]);

  /** On their way, and not from this page: another tab records, or this page was closed in the middle. */
  const others = useMemo(() => view?.coming.filter((c) => !sending.some((s) => s.take === c.take)) ?? [], [view, sending]);
  const writing = !!view?.parts.some((p) => p.state === 'waits' || p.state === 'writing');
  // after "I'm done" as well: another tab may still record, and then it isn't all there (say.ts doneWords)
  const waits = away || others.length > 0 || view?.room === false || !!view?.done || !!view?.behind;
  useEffect(() => {
    if (!waits && !writing) return;
    const t = setInterval(() => { if (document.visibilityState === 'visible') void read(); }, writing && !away ? BUSY_MS : AWAY_MS);
    return () => clearInterval(t);
  }, [away, waits, writing, read]);

  /** One change, after those before it; false when it was not made. */
  const change = useCallback((act: string, body: object): Promise<boolean> => {
    const mine = queue.current.then(async () => {
      const at = changes.current;
      const a = await said(post(`${base}/${act}`, { ...body, rev: seen.current?.rev }));
      if (a.ok) changed(a.view, at);
      else { setNotice(a.error); later.current = !!a.saved; if (a.stale || a.away || a.saved) await read(); }
      return a.ok;
    });
    queue.current = mine;
    return mine;
  }, [base, changed, read]);
  /** A press of a button: a second tap on it before the first is answered is the same press. Another button's has its turn after it. */
  const pressing = useRef(new Set<string>());
  const press = useCallback(async (act: string, body: object) => {
    const same = `${act} ${JSON.stringify(body)}`;
    if (pressing.current.has(same)) return;
    pressing.current.add(same);
    setNotice(undefined);
    await change(act, body);
    pressing.current.delete(same);
  }, [change]);

  /** What each recording is for, from the tap on. */
  const asked = useRef(new Map<string, { language: Language; old?: Old; /** Called off: the old one is to count, however long the new one is. */ never?: true; /** That is so. */ settled?: true }>());
  const keeping = useMemo((): Keeping => ({
    longest: PART_SECONDS, every: PIECE_MS,
    onBegin: (take, ext) => { const { language = 'en', old } = asked.current.get(take) ?? {}; sender.begin({ take, ext, language, ...(old ? { part: old.part } : {}) }); },
    onPiece: (p) => sender.piece(p.line, p.blob, p.upTo),
    onNothing: sender.drop,
    onLast: sender.last,
  }), [sender]);
  const onTake = useCallback(({ line: take, blob, seconds, how = 'stop' }: Take) => {
    const { old, never } = asked.current.get(take) ?? {};
    const ask = !never && how === 'stop' && !!old && seconds < old.seconds * SHORT;
    // `cut` leaves the old one counting on the Mac, also when this page is gone before the owner has answered
    sender.end(take, { how: never || ask ? 'cut' : how, seconds, url: URL.createObjectURL(blob) });
    setLast({ take, seconds, how, old, ...(never ? { never } : {}), ...(ask ? { ask } : {}) });
  }, [sender]);
  const { recorder, state: mic } = useRecorder(onTake, keeping);

  // one that was called off and is longer than the old one took its place on the Mac: it is given back
  useEffect(() => {
    for (const p of view?.parts ?? []) {
      // once: the owner may still want the new one
      for (const o of p.others ?? []) { const b = asked.current.get(o.take); if (b?.never) b.settled = true; }
      const a = asked.current.get(p.take);
      if (!a?.never || a.settled || !a.old) continue;
      a.settled = true;
      void change('use', { part: p.part, id: a.old.id }).then((ok) => { if (!ok) a.settled = undefined; });
    }
  }, [view, change]);

  const record = useCallback((part?: string) => {
    const take = newPendingId();
    const was = seen.current?.parts.find((p) => p.part === part);
    asked.current.set(take, { language: was?.language ?? seen.current?.language ?? 'en', ...(was ? { old: { part: was.part, n: was.n, id: was.id, seconds: was.seconds } } : {}) });
    setLast(undefined);
    setNotice(undefined);
    setAgain(part);
    hush();
    void recorder.start(take);
  }, [recorder]);

  /** Record again was not meant, or not now. */
  const neverMind = useCallback(() => {
    const { phase, line } = recorder.get();
    const a = line === undefined ? undefined : asked.current.get(line);
    if (phase === 'asking') { recorder.leave(); return; }
    if (phase !== 'recording' || !a) return;
    a.never = true;
    recorder.stop();
  }, [recorder]);
  /** The answer to `ask`: the new one counts (its id), or the old one goes on. */
  const choose = useCallback((id?: string) => {
    setLast((l) => l && { ...l, ask: undefined });
    if (id && last?.old) void press('use', { part: last.old.part, id });
  }, [last, press]);

  const again = view?.parts.find((p) => p.part === againId);
  return useMemo(() => {
    const act = <A extends keyof TalkActs>(name: A, body: Omit<TalkActs[A], 'rev'>) => press(name, body);
    return {
      view, error, notice, sending, others, last, again, recorder, mic, record, neverMind, choose, act,
      /** What came of a recording that nobody records any more. */
      keepWhatCame: (c: Coming) => press('end', { take: c.take, bytes: c.bytes, how: 'cut' }),
      tryAgain: sender.again,
      remove: sender.remove,
    };
  }, [view, error, notice, sending, others, last, again, recorder, mic, record, neverMind, choose, press, sender]);
}
export type TalkStore = ReturnType<typeof useTalk>;
