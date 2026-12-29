'use client';
// A misheard word is put right here: the small field under its paragraph, and what stands there once it is in: the same name in other
// places, and the way back. What is changed, and where, is mending.ts's.
import { useId, useLayoutEffect, useRef, useState } from 'react';
import { MEND_LETTERS, type TalkPart } from '@/lib/talk';
import { Tap } from '@/components/record/parts';
import { cn } from '@/lib/utils';
import { bare, heardAt, snippet, textAt, wordsIn, type Change, type Place } from './mending';

const BOX = 'flex flex-col gap-3 rounded-[9px] border border-edge-strong bg-panel p-3';
const SMALL = 'm-0 text-[13px] leading-normal text-sub [overflow-wrap:anywhere]';

export interface MendFieldProps { part: TalkPart; at: Place; busy: boolean; /** The words it is about are more, or fewer. */ onPlace: (at: Place) => void; onSave: (typed: string) => void; /** As it was heard. */ onBack: () => void; onClose: () => void }

export function MendField({ part, at, busy, onPlace, onSave, onBack, onClose }: MendFieldProps) {
  const field = useRef<HTMLInputElement>(null);
  const id = useId();
  const words = wordsIn(part);
  const [now, heard] = [textAt(part, at), heardAt(part, at)];
  const [typed, setTyped] = useState(bare(now));
  // in the tap itself, or a phone does not bring its keyboard
  useLayoutEffect(() => { field.current?.focus({ preventScroll: true }); }, []);
  // the field and its buttons in sight, also when a keyboard takes half of the page
  useLayoutEffect(() => {
    const see = () => { field.current?.scrollIntoView({ block: 'center' }); field.current?.form?.scrollIntoView({ block: 'nearest' }); };
    see();
    window.addEventListener('resize', see);
    return () => window.removeEventListener('resize', see);
  }, []);
  const [i, j] = [words.findIndex((w) => w.to >= at.from), words.findLastIndex((w) => w.n <= at.to)];
  const [before, after] = [words[i - 1], words[j + 1]];
  const mended = words.slice(i, j + 1).some((w) => w.heard !== undefined && w.heard !== w.text);
  const unsure = words.slice(i, j + 1).some((w) => w.unsure);
  const same = typed.trim() === bare(now);
  // all of it marked, also when a word was taken in, or what is typed next stands behind it
  const mark = useRef(true);
  useLayoutEffect(() => { if (mark.current) field.current?.select(); mark.current = false; });
  const take = (next: Place) => {
    // what is typed already stays; what is only what stood there takes the new word in
    if (same) { setTyped(bare(textAt(part, next))); mark.current = true; }
    onPlace(next);
    field.current?.focus();
  };
  const wide = j - i >= 5;
  return (
    <form data-mending="" className={BOX} aria-label="Put a word right" onSubmit={(e) => { e.preventDefault(); if (!busy && typed.trim() && (!same || unsure)) onSave(typed); }}>
      <label htmlFor={id} className="text-[15px] leading-snug text-ink">What did you say here?</label>
      {/* 16 px at least: a phone zooms into anything smaller */}
      <input ref={field} id={id} value={typed} maxLength={MEND_LETTERS} onChange={(e) => setTyped(e.target.value)} lang={part.language} dir="auto" enterKeyHint="done" autoComplete="off" autoCorrect="off" spellCheck={false}
        className="min-h-11 w-full min-w-0 rounded-[9px] border border-edge-strong bg-bg px-3 text-[17px] text-ink" />
      {(before || after) && !wide && (
        <div className="flex flex-wrap items-center gap-2">
          <span className="text-[13px] text-sub">More than this word?</span>
          {before && <Tap onClick={() => take({ from: before.n, to: at.to })} aria-label={`Take “${bare(before.text) || before.text}” before it, too`} className="text-[13px]">+ {bare(before.text) || before.text}</Tap>}
          {after && <Tap onClick={() => take({ from: at.from, to: after.to })} aria-label={`Take “${bare(after.text) || after.text}” after it, too`} className="text-[13px]">{bare(after.text) || after.text} +</Tap>}
        </div>
      )}
      {mended && <p className={SMALL}>Your Mac heard “{bare(heard) || heard}”.</p>}
      <div className="flex flex-wrap gap-2">
        <Tap primary type="submit" disabled={busy || !typed.trim() || (same && !unsure)} className="px-4">{busy ? 'Saving…' : same && unsure ? 'That’s right' : 'Save'}</Tap>
        {mended && <Tap disabled={busy} onClick={onBack}>Undo</Tap>}
        <Tap ghost disabled={busy} onClick={onClose}>Never mind</Tap>
      </div>
      <p className={SMALL}>Only the text changes. Your recording stays as it is.</p>
    </form>
  );
}

