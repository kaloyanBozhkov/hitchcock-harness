'use client';
// How the owner's recordings sound in the film: as recorded, cleaned, or with a studio's edit. For all of a character's lines, and
// for one line that is to be otherwise. And whose voice a character has: the owner's own, or one that their Mac makes of it.
import type { How } from '@/server/record/hear';
import type { RecordCharacter, RecordLine, RecordSheet } from '@/server/record/state';
import { useId, useState } from 'react';
import { PlayButton } from '@/components/media/Sound';
import { cn } from '@/lib/utils';
import { Choice, plural, Tap } from './parts';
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

/** "40 seconds", "1 minute". */
const inWords = (s: number): string => (s < 10 ? plural(s, 'second') : s < 50 ? `${Math.round(s / 10) * 10} seconds` : plural(Math.max(1, Math.round(s / 60)), 'minute'));

/** One row a voice, with a sample to hear: there may be several, and their names are too long to stand side by side. */
export function WhoseVoice({ who, voices, boxless, store, off }: { who: RecordCharacter; voices: NonNullable<RecordSheet['voices']>; boxless: RecordSheet['boxless']; store: RecordStore; off: boolean }) {
  const now = who.as ?? 'own';
  const voice = voices.find((v) => v.id === who.as)?.name ?? who.as;
  return (
    <div className="flex flex-col gap-1.5">
      <span className="text-[13px] text-sub">Sounds like</span>
      <ul role="list" aria-label={`Whom ${who.name} sounds like`} className="m-0 list-none overflow-hidden rounded-[12px] border border-edge-strong p-0">
        {[{ id: 'own', name: 'Me', sample: undefined }, ...voices].map((v) => (
          <li key={v.id} className={cn('flex items-center gap-1 border-b border-line pr-1 last:border-b-0', v.id === now && 'bg-raised')}>
            <button type="button" aria-pressed={v.id === now} disabled={off || (!!boxless && v.id !== 'own')} onClick={() => { if (v.id !== now) void store.whose(who.id, v.id); }}
              className="flex min-h-12 min-w-0 flex-1 cursor-pointer items-center gap-3 border-0 bg-transparent px-3.5 text-left text-[15px] text-ink disabled:cursor-not-allowed disabled:opacity-50">
              <span aria-hidden="true" className={cn('size-4 flex-none rounded-full border', v.id === now ? 'border-[5px] border-ink' : 'border-edge-strong')} />
              <span className="min-w-0 [overflow-wrap:anywhere]">{v.name}</span>
            </button>
            {v.sample && <PlayButton path={v.sample} label={`a sample of ${v.name}`} disabled={off} className="size-11 border-transparent" />}
          </li>
        ))}
      </ul>
      {boxless && <p role="alert" className="m-0 text-[13px] leading-normal text-warn">{boxless === 'broken' ? 'The other voices on your Mac have to be put right first' : 'The other voices are not on your Mac any more'}, so no line can be made in {who.as ? 'this one' : 'one'}. Tell whoever gave you the link{who.as && ', or choose Me'}.</p>}
      {who.as && !boxless && <p role="status" className="m-0 text-[13px] leading-normal text-sub">{who.making
        ? `Your Mac is making ${plural(who.making.lines, 'line')} in ${voice}${who.making.about ? `, about ${inWords(who.making.about)}` : ''}. You can go on meanwhile.`
        : 'Your Mac says your lines again in this voice. How you act them stays yours.'}</p>}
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
