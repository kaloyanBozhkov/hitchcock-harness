'use client';
// A talk's page: read from the app, changed by its presses, and recorded into (recorder.ts hands the sound out in pieces, sending.ts
// brings them to the Mac). The talk's files on the Mac are the truth (/api/talks); the page keeps only sound that is not there yet, also
// for the next page when this one is closed (kept.ts).
// - Every press carries the `rev` it saw, one at a time and in order. An older page is refused, and looks again.
// - Read again when the page comes back into view, and every few seconds while there is something to wait for.
import { useCallback, useEffect, useMemo, useRef, useState, useSyncExternalStore } from 'react';
import { PART_SECONDS, type Coming, type Language, type TalkActs, type TalkView } from '@/lib/talk';
import { newPendingId } from '@/components/lib/uploads';
import { freeSound, hush } from '@/components/media/Sound';
import type { Keeping, Take } from '@/components/record/recorder';
import { useRecorder } from '@/components/record/useRecorder';
import { AWAY, fetchJson, post, roadTo } from './road';
import { createKept, leftTalks } from './kept';
import { createSending, type Sender, type Sending } from './sending';
import { lock, shelf } from './shelf';

const AWAY_MS = 4000;
const BUSY_MS = 1500;
/** Safari gives sound alone about every 10 s, whatever is asked. */
const PIECE_MS = 5000;

const NONE: readonly Sending[] = [];
const baseOf = (slug: string): string => `/api/talks/${encodeURIComponent(slug)}`;
/** One for a talk, for as long as the app is open in this tab: what is on its way goes on when the owner looks at another page. */
const senders = new Map<string, Sender>();
function senderOf(slug: string): Sender {
  const s = senders.get(slug) ?? createSending(roadTo(baseOf(slug)), { make: (b) => URL.createObjectURL(b), letGo: freeSound }, createKept(slug, shelf, lock));
  senders.set(slug, s);
  return s;
}

/** What closed pages left of any talk goes up, without that talk being opened. `landed`: some of it is on the Mac now. Returns what stops telling. */
export function sendLeft(landed: () => void): () => void {
  let live = true;
  const offs: (() => void)[] = [];
  void leftTalks(shelf).then((slugs) => { if (live) offs.push(...slugs.map((s) => senderOf(s).onLanded(landed))); }).catch(() => undefined);
  return () => { live = false; offs.forEach((f) => f()); };
}

type Said = { ok: true; view: TalkView } | { ok: false; away?: true; stale?: true; error: string };
async function said(a: ReturnType<typeof fetchJson<TalkView & { stale?: true }>>): Promise<Said> {
  const { status, data } = await a;
  if (status >= 200 && status < 300 && data?.parts) return { ok: true, view: data };
  if (status === 0 || (status >= 502 && status <= 504)) return { ok: false, away: true, error: AWAY };
  return { ok: false, error: data?.error ?? 'Your Mac did not take it.', ...(data?.stale ? { stale: true as const } : {}) };
}

/** What the owner recorded last on this page, and how it ended. `part`: that one again. */
export interface Last { take: string; seconds: number; how: 'stop' | 'full' | 'cut'; part?: string }

export function useTalk(slug: string) {
  const base = baseOf(slug);
  const [sender] = useState(() => senderOf(slug));
  const sending = useSyncExternalStore(sender.subscribe, sender.get, () => NONE);
  const [view, setView] = useState<TalkView>();
  const [error, setError] = useState<string>();
  const [away, setAway] = useState(false);
  const [notice, setNotice] = useState<string>();
  const [last, setLast] = useState<Last>();
  /** The part that is recorded again now. */
  const [again, setAgain] = useState<string>();
  const seen = useRef<TalkView>(undefined);
  /** Answers that changed something so far: one that was asked for before the last of them may be older, and is let go. */
  const changes = useRef(0);
  const queue = useRef<Promise<unknown>>(Promise.resolve());

  const show = useCallback((v: TalkView) => { seen.current = v; setView(v); setError(undefined); setAway(false); }, []);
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
  const waits = away || others.length > 0 || view?.room === false;
  useEffect(() => {
    if (!waits && !writing) return;
    const t = setInterval(() => { if (document.visibilityState === 'visible') void read(); }, writing && !away ? BUSY_MS : AWAY_MS);
    return () => clearInterval(t);
  }, [away, waits, writing, read]);

  /** A press of a button: a second tap before the first is answered is the same press. */
  const pressing = useRef(false);
  const press = useCallback(async (act: string, body: object) => {
    if (pressing.current) return;
    pressing.current = true;
    setNotice(undefined);
    const mine = queue.current.then(async () => {
      const at = changes.current;
      const a = await said(post(`${base}/${act}`, { ...body, rev: seen.current?.rev }));
      if (a.ok) changed(a.view, at);
      else { setNotice(a.error); if (a.stale || a.away) await read(); }
    });
    queue.current = mine;
    await mine;
    pressing.current = false;
  }, [base, changed, read]);

  /** What each recording is for, from the tap on. */
  const asked = useRef(new Map<string, { language: Language; part?: string }>());
  const keeping = useMemo((): Keeping => ({
    longest: PART_SECONDS, every: PIECE_MS,
    onBegin: (take, ext) => sender.begin({ take, ext, language: 'en', ...asked.current.get(take) }),
    onPiece: (p) => sender.piece(p.line, p.blob, p.upTo, p.at),
    onNothing: sender.drop,
  }), [sender]);
  const onTake = useCallback(({ line: take, blob, seconds, how = 'stop' }: Take) => {
    sender.end(take, { how, seconds, blob });
    setLast({ take, seconds, how, part: asked.current.get(take)?.part });
  }, [sender]);
  const { recorder, state: mic } = useRecorder(onTake, keeping);

  const record = useCallback((part?: string) => {
    const take = newPendingId();
    asked.current.set(take, { language: seen.current?.parts.find((p) => p.part === part)?.language ?? seen.current?.language ?? 'en', ...(part ? { part } : {}) });
    setLast(undefined);
    setNotice(undefined);
    setAgain(part);
    hush();
    void recorder.start(take);
  }, [recorder]);

  return useMemo(() => {
    const act = <A extends keyof TalkActs>(name: A, body: Omit<TalkActs[A], 'rev'>) => press(name, body);
    return {
      view, error, notice, sending, others, last, again, recorder, mic, record, act,
      /** What came of a recording that nobody records any more. */
      keepWhatCame: (c: Coming) => press('end', { take: c.take, bytes: c.bytes, how: 'cut' }),
      tryAgain: sender.again,
      remove: sender.remove,
    };
  }, [view, error, notice, sending, others, last, again, recorder, mic, record, press, sender]);
}
export type TalkStore = ReturnType<typeof useTalk>;
