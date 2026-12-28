'use client';
// A line the owner speaks: its words, large, and under them one row to record, stop, listen and record again, with where the
// line stands in words; and, when they said it otherwise, both versions and the question which one stays. While one records, every other button of the page is off.
import { useState } from 'react';
import type { RecordCharacter, RecordLine } from '@/server/record/state';
import { ListenButton, pauseSound, switchSound, usePlaying } from '@/components/media/Sound';
import { cn } from '@/lib/utils';
import { differ, type Piece } from './differ';
import { LineSoundChoice } from './HowItSounds';
import { Choice, isMic, MicNote, Tap, Words } from './parts';
import type { Recorder, RecorderState } from './recorder';
import type { Pending, RecordStore } from './useRecord';
import { useRunning } from './useRecorder';

const clock = (s: number) => `${Math.floor(s / 60)}:${String(s % 60).padStart(2, '0')}`;

type Which = 'before' | 'after';
const WHICH = [['before', 'Before'], ['after', 'After']] as const;
/** What Listen plays of a line, and how long it is: the one place that says so. The recording before or after its edit, equally
 *  loud and equally long, once the Mac has made them; until then, or without them, as it came. A higher voice (#223) would be
 *  in `after`, too. */
export const heardOf = (line: RecordLine, pending: Pending | undefined, which: Which): { path: string; seconds: number } | undefined => {
  if (pending) return { path: pending.url, seconds: pending.seconds };
  return line.sound?.state === 'ready' ? { path: line.sound[which], seconds: line.sound.seconds } : line.recording;
};

/** The seconds and how loud it is, drawn apart from the page. */
function Meter({ recorder }: { recorder: Recorder }) {
  const { seconds, level } = useRunning(recorder);
  return (
    <span className="flex min-w-0 flex-1 items-center gap-3">
      <span role="timer" className="flex-none font-mono text-[15px] tabular-nums">{clock(seconds)}</span>
      <span aria-hidden="true" data-level={level.toFixed(2)} className="h-1.5 min-w-0 flex-1 overflow-hidden rounded-full bg-edge">
        <span className="block h-full origin-left rounded-full bg-bad" style={{ transform: `scaleX(${level})` }} />
      </span>
    </span>
  );
}

const Mark = ({ stop }: { stop?: boolean }) => <span aria-hidden="true" className={cn('size-3 flex-none', stop ? 'rounded-[2px] bg-bg' : 'rounded-full bg-bad')} />;

const Said = ({ pieces }: { pieces: Piece[] }) => pieces.map((p, i) => <span key={i} className={cn(p.differs ? 'font-medium text-ink' : 'text-sub')}>{i > 0 && ' '}{p.text}</span>);

/** "You said it differently": the script's words and theirs, the ones that differ brighter, and what to do besides
 *  recording it again, whose button stays where it always is. The answer can be changed until it is sent. */
function Asked({ line, about, off, onAnswer }: { line: RecordLine; about: string; off: boolean; onAnswer: (answer: 'mine' | 'script') => void }) {
  const [script, theirs] = differ(line.words, line.heard ?? '');
  const choice = (on: boolean) => cn('w-full justify-start rounded-[12px] px-4 text-left whitespace-normal', on && 'border-ink bg-raised');
  return (
    <div role="group" aria-label={`What you said differently, ${about}`} className="mt-2 flex flex-col gap-2 rounded-[9px] border border-edge-strong p-3">
      <dl className="m-0 grid grid-cols-[auto_1fr] gap-x-3 gap-y-1.5 text-[15px] leading-normal [overflow-wrap:anywhere]">
        <dt className="text-[13px] leading-[22px] text-sub">The script</dt><dd className="m-0" dir="auto"><Said pieces={script} /></dd>
        <dt className="text-[13px] leading-[22px] text-sub">You said</dt><dd className="m-0" dir="auto"><Said pieces={theirs} /></dd>
      </dl>
      <Tap disabled={off} aria-pressed={line.step === 'mine'} onClick={() => onAnswer('mine')} className={choice(line.step === 'mine')}>Keep my words</Tap>
      {!line.another && <Tap disabled={off} aria-pressed={line.step === 'said'} onClick={() => onAnswer('script')} className={choice(line.step === 'said')}>I did say the script</Tap>}
    </div>
  );
}

