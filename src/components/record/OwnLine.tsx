'use client';
// A line the owner speaks: its words, large, and under them one row to record, stop, listen and record again, with where the
// line stands in words; and, when they said it otherwise, both versions and the question which one stays. While one records, every other button of the page is off.
import { useState } from 'react';
import type { LineSound } from '@/server/record/hear';
import type { RecordCharacter, RecordLine, Spoken } from '@/server/record/state';
import { hush, ListenButton, switchSound, usePlaying } from '@/components/media/Sound';
import { cn } from '@/lib/utils';
import { speltByEar } from './alike';
import { differ, type Piece } from './differ';
import { heardOf, type Which } from './heard';
import { LineSoundChoice } from './HowItSounds';
import { Choice, isMic, LIT, MicNote, Tap, Words } from './parts';
import type { Recorder, RecorderState } from './recorder';
import type { Pending, RecordStore } from './useRecord';
import { useRunning } from './useRecorder';

const clock = (s: number) => `${Math.floor(s / 60)}:${String(s % 60).padStart(2, '0')}`;

const WHICH = [['before', 'Before'], ['after', 'After']] as const;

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
 *  recording it again, whose button stays where it always is. Under the answer that was pressed: what will happen. It can be
 *  changed or taken back until it is sent. `alike`: only a name is spelt otherwise, as it sounds, so they most likely said it. */
function Asked({ line, about, alike, off, onAnswer }: { line: RecordLine; about: string; alike: boolean; off: boolean; onAnswer: (answer: 'mine' | 'script' | 'none') => void }) {
  const [script, theirs] = differ(line.words, line.heard ?? '');
  const mine = { answer: 'mine', step: 'mine', word: 'Change the script to my words', then: `After you send, this line of the script becomes: “${line.heard}”` } as const;
  const said = { answer: 'script', step: 'said', word: 'I did say the script', then: 'After you send, it goes into the film as you said it, and the script stays as it is.' } as const;
  const choice = (on: boolean) => cn('w-full justify-start rounded-[12px] px-4 text-left whitespace-normal', on && 'border-ink bg-raised');
  return (
    <div role="group" aria-label={`What you said differently, ${about}`} className="mt-2 flex flex-col gap-2 rounded-[9px] border border-edge-strong p-3">
      <dl className="m-0 grid grid-cols-[auto_1fr] gap-x-3 gap-y-1.5 text-[15px] leading-normal [overflow-wrap:anywhere]">
        <dt className="text-[13px] leading-[22px] text-sub">The script</dt><dd className="m-0" dir="auto"><Said pieces={script} /></dd>
        <dt className="text-[13px] leading-[22px] text-sub">You said</dt><dd className="m-0" dir="auto"><Said pieces={theirs} /></dd>
      </dl>
      {(alike ? [said, mine] : [mine, said]).map(({ answer, step, word, then }) => (answer === 'script' && line.another ? null : (
        <div key={answer} className="flex flex-col gap-1">
          <Tap disabled={off} aria-pressed={line.step === step} onClick={() => onAnswer(answer)} className={choice(line.step === step)}>{word}</Tap>
          <div className={cn('flex items-center gap-2 pl-4', line.step !== step && 'sr-only')}>
            <p role="status" className="m-0 min-w-0 flex-1 text-[13px] leading-normal text-sub [overflow-wrap:anywhere]">{line.step === step ? then : ''}</p>
            {/* the button goes with the answer it takes back: a screen reader stays on the one above it */}
            {line.step === step && <Tap disabled={off} aria-label={`Undo: ${word}, ${about}`} className="flex-none px-4"
              onClick={(e) => { e.currentTarget.parentElement?.parentElement?.querySelector('button')?.focus(); onAnswer('none'); }}>Undo</Tap>}
          </div>
        </div>
      )))}
    </div>
  );
}

/** What becomes of the line in the character's other voice, while After is the owner's own as yet. How long it takes stands with the character. */
const otherVoice = ({ making, voiceless, came, unheard }: Ready, voice: string): string => {
  if (making) return `${voice} is still to come. Until then, After plays your own voice.`;
  if (voiceless) return came !== undefined ? `As ${voice} it came out as ${quoted(came)}, so After plays your own voice.` : `After could not be made as ${voice}, and plays your own voice.`;
  return unheard ? `Your Mac could not check what ${voice} says here: listen to it.` : '';
};
type Ready = Extract<LineSound, { state: 'ready' }>;
/** What was heard, inside a sentence: without the full stop of its own. */
const quoted = (words: string): string => `“${words.replace(/\.+$/, '')}”`;

/** What the film has of a line that could not be built as chosen, and After with it: one sentence for both. */
function notAsChosen({ film, came }: RecordLine, voice: string, after: boolean): string {
  if (film === 'kept' && came !== undefined) return `With this sound, ${voice} said ${quoted(came)}: the film keeps the line from before${after ? ', and After plays your own voice' : ''}.`;
  if (film === 'kept') return `The new sound could not be made as ${voice}: the film keeps the line it had in that voice${after ? ', and After plays your own' : ''}.`;
  const too = after ? ', and After plays it too' : '';
  return came !== undefined ? `As ${voice} it came out as ${quoted(came)}, so the film has your own voice here${too}. Try the voice again, or record it again.` : `${voice} could not be made${after ? ': the film' : ' for the film: it'} has your own voice here${too}.`;
}

