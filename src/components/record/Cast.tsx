'use client';
// Who is in the film, in one row above the lines; and behind its button, closed until it is pressed, who speaks them, in whose
// voice and how that sounds. The page is there to record: with the choices closed, only what stops a voice, or is still being made, is said.
import { useEffect, useId, useRef, useState } from 'react';
import type { RecordCharacter, RecordSheet } from '@/server/record/state';
import { Media } from '@/components/media/Media';
import { Card } from '@/components/shell/atoms';
import { cn } from '@/lib/utils';
import { FromUniverse, HowChoice, inWords, WhoseVoice } from './HowItSounds';
import { Choice, plural, Tap } from './parts';
import type { RecordStore } from './useRecord';

/** A character's picture, or the first letter of their name. The name always stands beside it. */
export function Face({ who, className }: { who: RecordCharacter; className?: string }) {
  const box = cn('size-7 flex-none rounded-full border border-edge', className);
  return who.picture
    ? <Media path={who.picture} w={160} alt="" missingLabel="" className={box} />
    : <span aria-hidden="true" className={cn(box, 'flex items-center justify-center bg-raised text-[13px] font-medium text-sub')}>{Array.from(who.name)[0]?.toUpperCase()}</span>;
}

export function People({ people, label, className }: { people: RecordCharacter[]; label: string; className?: string }) {
  return (
    <ul role="list" aria-label={label} className={cn('m-0 flex list-none flex-wrap gap-x-4 gap-y-2 p-0', className)}>
      {people.map((c) => <li key={c.id} className="flex min-w-0 items-center gap-2 text-[13px] text-ink-3"><Face who={c} /><span className="min-w-0 [overflow-wrap:anywhere]">{c.name}</span></li>)}
    </ul>
  );
}

const VOICES = [['own', 'My voice'], ['ai', 'AI voice']] as const;

/** A choice for the whole character, since one with two voices sounds like two people. */
function Character({ who: c, sheet: { voices, boxless, unread }, store, off }: { who: RecordCharacter; sheet: RecordSheet; store: RecordStore; off: boolean }) {
  return (
    <li className="flex flex-col gap-2 border-t border-line px-4 py-3">
      <div className="flex flex-wrap items-center gap-x-3 gap-y-2">
        <Face who={c} className="size-10" />
        <span className="min-w-0 flex-[1_1_100px] text-[15px] font-medium leading-snug [overflow-wrap:anywhere]">{c.name}</span>
        <Choice name={`Who speaks ${c.name}`} options={VOICES} value={c.own ? 'own' : 'ai'} off={off} onPick={(voice) => void store.choose(c.id, voice)} className="flex-none" />
      </div>
      {c.own && <FromUniverse who={c} store={store} off={off || !!unread || (!!boxless && !!c.home?.as)} />}
      {c.own && <HowChoice who={c.name} how={c.how} off={off || !!unread} onPick={(how) => void store.sound({ character: c.id }, how)} />}
      {/* without the voice box there is nothing to choose for one who sounds like the owner */}
      {c.own && voices && (c.as || !boxless) && <WhoseVoice who={c} voices={voices} boxless={boxless} store={store} off={off || !!unread} />}
      {c.untold && <p className="m-0 text-[13px] leading-normal text-sub">Alma will ask before it costs anything. What you recorded is kept.</p>}
    </li>
  );
}

/** What is said while the choices are closed: the voices can't be made, or some still are. */
function Trouble({ speakers, boxless }: { speakers: RecordCharacter[]; boxless: RecordSheet['boxless'] }) {
  const as = speakers.filter((c) => c.own && c.as);
  const making = as.flatMap((c) => c.making ?? []);
  if (boxless && as.length) return <p role="alert" className="m-0 px-4 pb-3 text-[13px] leading-normal text-warn">{boxless === 'broken' ? 'The other voices on your Mac have to be put right first.' : 'The other voices are not on your Mac any more.'}</p>;
  if (!making.length) return null;
  const about = making.every((m) => m.about) ? making.reduce((s, m) => s + m.about!, 0) : 0;
  return <p role="status" className="m-0 px-4 pb-3 text-[13px] leading-normal text-sub">Making {plural(making.reduce((n, m) => n + m.lines, 0), 'line')} in another voice{about > 0 && `, about ${inWords(about)}`}.</p>;
}

export function Cast({ speakers, sheet, store, off }: { speakers: RecordCharacter[]; sheet: RecordSheet; store: RecordStore; off: boolean }) {
  const [open, setOpen] = useState(false);
  const id = useId();
  const button = useRef<HTMLButtonElement>(null);
  const panel = useRef<HTMLDivElement>(null);
  useEffect(() => { if (open) panel.current?.focus({ preventScroll: true }); }, [open]);
  const close = () => { button.current?.focus(); setOpen(false); };
  return (
    <Card aria-label="Characters" onKeyDown={(e) => { if (open && e.key === 'Escape') close(); }}>
      <div className="flex items-center gap-2 py-2 pl-4 pr-1">
        <People people={speakers} label="Who is in it" className="min-w-0 flex-1 gap-x-3 gap-y-1" />
        <Tap ref={button} aria-expanded={open} aria-controls={id} onClick={() => setOpen(!open)} className="flex-none scroll-mt-28 border-transparent text-[13px] text-sub">Configure voices</Tap>
      </div>
      {open ? (
        <div ref={panel} id={id} role="group" aria-label="Voices" tabIndex={-1} className="outline-none">
          <ul role="list" className="m-0 list-none p-0">{speakers.map((c) => <Character key={c.id} who={c} sheet={sheet} store={store} off={off} />)}</ul>
          <div className="border-t border-line px-4 py-3"><Tap className="w-full justify-center" onClick={close}>Done</Tap></div>
        </div>
      ) : <Trouble speakers={speakers} boxless={sheet.boxless} />}
    </Card>
  );
}