/** Where the line stands, in one sentence. */
function standing(line: RecordLine, pending: Pending | undefined, mic: RecorderState, filing: boolean, old: boolean): { text: string; bad?: true } | undefined {
  if (mic.line === line.id) {
    if (mic.phase === 'asking') return { text: 'Waiting for the microphone…' };
    if (mic.phase === 'recording') return { text: 'Recording. Say the line, then press Stop.' };
    if (mic.phase === 'stopping') return { text: 'Stopping…' };
    if (mic.problem === 'silent') return { text: 'I heard nothing. Record it again.', bad: true };
    if (mic.problem === 'cut') return { text: 'That recording was cut off. Record it again.', bad: true };
  }
  if (pending?.state === 'saving') return { text: 'Saving…' };
  if (pending?.state === 'failed') return { text: `Not saved: ${pending.why} The recording stays here until you close the page.`, bad: true };
  if (pending) return { text: pending.why ?? 'Record it again.', bad: true };
  const full = mic.line === line.id && mic.full ? ' It stopped by itself at 3 minutes.' : '';
  const good = line.sound?.state === 'ready' && line.sound.rating === 'good' ? ' A good recording.' : '';
  const stays = line.stays ? ' Until then the one before stays in the film.' : '';
  switch (line.step) {
    case 'todo': return line.words ? undefined : { text: 'Only a sound: it is not recorded here.' };
    case 'recorded': return { text: `Recorded.${line.unchecked ? ' Your Mac could not listen to it now: the words are checked when you send.' : ''}${good}${full}` };
    case 'listening': return { text: `Listening to it… You can go on with the next line.${full}` };
    case 'right': return { text: line.yours ? 'Your words are in the script now. Send it: you need not record it again.' : `That’s the line.${good}${full}` };
    case 'mine': return { text: 'Your words will stand. The script changes to them after you send.' };
    case 'said': return { text: 'It goes in as you said it.' };
    case 'kept': return { text: 'Your words are kept. The script is being changed to them, and you need not record it again.' };
    case 'sent': return { text: filing ? 'Sent. Your Mac is putting it in.' : 'Sent.' };
    case 'in': return { text: line.film === 'changing' ? 'In the film. Your Mac is changing how it sounds there.' : line.film ? `In the film, still as it sounded before.${old ? ' It changes when the new list is here.' : ''}` : 'In the film.' };
    case 'words': return { text: `${line.another ? 'You said something else.' : 'You said it differently.'} What do you want to do?${stays}`, bad: true };
    case 'nothing': return { text: `No words were heard in it. Record it again.${stays}`, bad: true };
    case 'failed': return { text: 'Not in the film yet: your Mac could not put it in. The recording is safe.', bad: true };
    case 'cut': return { text: 'Not finished: the app stopped before this line’s turn. The recording is safe.', bad: true };
  }
}

