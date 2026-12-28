'use client';
// How the owner's recordings sound in the film: as recorded, cleaned, or with a studio's edit. For all of a character's lines, and
// for one line that is to be otherwise.
import type { How } from '@/server/record/hear';
import type { RecordCharacter, RecordLine } from '@/server/record/state';
import { useId, useState } from 'react';
import { Choice, Tap } from './parts';
import type { RecordStore } from './useRecord';

const HOWS = [['raw', 'As recorded'], ['clean', 'Clean'], ['studio', 'Studio']] as const;
const WORD = Object.fromEntries(HOWS) as Record<How, string>;
const WHAT: Record<How, string> = {
  raw: 'Only trimmed, and as loud as the film.',
  clean: 'Noise, hum, rumble and clicks are taken down.',
  studio: 'Clean, and fuller: soft and loud words come nearer to each other.',
};

export function CharacterSound({ who, store, off }: { who: RecordCharacter; store: RecordStore; off: boolean }) {
  return (
    <div className="flex flex-col gap-1.5">
      <span className="text-[13px] text-sub">How it sounds</span>
      <Choice name={`How ${who.name} sounds`} options={HOWS} value={who.how} off={off} onPick={(how) => void store.sound({ character: who.id }, how)} className="w-full" />
      <p className="m-0 text-[13px] leading-normal text-sub">{WHAT[who.how]}</p>
    </div>
  );
}

/** Closed: one word. Open: the same choice, for this line only. */
export function LineSoundChoice({ line, who, about, store, off }: { line: RecordLine; who: RecordCharacter; about: string; store: RecordStore; off: boolean }) {
  const [open, setOpen] = useState(false);
  const id = useId();
  const did = line.sound?.state === 'ready' ? line.sound.did : [];
  return (
    <>
      <Tap aria-expanded={open} aria-controls={id} aria-label={`How ${about} sounds: ${WORD[line.how]}`} onClick={() => setOpen(!open)} className="border-transparent px-2 text-[13px] text-sub">
        {WORD[line.how]}<svg width="10" height="10" viewBox="0 0 10 10" fill="none" stroke="currentColor" strokeWidth="1.5" aria-hidden="true" className={open ? 'rotate-180' : ''}><path d="M2 3.5l3 3 3-3" /></svg>
      </Tap>
      {open && (
        <div id={id} className="flex w-full flex-col gap-1.5">
          <Choice name={`How ${about} sounds`} options={HOWS} value={line.how} off={off} onPick={(how) => void store.sound({ line: line.id }, how)} className="w-full" />
          <p className="m-0 text-[13px] leading-normal text-sub">{line.how === who.how ? `Like all of ${who.name}’s lines.` : `Only this line. The others: ${WORD[who.how]}.`}{did.length > 0 && ` Done here: ${did.join(', ')}.`}</p>
        </div>
      )}
    </>
  );
}
