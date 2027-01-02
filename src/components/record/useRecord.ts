'use client';
// The record page's state: read from the app, and changed by its presses (a recording, a voice, an answer, how it sounds, Send). The film's files
// are the truth (src/server/record/state.ts); the page keeps only a recording that is not in them yet.
// - Every change carries the `rev` it saw, one at a time and in order. An older page is refused, and looks again.
// - Read again when the page comes back into view, every few seconds while the Mac does not answer, and while it listens to a
//   recording, prepares its sound or puts lines in.
import { useCallback, useEffect, useMemo, useRef, useState } from 'react';
import type { How } from '@/lib/how';
import type { RecordLine, RecordView } from '@/server/record/state';
import { sendUpload } from '@/components/lib/uploads';
import { freeSound } from '@/components/media/Sound';
import type { Take } from './recorder';

const AWAY = 'Your Mac did not answer. It may be asleep, or the app is not running there.';
const AWAY_MS = 4000;
const BUSY_MS = 1500;

/** The answers of `tailscale serve` while the app is not running on the Mac. */
const NOT_THERE = [502, 503, 504];

/** A recording on its way up. `failed`: not there yet, and it can be tried again; `refused`: it is no recording the Mac can use. */
export interface Pending { url: string; seconds: number; state: 'saving' | 'failed' | 'refused'; why?: string }
interface Held { take: Take; url: string; /** Its name with the app, once it is up. */ file?: string }

type Answer = { ok: true; view: RecordView } | { ok: false; away?: true; stale?: true; sound?: true; error: string };
async function ask(url: string, body?: object): Promise<Answer> {
  let r: Response;
  try {
    r = await fetch(url, body ? { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(body) } : { cache: 'no-store' });
  } catch { return { ok: false, away: true, error: AWAY }; }
  if (NOT_THERE.includes(r.status)) return { ok: false, away: true, error: AWAY };
  const d = (await r.json().catch(() => undefined)) as (RecordView & { error?: string; stale?: boolean; sound?: boolean }) | undefined;
  if (r.ok && d) return { ok: true, view: d };
  return { ok: false, error: d?.error ?? 'Your Mac did not take it.', ...(d?.stale ? { stale: true as const } : {}), ...(d?.sound ? { sound: true as const } : {}) };
}

export const linesOf = (v: RecordView | undefined): RecordLine[] => v?.sheet?.scenes.flatMap((s) => s.lines) ?? [];