export function OwnLine({ line, n, who, recorder, mic, store, old }: { line: RecordLine; n: number; who: RecordCharacter; recorder: Recorder; mic: RecorderState; store: RecordStore; /** The list is older than the script. */ old: boolean }) {
  const pending = store.pending.get(line.id);
  const mine = mic.line === line.id && mic.phase !== 'idle';
  const off = mic.phase !== 'idle';
  /** The button is there, and a press has to wait: the microphone comes or goes, or the last recording is on its way up. */
  const waits = mine ? mic.phase !== 'recording' : pending?.state === 'saving';
  const filing = !!store.view?.sheet?.filing;
  const at = standing(line, pending, mic, filing, old);
  const [which, setWhich] = useState<Which>('after');
  // the recording as it came plays on to its end, also when the Mac has the other two ready meanwhile
  const asItCame = usePlaying(line.recording?.path ?? '') && !pending;
  const sound = pending?.state === 'refused' ? undefined : asItCame ? line.recording : heardOf(line, pending, which);
  const made = !pending && !asItCame && line.sound?.state === 'ready' ? line.sound : undefined;
  const verdict = made && made.rating !== 'good' && line.step !== 'in' && line.step !== 'nothing' ? made : undefined;
  const record = () => { pauseSound(); void recorder.start(line.id); };
  const about = `line ${n}, ${who.name}`;
  const asks = !pending && !mine && (line.step === 'words' || line.step === 'mine' || line.step === 'said');
  return (
    <li data-line={line.id} data-own="" data-step={pending?.state ?? line.step} className="flex flex-col gap-1 border-l-2 border-ink px-4 py-3">
      <span className="text-[13px] leading-snug text-sub [overflow-wrap:anywhere]"><span className="sr-only">Your line. </span><span className="tabular-nums">{n}</span> · <span className="font-medium text-ink-2">{who.name}</span>{line.feeling && ` · ${line.feeling}`}</span>
      <p lang={who.language} dir="auto" className="m-0 text-[20px] leading-[1.4] text-ink [overflow-wrap:anywhere]"><Words line={line} /></p>
      {line.was !== undefined && !pending && <p className="m-0 mt-1 text-[15px] leading-normal text-sub [overflow-wrap:anywhere]"><span className="text-ink-2">The words changed.</span> You recorded: “{line.was}”</p>}
      {line.step === 'kept' && !pending && <p className="m-0 mt-1 text-[15px] leading-normal text-sub [overflow-wrap:anywhere]"><span className="text-ink-2">Your words:</span> “{line.heard}”</p>}
      {line.words && (
        <div className="mt-2 flex flex-wrap items-center gap-2">
          {!mine && sound && <ListenButton path={sound.path} seconds={sound.seconds} label={about} disabled={off} />}
          {!mine && pending?.state === 'failed' && <Tap primary disabled={off} onClick={() => void store.again(line.id)}>Try again</Tap>}
          {!mine && !pending && (line.step === 'failed' || line.step === 'cut') && !old && <Tap disabled={off || filing} onClick={() => void store.send()}>Try again</Tap>}
          {/* one button from Record to Stop and back, never `disabled` while it has the focus: a screen reader stays on it */}
          <Tap key="record" disabled={off && !mine} aria-disabled={waits || undefined} onClick={waits ? undefined : mine ? recorder.stop : record}
            aria-label={`${mine ? 'Stop recording' : sound ? 'Record again' : 'Record'} ${about}`}
            className={cn('aria-disabled:cursor-not-allowed aria-disabled:opacity-50', mine ? 'border-bad bg-bad px-6 text-bg hover:bg-bad' : !sound && 'px-6')}><Mark stop={mine} />{mine ? 'Stop' : asks || verdict?.rating === 'again' ? 'Record again' : sound ? 'Again' : 'Record'}</Tap>
          {!mine && !pending && line.film === 'old' && !old && <Tap disabled={off || filing} onClick={() => void store.sound({ line: line.id }, line.how)}>Try again</Tap>}
          {mine && mic.phase === 'recording' && <Meter recorder={recorder} />}
        </div>
      )}
      {!mine && !pending && line.recording && (
        <div className="mt-1 flex flex-wrap items-center gap-x-2 gap-y-1.5">
          {made && (line.how !== 'raw' || line.pitch !== 0) && (
            <Choice name={`What you hear of ${about}`} options={WHICH} value={which} off={off} className="flex-none"
              onPick={(w) => { switchSound(made[which], made[w]); setWhich(w); }} />
          )}
          {/* there all the time, so that a screen reader says it when its words come */}
          <span role="status" className="text-[13px] text-sub empty:sr-only">{!made && !asItCame && line.sound?.state === 'preparing' ? 'Preparing the sound…' : ''}</span>
          <LineSoundChoice line={line} who={who} about={about} store={store} off={off || !!store.view?.sheet?.unread} />
        </div>
      )}
      <p role="status" className={cn('m-0 text-[13px] leading-normal', at?.bad ? 'text-bad' : 'text-sub')}>{at?.text}</p>
      <p role="status" className="m-0 text-[13px] leading-normal text-ink-2 empty:sr-only">{!mine && verdict ? `${verdict.words}${verdict.rating === 'again' ? ' Or send it as it is.' : ''}` : ''}</p>
      {asks && <Asked line={line} about={about} off={off || filing} onAnswer={(a) => void store.answer(line.id, a)} />}
      {mic.line === line.id && isMic(mic.problem) && <MicNote problem={mic.problem} onTry={record} />}
    </li>
  );
}