/** So many places are shown at first. */
const FEW = 5;
/** What was just put right, and what comes of it. `others`: the same, misheard elsewhere. */
export interface MendNote { said: string; others: Change[]; back: Change[] }

export function MendDone({ note, parts, busy, onOthers, onUndo, onClose }: { note: MendNote; parts: TalkPart[]; busy: boolean; /** Those that are ticked. */ onOthers: (ticked: Change[]) => void; onUndo: () => void; onClose: () => void }) {
  const { said, others, back } = note;
  const box = useRef<HTMLDivElement>(null);
  const [off, setOff] = useState<ReadonlySet<Change>>(new Set());
  const [all, setAll] = useState(false);
  const ticked = others.filter((c) => !off.has(c));
  const tick = (c: Change) => setOff((was) => { const next = new Set(was); if (!next.delete(c)) next.add(c); return next; });
  // the button that was pressed is gone: whoever goes by the keyboard, or has it read out, goes on from here
  useLayoutEffect(() => { box.current?.focus({ preventScroll: true }); }, [said]);
  return (
    <div ref={box} tabIndex={-1} className={cn(BOX, 'outline-none')}>
      <p role="status" className="m-0 text-[15px] leading-normal text-ink [overflow-wrap:anywhere]">
        {said}{others.length > 0 && ` Your Mac heard the same ${others.length === 1 ? 'once more' : `${others.length} more times`}. Change ${others.length === 1 ? 'it' : 'them'}, too?`}
      </p>
      {others.length > 0 && (
        <ul role="list" className="m-0 flex list-none flex-col gap-1 p-0">
          {(all ? others : others.slice(0, FEW)).map((c) => {
            const p = parts.find((x) => x.part === c.part)!;
            const s = snippet(p, c);
            return (
              <li key={`${c.part}-${c.from}`}>
                <label className={cn(SMALL, 'flex min-h-11 cursor-pointer items-center gap-3')}>
                  <input type="checkbox" checked={!off.has(c)} disabled={busy} onChange={() => tick(c)} className="size-5 flex-none cursor-pointer accent-[#FAFAFA]" />
                  <span className="min-w-0">Part {p.n}: {s.before} <span className="font-medium text-ink">{s.it}</span> {s.after}</span>
                </label>
              </li>
            );
          })}
        </ul>
      )}
      {others.length > FEW && !all && <Tap ghost onClick={() => setAll(true)} className="self-start">Show all {others.length}</Tap>}
      <div className="flex flex-wrap gap-2">
        {others.length > 0 && <Tap primary disabled={busy || !ticked.length} onClick={() => onOthers(ticked)} className="px-4">{busy ? 'Saving…' : others.length === 1 ? 'Change it, too' : `Change ${ticked.length} more`}</Tap>}
        {back.length > 0 && <Tap disabled={busy} onClick={onUndo}>Undo</Tap>}
        <Tap ghost disabled={busy} onClick={onClose}>{others.length > 0 ? 'Only this one' : 'Close'}</Tap>
      </div>
    </div>
  );
}
