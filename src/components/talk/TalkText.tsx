'use client';
// What the Mac wrote down of a part of a talk: its words, or how far they are. A tap on a word puts it right (Mend.tsx), where the page has
// said how (`onMend`).
import { Fragment, useState } from 'react';
import { cn } from '@/lib/utils';
import { LANGUAGES, type TalkPart, type TalkWord } from '@/lib/talk';
import { Tap } from '@/components/record/parts';
import { MendDone, MendField, type MendNote } from './Mend';
import { bare, dressed, heardAt, isIn, samePlaces, spaced, takesBack, textAt, wordsIn, type Change, type Place } from './mending';
import { wordsState } from './words';

const clock = (s: number): string => `${Math.floor(s / 60)}:${String(Math.floor(s % 60)).padStart(2, '0')}`;
/** What two lines on a phone hold; a longer one opens. */
const SHORT = 90;

interface TalkTextProps {
  part: TalkPart;
  /** "part 2", for a screen reader. */
  name: string;
  off?: boolean;
  /** Write it down again. */
  onAgain: () => void;
  /** Puts words right, here or in other parts; done when the page has the answer. */
  onMend?: (body: { changes: Change[] }) => Promise<void> | void;
  /** All of the talk's parts: a name is misheard in each of them. */
  all?: TalkPart[];
  className?: string;
}

/** The words of a paragraph. Those that Whisper was not sure of, or that were put right, are buttons; any other takes a tap, too, without
 *  being read out as one: else a screen reader would say "button" after every word of a story. */
function Said({ words, at, onWord }: { words: TalkWord[]; at?: Place; onWord: (w: TalkWord) => void }) {
  return words.map((w, i) => {
    const lit = at && w.to >= at.from && w.n <= at.to && 'rounded-[3px] bg-ink text-bg';
    const changed = w.heard !== undefined && w.heard !== w.text;
    return (
      <Fragment key={w.n}>
        {spaced(words[i - 1]?.text, w.text) && ' '}
        {w.unsure || changed
          ? <button type="button" onClick={() => onWord(w)} aria-label={w.unsure ? `${w.text}: your Mac was not sure. Put it right` : `${w.text}: put right by you. Change it`} className={cn('m-0 inline cursor-pointer border-0 bg-transparent p-0 text-left text-ink underline underline-offset-4 [font:inherit]', w.unsure ? 'decoration-warn decoration-dotted decoration-2' : 'decoration-edge-strong', lit)}>{w.text}</button>
          : <span onClick={() => onWord(w)} className={cn('cursor-pointer', lit)}>{w.text}</span>}
      </Fragment>
    );
  });
}

