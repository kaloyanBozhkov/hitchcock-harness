'use client';
// A line the owner speaks: its words, large, and under them one row to record, stop, listen and record again, with where the
// line stands in words. While one records, every other button of the page is off.
import type { RecordCharacter, RecordLine } from '@/server/record/state';
import { ListenButton, pauseSound } from '@/components/media/Sound';
import { cn } from '@/lib/utils';
import { isMic, MicNote, Tap, Words } from './parts';
import type { Recorder, RecorderState } from './recorder';
import type { Pending, RecordStore } from './useRecord';
import { useRunning } from './useRecorder';

const clock = (s: number) => `${Math.floor(s / 60)}:${String(s % 60).padStart(2, '0')}`;

/** What Listen plays of a line, and how long it is: the one place that says so. The recording as it came, for now; a cleaned one
 *  (#225) would be chosen here. */
export const heardOf = (line: RecordLine, pending?: Pending): { path: string; seconds: number } | undefined =>
  (pending ? { path: pending.url, seconds: pending.seconds } : line.recording);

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

/** Where the line stands, in one sentence. */
function standing(line: RecordLine, pending: Pending | undefined, mic: RecorderState, filing: boolean): { text: string; bad?: true } | undefined {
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
  const kept = line.kept ? ' The one before stays in the film.' : '';
  switch (line.step) {
    case 'todo': return line.words ? undefined : { text: 'Only a sound: it is not recorded here.' };
    case 'recorded': return { text: `Recorded.${full}` };
    case 'sent': return { text: filing ? 'Sent. Your Mac is putting it in.' : 'Sent.' };
    case 'in': return { text: 'In the film.' };
    case 'words': return { text: `Not used: you said it in other words. Record it again.${kept}`, bad: true };
    case 'nothing': return { text: `Not used: no words were heard in it. Record it again.${kept}`, bad: true };
    case 'failed': return { text: 'Not in the film yet: your Mac could not put it in. The recording is safe.', bad: true };
    case 'cut': return { text: 'Not finished: the app stopped before this line’s turn. The recording is safe.', bad: true };
  }
}

export function OwnLine({ line, n, who, recorder, mic, store, old }: { line: RecordLine; n: number; who: RecordCharacter; recorder: Recorder; mic: RecorderState; store: RecordStore; /** The list is older than the script. */ old: boolean }) {
  const pending = store.pending.get(line.id);
  const mine = mic.line === line.id && mic.phase !== 'idle';
  const off = mic.phase !== 'idle';
  const filing = !!store.view?.sheet?.filing;
  const at = standing(line, pending, mic, filing);
  const sound = pending?.state === 'refused' ? undefined : heardOf(line, pending);
  const record = () => { pauseSound(); void recorder.start(line.id); };
  const about = `line ${n}, ${who.name}`;
  return (
    <li data-line={line.id} data-own="" data-step={pending?.state ?? line.step} className="flex flex-col gap-1 border-l-2 border-ink px-4 py-3">
      <span className="text-[13px] leading-snug text-sub [overflow-wrap:anywhere]"><span className="sr-only">Your line. </span><span className="tabular-nums">{n}</span> · <span className="font-medium text-ink-2">{who.name}</span>{line.feeling && ` · ${line.feeling}`}</span>
      <p lang={who.language} dir="auto" className="m-0 text-[20px] leading-[1.4] text-ink [overflow-wrap:anywhere]"><Words line={line} /></p>
      {line.was !== undefined && !pending && <p className="m-0 mt-1 text-[15px] leading-normal text-sub [overflow-wrap:anywhere]"><span className="text-ink-2">The words changed.</span> You recorded: “{line.was}”</p>}
      {line.heard !== undefined && !pending && <p className="m-0 mt-1 text-[15px] leading-normal text-sub [overflow-wrap:anywhere]"><span className="text-ink-2">You said:</span> “{line.heard}”</p>}
      {line.words && (
        <div className="mt-2 flex flex-wrap items-center gap-2">
          {mine ? (
            <>
              <Tap disabled={mic.phase !== 'recording'} onClick={recorder.stop} aria-label={`Stop recording ${about}`} className="border-bad bg-bad px-6 text-bg hover:bg-bad"><Mark stop />Stop</Tap>
              {mic.phase === 'recording' && <Meter recorder={recorder} />}
            </>
          ) : (
            <>
              {sound && <ListenButton path={sound.path} seconds={sound.seconds} label={about} disabled={off} />}
              {pending?.state === 'failed' && <Tap primary disabled={off} onClick={() => void store.again(line.id)}>Try again</Tap>}
              {!pending && (line.step === 'failed' || line.step === 'cut') && !old && <Tap disabled={off || filing} onClick={() => void store.send()}>Try again</Tap>}
              {pending?.state !== 'saving' && <Tap disabled={off} onClick={record} aria-label={`${sound ? 'Record again' : 'Record'} ${about}`} className={cn(!sound && 'px-6')}><Mark />{sound ? 'Again' : 'Record'}</Tap>}
            </>
          )}
        </div>
      )}
      <p role="status" className={cn('m-0 text-[13px] leading-normal empty:hidden', at?.bad ? 'text-bad' : 'text-sub')}>{at?.text}</p>
      {mic.line === line.id && isMic(mic.problem) && <MicNote problem={mic.problem} onTry={record} />}
    </li>
  );
}