/** Where the line stands, in one sentence. */
function standing(line: RecordLine, pending: Pending | undefined, mic: RecorderState, filing: boolean, old: boolean, voice: string, after: boolean): { text: string; bad?: true } | undefined {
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
    case 'todo': return line.coming ? { text: 'You said this in your talk. Your Mac is getting it from there.' } : line.ranOn ? { text: 'You said this in your talk, and ran on there without a pause. Record it once more.' } : line.words ? undefined : { text: 'Only a sound: it is not recorded here.' };
    case 'recorded': return { text: `Recorded.${line.unchecked ? ' Your Mac could not listen to it now: the words are checked when you send.' : ''}${good}${full}` };
    case 'listening': return { text: `Listening to it… You can go on with the next line.${full}` };
    case 'right': return { text: line.from ? 'From your talk. Keep it, or record it again.' : line.yours ? 'Your words are in the script now. Send it: you need not record it again.' : `That’s the line.${good}${full}` };
    case 'mine': case 'said': return undefined;            // said under the answer (Asked)
    case 'kept': return { text: 'Your words are kept. The script is being changed to them, and you need not record it again.' };
    case 'sent': return { text: filing ? 'Sent. Your Mac is putting it in.' : 'Sent.' };
    case 'in': return { text: line.film === 'changing' ? 'In the film. Your Mac is changing how it sounds there.' : line.film === 'own' || line.film === 'kept' ? notAsChosen(line, voice, after) : line.film ? `In the film, still as it sounded before.${old ? ' It changes when the new list is here.' : ''}` : line.unheard ? `In the film. Your Mac could not check what ${voice} says there: listen to it.` : 'In the film.' };
    case 'words': return { text: `${line.another ? 'You said something else.' : 'You said it differently.'} What do you want to do?${stays}`, bad: true };
    case 'nothing': return { text: `No words were heard in it. Record it again.${stays}`, bad: true };
    case 'failed': return { text: 'Not in the film yet: your Mac could not put it in. The recording is safe.', bad: true };
    case 'cut': return { text: 'Not finished: the app stopped before this line’s turn. The recording is safe.', bad: true };
  }
}

