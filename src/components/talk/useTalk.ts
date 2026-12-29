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
import type { Hole, Keeping, Take } from '@/components/record/recorder';
import { useRecorder } from '@/components/record/useRecorder';
import { goesOnAlone, learn } from './dark';
import { AWAY, fetchJson, post, roadTo } from './road';
import { kindOf, piecesOf } from './picked';
import { createKept, leftTalks, type Kept, type Wish } from './kept';
import { createSending, type Sender, type Sending } from './sending';
import { lock, shelf } from './shelf';

const AWAY_MS = 4000;
const BUSY_MS = 1500;
/** Safari gives sound alone about every 10 s, whatever is asked. */
const PIECE_MS = 5000;

const NONE: readonly Sending[] = [];
const baseOf = (slug: string): string => `/api/talks/${encodeURIComponent(slug)}`;
let unsent: ReadonlyMap<string, readonly Sending[]> = new Map();
const watching = new Set<() => void>();
/** One for a talk, for as long as the app is open in this tab: what is on its way goes on when the owner looks at another page. */
const senders = new Map<string, Sender & { kept: Kept }>();
function senderOf(slug: string): Sender & { kept: Kept } {
  const had = senders.get(slug);
  if (had) return had;
  const kept = createKept(slug, shelf, lock);
  const s = { ...createSending(roadTo(baseOf(slug)), { make: (b) => URL.createObjectURL(b), letGo: freeSound }, kept), kept };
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

/** What closed pages left of any talk goes up, without that talk being opened. */
export function sendLeft(): void {
  void leftTalks(shelf).then((slugs) => slugs.forEach((slug) => void senderOf(slug).look())).catch(() => undefined);
}

/** The sound of a talk that is not there any more goes into a new one; its slug, or why not. */
export async function intoNewTalk(slug: string): Promise<{ slug: string } | { error: string }> {
  const { data } = await post<TalkView>('/api/talks', {});
  if (!data?.slug) return { error: data?.error ?? AWAY };
  const [from, to] = [senderOf(slug), senderOf(data.slug)];
  for (const { take, trouble } of from.get()) {
    const all = trouble === 'gone' ? from.whole(take) : undefined;
    if (!all) continue;
    // there first, and only then away from here
    await to.bring({ take: newPendingId(), ...all });
    from.remove(take);
  }
  return { slug: data.slug };
}
export const removeSound = (slug: string, take: string): void => senderOf(slug).remove(take);

type Said = { ok: true; view: TalkView } | { ok: false; away?: true; stale?: true; saved?: true; error: string };
async function said(a: ReturnType<typeof fetchJson<TalkView & { stale?: true; saved?: true }>>): Promise<Said> {
  const { status, data } = await a;
  if (status >= 200 && status < 300 && data?.parts) return { ok: true, view: data };
  if (status === 0 || (status >= 502 && status <= 504)) return { ok: false, away: true, error: AWAY };
  return { ok: false, error: data?.error ?? 'Your Mac did not take it.', ...(data?.stale ? { stale: true as const } : {}), ...(data?.saved ? { saved: true as const } : {}) };
}

/** How long a file is, as the browser says it at once; 0 when it can't: the Mac counts. */
const LENGTH_MS = 3000;
const lengthOf = (file: Blob): Promise<number> => new Promise((done) => {
  const url = URL.createObjectURL(file);
  const sound = new Audio();
  const over = (seconds: number) => { clearTimeout(late); sound.removeAttribute('src'); URL.revokeObjectURL(url); done(Number.isFinite(seconds) ? seconds : 0); };
  const late = setTimeout(() => over(0), LENGTH_MS);
  sound.preload = 'metadata';
  sound.onloadedmetadata = () => over(sound.duration);
  sound.onerror = () => over(0);
  sound.src = url;
});

/** What counted when a part was to be recorded again. */
interface Old { part: string; n: number; id: string; seconds: number }
/** What the owner recorded last on this page, and how it ended. `old`: it is that part again. `never`: they called it off. `ask`: it is so
 *  much shorter than the old one that they are asked which one counts; until then the old one does. */
export interface Last { take: string; seconds: number; how: 'stop' | 'full' | 'cut'; /** The phone kept the microphone for so many seconds, and the recording did not go on by itself. */ away?: number; holes?: readonly Hole[]; old?: Old; never?: true; ask?: true; /** Made elsewhere: how long it is the Mac knows, and the browser guesses. */ file?: true }
/** The microphone was taken away at second `at` of a part, at this moment, for so many seconds. */
export interface Gap { at: number; since: number; seconds: number }
const AGAIN_MS = 500;
/** A new recording under this share of the old one's length does not take its place unasked. */
const SHORT = 1 / 3;

export function useTalk(slug: string) {
  const base = baseOf(slug);
  const [sender] = useState(() => senderOf(slug));
  const sending = useSyncExternalStore(sender.subscribe, sender.get, () => NONE);
  /** Recordings of this talk in other tabs of this phone; undefined until that is known. */
  const elsewhere = useSyncExternalStore(sender.subscribe, sender.elsewhere, () => undefined);
  const [view, setView] = useState<TalkView>();
  const [error, setError] = useState<string>();
  const [away, setAway] = useState(false);
  const [notice, setNotice] = useState<string>();
  const [last, setLast] = useState<Last>();
  /** The microphone was taken away, and the talk is to go on by itself. */
  const [lost, setLost] = useState<Omit<Gap, 'seconds'>>();
  /** …and it did, after so long: what runs now is a new part. */
  const [gap, setGap] = useState<Gap>();
  /** So often it began without a tap since the last one. */
  const starts = useRef(0);
  /** The part that is recorded again now. */
  const [againId, setAgain] = useState<string>();
  /** The new recording that is to count, until the Mac has heard of it. */
  const [wish, setWish] = useState<Wish & { loose?: true }>();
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
    const look = () => { if (document.visibilityState === 'visible') { sender.nudge(); void sender.look(); void read(); } };
    look();
    // another tab may have been closed with something in it, or have begun something
    const t = setInterval(() => { if (document.visibilityState === 'visible') void sender.look(); }, AWAY_MS);
    document.addEventListener('visibilitychange', look);
    window.addEventListener('online', look);
    // two that land one after the other come in their order; a press that crosses one is read again
    const off = sender.onLanded((v) => changed(v, changes.current));
    return () => { clearInterval(t); document.removeEventListener('visibilitychange', look); window.removeEventListener('online', look); off(); };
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

  /** One change, after those before it. */
  const change = useCallback((act: string, body: object): Promise<Said> => {
    const mine = queue.current.then(async () => {
      const at = changes.current;
      const a = await said(post(`${base}/${act}`, { ...body, rev: seen.current?.rev }));
      if (a.ok) changed(a.view, at);
      else if (a.stale || a.away || a.saved) await read();
      return a;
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
    const a = await change(act, body);
    pressing.current.delete(same);
    // saved, and the text comes later: said for as long as it is so
    later.current = !a.ok && !!a.saved && !!seen.current?.behind;
    if (!a.ok && (!a.saved || later.current)) setNotice(a.error);
  }, [change]);

  /** What each recording is for, from the tap on. */
  const asked = useRef(new Map<string, { language: Language; old?: Old; /** Called off: the old one is to count, however long the new one is. */ never?: true }>());
  const keeping = useMemo((): Keeping => ({
    longest: PART_SECONDS, every: PIECE_MS,
    onBegin: (take, ext) => { const { language = 'en', old, never } = asked.current.get(take) ?? {}; sender.begin({ take, ext, language, ...(old ? { part: old.part } : {}), ...(never ? { spare: true as const } : {}) }); },
    onPiece: (p) => sender.piece(p.line, p.blob, p.upTo, p.at),
    onNothing: sender.drop,
    onLast: sender.last,
  }), [sender]);
  const onTake = useCallback(({ line: take, blob, seconds, how = 'stop', holes, seen, taken, away }: Take) => {
    if (seen) learn(seen);
    const { old, never } = asked.current.get(take) ?? {};
    const ask = !never && how === 'stop' && !!old && seconds < old.seconds * SHORT;
    // the old one goes on counting until the owner has answered, also when this page is gone before that
    if (ask) sender.spare(take);
    sender.end(take, { how, seconds, blob, ...(seen ? { seen } : {}) });
    // of a part that was recorded once more the owner says first which one counts
    setLost(taken !== undefined && !old ? { at: seconds, since: taken } : undefined);
    setLast({ take, seconds, how, holes, ...(away ? { away } : {}), old, ...(never ? { never } : {}), ...(ask ? { ask } : {}) });
  }, [sender]);
  const { recorder, state: mic } = useRecorder(onTake, keeping);

  const record = useCallback((part?: string, after?: Gap) => {
    setLost(undefined);
    setGap(after);
    starts.current = after ? starts.current + 1 : 0;
    const take = newPendingId();
    const was = seen.current?.parts.find((p) => p.part === part);
    asked.current.set(take, { language: was?.language ?? seen.current?.language ?? 'en', ...(was ? { old: { part: was.part, n: was.n, id: was.id, seconds: was.seconds } } : {}) });
    setLast(undefined);
    setNotice(undefined);
    setAgain(part);
    hush();
    void recorder.start(take);
  }, [recorder]);

  // the phone took the microphone away: as soon as the page is seen, the talk goes on as a new part, without a tap
  const { phase } = mic;
  useEffect(() => {
    if (!lost || phase !== 'idle') return;
    const go = () => { if (document.visibilityState === 'visible' && goesOnAlone(lost.since, Date.now(), starts.current)) record(undefined, { ...lost, seconds: (Date.now() - lost.since) / 1000 }); };
    const t = setTimeout(go, AGAIN_MS);
    document.addEventListener('visibilitychange', go);
    return () => { clearTimeout(t); document.removeEventListener('visibilitychange', go); };
  }, [lost, phase, record]);

  /** A recording made elsewhere is read; then it is on its way like any other. */
  const [adding, setAdding] = useState(false);
  const [addError, setAddError] = useState<string>();
  const add = useCallback(async (file: File): Promise<void> => {
    const kind = kindOf(file);
    setAddError('error' in kind ? kind.error : undefined);
    if ('error' in kind) return;
    setAdding(true);
    try {
      const seconds = await lengthOf(file);
      const pieces = await piecesOf(file, seconds);
      const take = newPendingId();
      setLast({ take, seconds, how: 'stop', file: true });
      setNotice(undefined);
      void sender.bring({ take, ext: kind.ext, language: seen.current?.language ?? 'en', file: true, ended: { how: 'stop', seconds }, pieces });
    } catch { setAddError('That file could not be read. If it lies in iCloud, open it in Files first, then try again.'); } finally { setAdding(false); }
  }, [sender]);

  /** Record again was not meant, or not now. */
  const neverMind = useCallback(() => {
    const { phase, line } = recorder.get();
    const a = line === undefined ? undefined : asked.current.get(line);
    if (phase === 'asking') { recorder.leave(); return; }
    if (phase !== 'recording' || !a) return;
    a.never = true;
    sender.spare(line!);
    recorder.stop();
  }, [recorder, sender]);
  /** The next choice that a closed page, or this one, still has to tell the Mac. */
  const nextWish = useCallback(() => { void sender.kept.wishes().then(([w]) => setWish((had) => had ?? w)).catch(() => undefined); }, [sender]);
  useEffect(nextWish, [nextWish]);
  /** The answer to `ask`: the new one counts (its id), or the old one goes on. */
  const choose = useCallback((id?: string) => {
    setLast((l) => l && { ...l, ask: undefined });
    if (!id || !last?.old) return;
    const w = { part: last.old.part, id };
    setWish(w);
    sender.kept.wish(w).catch(() => setWish((x) => (x === w ? { ...w, loose: true } : x)));
  }, [last, sender]);
  // sent when the Mac is there, and again when it was not
  const wished = useRef<typeof wish>(undefined);
  useEffect(() => {
    if (!wish || away || wished.current === wish) return;
    wished.current = wish;
    void change('use', { part: wish.part, id: wish.id }).then(async (a) => {
      if (!a.ok && (a.away || a.stale)) { setWish((w) => w && { ...w }); return; }
      if (!a.ok) setNotice(a.error);
      await sender.kept.unwish(wish.part).catch(() => undefined);
      setWish((w) => (w?.part === wish.part && w.id === wish.id ? undefined : w));
      nextWish();
    });
  }, [wish, away, change, nextWish, sender]);
  /** Another choice for the same part, by its own button. */
  const use = useCallback((part: string, id: string) => {
    setWish((w) => (w?.part === part ? undefined : w));
    void sender.kept.unwish(part).catch(() => undefined);
    void press('use', { part, id });
  }, [press, sender]);

  const again = view?.parts.find((p) => p.part === againId);
  return useMemo(() => {
    const act = <A extends keyof TalkActs>(name: A, body: Omit<TalkActs[A], 'rev'>) => press(name, body);
    return {
      view, error, notice, wish, sending, elsewhere, others, last, gap, again, recorder, mic, record, neverMind, choose, use, act, add, adding, addError,
      /** What came of a recording that nobody records any more. */
      keepWhatCame: (c: Coming) => press('end', { take: c.take, bytes: c.bytes, how: 'cut' }),
      tryAgain: sender.again,
      remove: sender.remove,
    };
  }, [view, error, notice, wish, sending, elsewhere, others, last, gap, again, recorder, mic, record, neverMind, choose, use, add, adding, addError, press, sender]);
}
export type TalkStore = ReturnType<typeof useTalk>;
