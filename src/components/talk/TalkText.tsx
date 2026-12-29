'use client';
// What the Mac wrote down of a talk: under each part its words, or how far they are; and for the whole talk, once the owner is done,
// whether it is all there.
import { useState } from 'react';
import { cn } from '@/lib/utils';
import { LANGUAGES, type TalkPart, type TalkView } from '@/lib/talk';
import { Tap } from '@/components/record/parts';
import { wordsState, writtenSoFar } from './words';

const clock = (s: number): string => `${Math.floor(s / 60)}:${String(Math.floor(s % 60)).padStart(2, '0')}`;
/** What two lines on a phone hold; a longer one opens. */
const SHORT = 90;

export function TalkText({ part, name, off, onAgain, className }: { part: TalkPart; /** "part 2", for a screen reader. */ name: string; off?: boolean; /** Write it down again. */ onAgain: () => void; className?: string }) {
  const [open, setOpen] = useState(false);
  const said = wordsState(part);
  const text = part.state === 'written' ? part.text ?? [] : [];
  const long = text.length > 1 || (text[0]?.text.length ?? 0) > SHORT;
  const lang = LANGUAGES.some(([l]) => l === part.language) ? part.language : undefined;
  return (
    <div className={cn('flex flex-col items-start gap-1.5', className)}>
      {/* there all the time, so that a screen reader says it when it changes; the numbers on the way it does not */}
      <p role="status" className={cn('m-0 text-[13px] leading-normal empty:sr-only', part.state === 'failed' ? 'text-bad' : 'text-sub')}>
        {part.state === 'writing' && !part.why ? <><span className="sr-only">Your Mac is writing it down.</span><span aria-hidden="true" className="tabular-nums">{said}</span></> : said}
      </p>
      {part.state === 'failed' && <Tap disabled={off} onClick={onAgain} aria-label={`Try again to write down ${name}`} className="px-4">Try again</Tap>}
      {text.length > 0 && (
        <div id={`words-${part.id}`} lang={lang} dir="auto" className="flex flex-col gap-2 text-[15px] leading-normal [overflow-wrap:anywhere]">
          {open || !long
            ? text.map((p) => <p key={p.at} className="m-0">{text.length > 1 && <span className="mr-2 text-[13px] tabular-nums text-sub">{clock(p.at)}</span>}{p.text}</p>)
            : <p className="m-0 line-clamp-2">{text.map((p) => p.text).join(' ').slice(0, 400)}</p>}
        </div>
      )}
      {long && <Tap aria-expanded={open} aria-controls={`words-${part.id}`} aria-label={`${open ? 'Show less' : 'Read all'} of ${name}`} onClick={() => setOpen(!open)} className="-ml-3 border-transparent text-sub">{open ? 'Show less' : 'Read all'}</Tap>}
    </div>
  );
}

/** Once the owner is done: how much is written, and what to do then. */
export function WrittenSoFar({ talk, className }: { talk: TalkView; className?: string }) {
  return <p role="status" className={cn('m-0 text-[15px] leading-normal empty:sr-only', className)}>{writtenSoFar(talk)}</p>;
}
