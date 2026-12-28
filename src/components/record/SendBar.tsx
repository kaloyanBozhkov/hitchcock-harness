'use client';
// The foot of the record page, always there: one button that sends what was recorded, what is still missing by scene and number,
// and what became of the last press.
import type { RecordCharacter, RecordLine, RecordSheet } from '@/server/record/state';
import { Btn } from '@/components/shell/atoms';
import { list, plural } from './parts';
import { sceneWords } from './scene';
import type { RecordStore } from './useRecord';

const READY = new Set<RecordLine['step']>(['recorded', 'failed', 'cut']);
const TODO = new Set<RecordLine['step']>(['todo', 'words', 'nothing']);

/** What a press would send, and what it would not. */
export function toSend(sheet: RecordSheet, own: (character: string) => boolean): { ready: number; missing: string[]; left: number; ai: RecordCharacter[]; spoken: number } {
  const per = sheet.scenes.map((s) => ({ s, mine: s.lines.map((l, i) => ({ l, n: i + 1 })).filter(({ l }) => own(l.character) && l.words) }));
  const mine = per.flatMap((p) => p.mine.map((x) => x.l));
  const ready = mine.filter((l) => READY.has(l.step)).length;
  const missing = per.flatMap(({ s, mine: m }) => { const ns = m.filter(({ l }) => TODO.has(l.step)).map((x) => x.n); return ns.length ? [`${sceneWords(s)}, ${ns.length > 1 ? 'lines' : 'line'} ${list(ns)}`] : []; });
  return { ready, missing, left: ready + mine.filter((l) => TODO.has(l.step)).length, ai: sheet.characters.filter((c) => c.untold), spoken: mine.length };
}

export function SendBar({ sheet, own, store, busy }: { sheet: RecordSheet; own: (character: string) => boolean; store: RecordStore; /** Something records, or is on its way up. */ busy: boolean }) {
  const { ready, missing, left, ai, spoken } = toSend(sheet, own);
  if (!spoken && !ai.length) return null;
  const label = ready ? `Send ${ready < left ? `${ready} of ${plural(left, 'line')}` : plural(ready, 'line')}` : ai.length ? 'Send your choice' : 'Send';
  const also = ai.length ? `An AI voice for ${list(ai.map((c) => c.name))}: Alma will ask before it costs anything.` : '';
  const said = sheet.filing ? 'Sent. Your Mac is putting them in.'
    : sheet.changed ? 'The script changed: wait for the new list, then send.'
      : [...store.pending.values()].some((p) => p.state === 'failed') ? 'A recording is not saved yet. Try it again first, then send.'
        : ready || ai.length ? [ready && missing.length && `Missing: ${missing.join('; ')}.`, also].filter(Boolean).join(' ')
        : left ? 'Record your lines, then send them.' : 'All your lines are in the film.';
  return (
    <footer className="sticky bottom-0 z-10 flex flex-col gap-2 border-t border-line bg-bg px-4 pb-[max(12px,env(safe-area-inset-bottom))] pt-3">
      {store.notice && <p role="alert" className="m-0 text-[13px] leading-normal text-bad">{store.notice}</p>}
      <p role="status" className="m-0 line-clamp-3 text-[13px] leading-normal text-sub [overflow-wrap:anywhere]">{said}</p>
      {(left > 0 || ai.length > 0) && <Btn primary disabled={busy || !!sheet.filing || !!sheet.changed || (!ready && !ai.length)} onClick={() => void store.send()} className="h-12 w-full justify-center rounded-full text-[16px]">{label}</Btn>}
    </footer>
  );
}