export function OwnLine({ line, n, who, cast, recorder, mic, store, old, lit }: { line: RecordLine; n: number; who: RecordCharacter; /** The names of the film's characters. */ cast: string[]; recorder: Recorder; mic: RecorderState; store: RecordStore; /** The list is older than the script. */ old: boolean; /** The scene is being played, and is at this line. */ lit: boolean }) {
  const pending = store.pending.get(line.id);
  const mine = mic.line === line.id && mic.phase !== 'idle';
  const off = mic.phase !== 'idle';
  /** The button is there, and a press has to wait: the microphone comes or goes, or the last recording is on its way up. */
  const waits = mine ? mic.phase !== 'recording' : pending?.state === 'saving';
  const filing = !!store.view?.sheet?.filing;
  /** The name of the character's other voice. */
  const voice = store.view?.sheet?.voices?.find((v) => v.id === who.as)?.name ?? 'the other voice';
  const [which, setWhich] = useState<Which>('after');
  // what plays goes on to its end, also when the Mac has the recording, or the two sounds made of it, meanwhile
  const [here, setHere] = useState<Spoken>();
  if (pending && pending.url !== here?.path) setHere({ path: pending.url, seconds: pending.seconds });
  // (After too, while the character's other voice is being made)
  const early = !pending && line.sound?.state === 'ready' && line.sound.making ? line.sound : undefined;
  const [herePlays, itPlays] = [usePlaying(here?.path ?? ''), usePlaying(line.recording?.path ?? '')];
  if (early && early.after !== here?.path && !herePlays) setHere({ path: early.after, seconds: early.seconds });
  const asItCame = pending ? undefined : herePlays && here?.path !== early?.after ? here : itPlays ? line.recording : undefined;
  // without a recording of this page's, what the film has: one that came through the chat
  const sound = pending?.state === 'refused' ? undefined : asItCame ?? heardOf(line, pending, which) ?? line.spoken;
  const made = !pending && !asItCame && line.sound?.state === 'ready' ? line.sound : undefined;
  const voiceless = line.sound?.state === 'ready' && !!line.sound.voiceless;
  const at = standing(line, pending, mic, filing, old, voice, voiceless);
  /** The film's sentence has After in it. */
  const both = line.step === 'in' && (line.film === 'own' || line.film === 'kept' || !!line.unheard);
  /** Something of the line could not be made as chosen: one button for all of it. */
  const missing = !pending && line.film !== 'changing' && line.step !== 'failed' && line.step !== 'cut' && ((!!line.film && !old) || (line.sound?.state === 'ready' && voiceless && line.sound.came === undefined && !!who.as));
  const verdict = made && made.rating !== 'good' && line.step !== 'in' && line.step !== 'nothing' ? made : undefined;
  const record = () => { hush(); void recorder.start(line.id); };
  const about = `line ${n}, ${who.name}`;
  const asks = !pending && !mine && (line.step === 'words' || line.step === 'mine' || line.step === 'said');
  return (
    <li data-line={line.id} data-own="" data-step={pending?.state ?? line.step} aria-current={lit || undefined} className={cn('flex flex-col gap-1 border-l-2 border-ink px-4 py-3', lit && LIT)}>
      <span className="text-[13px] leading-snug text-sub [overflow-wrap:anywhere]"><span className="sr-only">Your line. </span><span className="tabular-nums">{n}</span> · <span className="font-medium text-ink-2">{who.name}</span>{line.feeling && ` · ${line.feeling}`}</span>
      <p lang={who.language} dir="auto" className="m-0 text-[20px] leading-[1.4] text-ink [overflow-wrap:anywhere]"><Words line={line} /></p>
      {line.was !== undefined && !pending && <p className="m-0 mt-1 text-[15px] leading-normal text-sub [overflow-wrap:anywhere]"><span className="text-ink-2">The words changed.</span> You recorded: “{line.was}”</p>}
      {line.step === 'kept' && !pending && <p className="m-0 mt-1 text-[15px] leading-normal text-sub [overflow-wrap:anywhere]"><span className="text-ink-2">Your words:</span> “{line.heard}”</p>}
      {line.words && (
        <div className="mt-2 flex flex-wrap items-center gap-2">
          {!mine && sound && <ListenButton path={sound.path} seconds={sound.seconds} label={about} disabled={off} />}
          {!mine && !sound && line.ranOn && <ListenButton path={line.ranOn.path} seconds={line.ranOn.seconds} label={`${about}, in your talk`} disabled={off} />}
          {!mine && pending?.state === 'failed' && <Tap primary disabled={off} onClick={() => void store.again(line.id)}>Try again</Tap>}
          {!mine && !pending && (line.step === 'failed' || line.step === 'cut') && !old && <Tap disabled={off || filing} onClick={() => void store.send()}>Try again</Tap>}
          {/* one button from Record to Stop and back, never `disabled` while it has the focus: a screen reader stays on it */}
          <Tap key="record" disabled={off && !mine} aria-disabled={waits || undefined} onClick={waits ? undefined : mine ? recorder.stop : record}
            aria-label={`${mine ? 'Stop recording' : sound ? 'Record again' : 'Record'} ${about}`}
            className={cn('aria-disabled:cursor-not-allowed aria-disabled:opacity-50', mine ? 'border-bad bg-bad px-6 text-bg hover:bg-bad' : !sound && 'px-6')}><Mark stop={mine} />{mine ? 'Stop' : asks || verdict?.rating === 'again' ? 'Record again' : sound ? 'Again' : 'Record'}</Tap>
          {!mine && missing && <Tap disabled={off || filing} aria-label={`Try the ${who.as ? 'voice' : 'sound'} again, ${about}`}
            onClick={(e) => { e.currentTarget.parentElement?.querySelector('button')?.focus(); void store.sayAgain(line.id); }}>Try the {who.as ? 'voice' : 'sound'} again</Tap>}
          {mine && mic.phase === 'recording' && <Meter recorder={recorder} />}
        </div>
      )}
      {!mine && !pending && line.recording && (
        <div className="mt-1 flex flex-wrap items-center gap-x-2 gap-y-1.5">
          {made && (line.how !== 'raw' || who.as) && (
            <Choice name={`What you hear of ${about}`} options={WHICH} value={which} off={off} className="flex-none"
              onPick={(w) => { switchSound(made[which], made[w]); setWhich(w); }} />
          )}
          {/* there all the time, so that a screen reader says it when its words come */}
          <span role="status" className="text-[13px] text-sub empty:sr-only">{!made && !asItCame && line.sound?.state === 'preparing' ? 'Preparing the sound…' : ''}</span>
          <LineSoundChoice line={line} who={who} about={about} store={store} off={off || !!store.view?.sheet?.unread} />
        </div>
      )}
      {who.as && <p role="status" className="m-0 text-[13px] leading-normal text-sub empty:sr-only">{!mine && made && !(both && (made.voiceless || made.unheard)) ? otherVoice(made, voice) : ''}</p>}
      <p role="status" className={cn('m-0 text-[13px] leading-normal', at?.bad ? 'text-bad' : 'text-sub')}>{at?.text}</p>
      <p role="status" className="m-0 text-[13px] leading-normal text-ink-2 empty:sr-only">{!mine && verdict ? `${verdict.words}${verdict.rating === 'again' ? ' Or send it as it is.' : ''}` : ''}</p>
      {asks && <Asked line={line} about={about} alike={(who.language ?? 'en') === 'en' && speltByEar(line.words, line.heard ?? '', cast)} off={off || filing} onAnswer={(a) => void store.answer(line.id, a)} />}
      {mic.line === line.id && isMic(mic.problem) && <MicNote problem={mic.problem} onTry={record} />}
    </li>
  );
}