export function TalkText({ part, name, off, onAgain, onMend, all = [part], className }: TalkTextProps) {
  const [open, setOpen] = useState(false);
  const [at, setAt] = useState<Place>();
  const [busy, setBusy] = useState(false);
  /** The last press, and what to say once it is in; `where`: under which paragraph. */
  const [last, setLast] = useState<{ changes: Change[]; note: MendNote; where: number }>();
  const said = wordsState(part);
  const text = part.state === 'written' ? part.text ?? [] : [];
  const long = text.length > 1 || (text[0]?.text.length ?? 0) > SHORT;
  const shown = open || !long;
  const lang = LANGUAGES.some(([l]) => l === part.language) ? part.language : undefined;
  const unsure = onMend ? wordsIn(part).filter((w) => w.unsure).length : 0;
  // the page's own answer decides, not the press: one that was refused leaves the field open, and the page says why
  const done = last && !busy && isIn(all, last.changes) ? last : undefined;
  const field = done ? undefined : at;
  const under = (x: { words?: TalkWord[] }, n: number): boolean => !!x.words?.some((w) => n >= w.n && n <= w.to);

  const run = async (changes: Change[], note: MendNote, where: number) => {
    setLast({ changes, note, where });
    setBusy(true);
    try { await onMend?.({ changes }); } finally { setBusy(false); }
  };
  const close = () => { setAt(undefined); setLast(undefined); };
  const save = (typed: string) => {
    if (!at) return;
    const was = textAt(part, at);
    const change: Change = { part: part.part, id: part.id, ...at, text: dressed(was, typed) };
    const heard = heardAt(part, at);
    const others = bare(change.text!) === bare(heard) ? [] : samePlaces(all, { part: part.part, ...at }, heard, change.text!);
    void run([change], { said: `“${bare(change.text!)}” it is.`, others, back: takesBack(all, [change]) }, at.from);
  };
  const back = () => { if (at) void run([{ part: part.part, id: part.id, ...at }], { said: `As it was heard again: “${bare(heardAt(part, at))}”.`, others: [], back: [] }, at.from); };

  return (
    <div className={cn('flex flex-col items-start gap-1.5', className)}>
      {/* there all the time, so that a screen reader says it when it changes; the numbers on the way it does not */}
      <p role="status" className={cn('m-0 text-[13px] leading-normal empty:sr-only', part.state === 'failed' ? 'text-bad' : 'text-sub')}>
        {part.state === 'writing' && !part.why ? <><span className="sr-only">Your Mac is writing it down.</span><span aria-hidden="true" className="tabular-nums">{said}</span></> : said}
      </p>
      {part.state === 'failed' && <Tap disabled={off} onClick={onAgain} aria-label={`Try again to write down ${name}`} className="px-4">Try again</Tap>}
      {text.length > 0 && (
        <div id={`words-${part.id}`} className="flex w-full flex-col gap-2 text-[15px] leading-normal [overflow-wrap:anywhere]">
          {shown && onMend && <p className="m-0 text-[13px] text-sub">{unsure > 0 ? 'Your Mac was not sure of the underlined words. ' : ''}Tap a word to put it right.</p>}
          {shown
            ? text.map((p, i) => {
              const tapped = onMend && p.words && !off;
              return (
                <Fragment key={`${i}-${p.at}`}>
                  <p lang={lang} dir="auto" className={cn('m-0', onMend && 'leading-[1.9]')}>
                    {text.length > 1 && <span className="mr-2 text-[13px] tabular-nums text-sub">{clock(p.at)}</span>}
                    {tapped ? <Said words={p.words!} at={field} onWord={(w) => { if (busy) return; setLast(undefined); setAt({ from: w.n, to: w.to }); }} /> : p.text}
                  </p>
                  {field && tapped && under(p, field.from) && <MendField key={`${part.id}-field`} part={part} at={field} busy={busy} onPlace={setAt} onSave={save} onBack={back} onClose={close} />}
                  {done && tapped && under(p, done.where) && (
                    <MendDone note={done.note} parts={all} busy={busy} onClose={close}
                      onOthers={() => void run(done.note.others, { said: `Changed in ${done.note.others.length + 1} places.`, others: [], back: [...takesBack(all, done.note.others), ...done.note.back] }, done.where)}
                      onUndo={() => void run(done.note.back, { said: 'As it was before.', others: [], back: [] }, done.where)} />
                  )}
                </Fragment>
              );
            })
            : <p lang={lang} dir="auto" className="m-0 line-clamp-2">{text.map((p) => p.text).join(' ').slice(0, 400)}</p>}
        </div>
      )}
      {long && (
        <Tap aria-expanded={open} aria-controls={`words-${part.id}`} aria-label={`${open ? 'Show less' : `Read all${unsure ? `, ${unsure} to check,` : ''}`} of ${name}`} onClick={() => { setOpen(!open); close(); }} className="-ml-3 border-transparent text-sub">
          {open ? 'Show less' : `Read all${unsure ? ` · ${unsure} word${unsure === 1 ? '' : 's'} to check` : ''}`}
        </Tap>
      )}
    </div>
  );
}