export function useRecord(slug: string) {
  const base = `/api/record/${encodeURIComponent(slug)}`;
  const [view, setView] = useState<RecordView>();
  const [error, setError] = useState<string>();
  const [away, setAway] = useState(false);
  const [notice, setNotice] = useState<string>();
  const [pending, setPending] = useState<ReadonlyMap<string, Pending>>(new Map());
  const seen = useRef<RecordView>(undefined);
  /** Changes made so far: a read that began before one shows an older page, and is let go. */
  const changes = useRef(0);
  const queue = useRef<Promise<unknown>>(Promise.resolve());
  const held = useRef(new Map<string, Held>());

  const show = useCallback((v: RecordView) => { seen.current = v; setView(v); setError(undefined); setAway(false); }, []);
  const read = useCallback(async () => {
    const at = changes.current;
    const a = await ask(base);
    if (at !== changes.current) return;
    if (a.ok) show(a.view);
    else { setError(a.error); setAway(!!a.away); }
  }, [base, show]);

  useEffect(() => {
    const look = () => { if (document.visibilityState === 'visible') void read(); };
    look();
    document.addEventListener('visibilitychange', look);
    return () => document.removeEventListener('visibilitychange', look);
  }, [read]);
  const working = !!view?.sheet?.filing || linesOf(view).some((l) => l.step === 'listening' || l.coming || l.sound?.state === 'preparing' || (l.sound?.state === 'ready' && l.sound.making) || l.film === 'changing');
  useEffect(() => {
    if (!away && !working) return;
    const t = setInterval(() => { if (document.visibilityState === 'visible') void read(); }, away ? AWAY_MS : BUSY_MS);
    return () => clearInterval(t);
  }, [away, working, read]);

  /** One change, after those before it. */
  const change = useCallback((act: 'take' | 'voice' | 'answer' | 'sound' | 'whose' | 'again' | 'send', body: object): Promise<Answer> => {
    const mine = queue.current.then(async () => {
      const a = await ask(`${base}/${act}`, { ...body, rev: seen.current?.rev });
      changes.current++;
      if (a.ok) show(a.view);
      else if (a.stale || a.away) await read();
      return a;
    });
    queue.current = mine;
    return mine;
  }, [base, read, show]);

  const mark = useCallback((line: string, p?: Pending) => setPending((m) => { const n = new Map(m); if (p) n.set(line, p); else n.delete(line); return n; }), []);
  const letGo = useCallback((line: string) => { const h = held.current.get(line); if (h) freeSound(h.url); held.current.delete(line); }, []);

  const sendUp = useCallback(async (line: string) => {
    const h = held.current.get(line);
    if (!h) return;
    const say = (state: Pending['state'], why?: string) => { if (held.current.get(line) === h) mark(line, { url: h.url, seconds: h.take.seconds, state, why }); };
    say('saving');
    if (!h.file) {
      const up = await sendUpload(slug, new File([h.take.blob], `${line}.${h.take.ext}`, { type: h.take.blob.type }));
      if (!up.ok) { say('failed', /not answering|\(50[234]\)/.test(up.error) ? 'your Mac did not answer.' : 'your Mac did not take it.'); void read(); return; }
      h.file = up.file.file;
    }
    const before = linesOf(seen.current).find((l) => l.id === line)?.recording?.path;
    let a = await change('take', { line, file: h.file });
    // another tab changed something else: this line is as this page saw it, so its recording may go in
    if (!a.ok && a.stale && linesOf(seen.current).find((l) => l.id === line)?.recording?.path === before) a = await change('take', { line, file: h.file });
    if (a.ok) { if (held.current.get(line) === h) { mark(line); letGo(line); } return; }
    if (a.stale) say('failed', 'this line was recorded in another tab too. Try again keeps this one.');
    else if (a.sound) say('refused', a.error);
    else if (a.away) say('failed', 'your Mac did not answer.');
    else { h.file = undefined; say('failed', a.error.replace(/^./, (c) => c.toLowerCase())); }      // sent up anew the next time
  }, [change, letGo, mark, read, slug]);

  /** A recording that has just ended. The line's last one stays the film's until this one is there. */
  const keep = useCallback((take: Take) => {
    letGo(take.line);
    held.current.set(take.line, { take, url: URL.createObjectURL(take.blob) });
    void sendUp(take.line);
  }, [letGo, sendUp]);

  /** A press of a button: a second tap before the first is answered is the same press. */
  const pressing = useRef(false);
  const press = useCallback(async (act: 'voice' | 'answer' | 'sound' | 'whose' | 'again' | 'send', body: object) => {
    if (pressing.current) return;
    pressing.current = true;
    setNotice(undefined);
    const a = await change(act, body);
    pressing.current = false;
    if (!a.ok) setNotice(a.error);
  }, [change]);

  return useMemo(() => ({
    view, error, notice, pending, keep, again: sendUp,
    choose: (character: string, voice: 'own' | 'ai') => press('voice', { character, voice }),
    answer: (line: string, answer: 'mine' | 'script' | 'none') => press('answer', { line, answer }),
    /** How a character's lines sound in the film, or one line. */
    sound: (of: { character: string } | { line: string }, how: How) => press('sound', { ...of, how }),
    /** In whose voice a character's lines are said: the owner's own, or one of the voice box's; `how`: with that edit. */
    whose: (character: string, whose: string, how?: How) => press('whose', { character, whose, how }),
    /** Another go at a line's sound that could not be made, on the page and in the film. */
    sayAgain: (line: string) => press('again', { line }),
    send: () => press('send', {}),
  }), [view, error, notice, pending, keep, sendUp, press]);
}
export type RecordStore = ReturnType<typeof useRecord>;
