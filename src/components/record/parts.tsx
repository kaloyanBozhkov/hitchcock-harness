'use client';
// Small pieces of the record page, and of a talk's: a note, a button for a finger, a line's words, how loud it is, and what is wrong with the microphone.
import { useState } from 'react';
import type { RecordLine } from '@/server/record/state';
import { Btn } from '@/components/shell/atoms';
import { cn } from '@/lib/utils';
import type { Problem, Recorder } from './recorder';
import { useRunning } from './useRecorder';

export const plural = (n: number, one: string): string => `${n} ${one}${n === 1 ? '' : 's'}`;
export const list = (words: (string | number)[]): string => (words.length > 1 ? `${words.slice(0, -1).join(', ')} and ${words.at(-1)}` : words.join(''));

export function Note({ children, alert, className }: { children: React.ReactNode; alert?: boolean; className?: string }) {
  return <div role={alert ? 'alert' : 'status'} className={cn('flex flex-col items-start gap-3 rounded-[9px] border bg-panel px-4 py-3 text-[15px] leading-normal [overflow-wrap:anywhere]', alert ? 'border-warn/60' : 'border-edge', className)}>{children}</div>;
}

/** The line a scene that plays is at. */
export const LIT = 'bg-raised';

/** At least 44 px high. */
export function Tap({ className, ...rest }: React.ComponentProps<typeof Btn>) {
  return <Btn className={cn('h-auto min-h-11 rounded-full px-3 text-[15px]', className)} {...rest} />;
}

/** One of a few, side by side, for a finger. `name`: what is chosen, for a screen reader. */
export function Choice<T extends string>({ name, options, value, off, onPick, className }: { name: string; options: readonly (readonly [T, string])[]; value: T; off?: boolean; onPick: (v: T) => void; className?: string }) {
  return (
    <span role="group" aria-label={name} className={cn('flex flex-wrap rounded-[24px] border border-edge-strong p-0.5', className)}>
      {options.map(([v, word]) => (
        <button key={v} type="button" aria-pressed={v === value} disabled={off} onClick={() => { if (v !== value) onPick(v); }}
          className={cn('min-h-11 flex-auto cursor-pointer rounded-full border-0 px-2.5 text-[13px] font-medium disabled:cursor-not-allowed disabled:opacity-50', v === value ? 'bg-ink text-bg' : 'bg-transparent text-sub')}>{word}</button>
      ))}
    </span>
  );
}

/** Minutes and seconds, as a clock: 3:05. */
export const clock = (s: number): string => `${Math.floor(s / 60)}:${String(Math.floor(s % 60)).padStart(2, '0')}`;

/** The seconds and how loud it is, drawn apart from the page. */
export function Meter({ recorder, className }: { recorder: Recorder; /** The size of the seconds. */ className?: string }) {
  const { seconds, level } = useRunning(recorder);
  return (
    <span className={cn('flex min-w-0 flex-1 items-center gap-3 text-[15px]', className)}>
      <span role="timer" className="flex-none font-mono tabular-nums">{clock(seconds)}</span>
      <span aria-hidden="true" data-level={level.toFixed(2)} className="h-1.5 min-w-0 flex-1 overflow-hidden rounded-full bg-edge">
        <span className="block h-full origin-left rounded-full bg-bad" style={{ transform: `scaleX(${level})` }} />
      </span>
    </span>
  );
}

/** What a button with the microphone does: the round one records, the square one ends it. */
export const Mark = ({ stop, className }: { stop?: boolean; className?: string }) => <span aria-hidden="true" className={cn('size-3 flex-none', stop ? 'rounded-[2px] bg-bg' : 'rounded-full bg-bad', className)} />;

/** The words, with a written pause and a change of feeling set apart: neither is said. */
export function Words({ line }: { line: RecordLine }) {
  return line.read.split(/(\(beat\)|\[[^\]]*\])/).map((part, i) => (i % 2
    ? <i key={i} className="text-[0.75em] text-sub">{part === '(beat)' ? '(pause)' : `(${part.slice(1, -1)})`}</i>
    : part));
}

function CopyAddress() {
  const [done, setDone] = useState(false);
  return (
    <>
      <code className="select-all text-[13px] text-ink-3 [overflow-wrap:anywhere]">{window.location.href}</code>
      <Tap className="px-4" onClick={() => { void navigator.clipboard?.writeText(window.location.href).then(() => setDone(true)).catch(() => undefined); }}>{done ? 'Copied' : 'Copy the address'}</Tap>
    </>
  );
}

const MIC: Record<Exclude<Problem, 'none' | 'silent' | 'cut'>, string> = {
  refused: 'The microphone is off for this page. In Safari: the page menu in the address bar, Website Settings, Microphone, Allow. Then reload.',
  missing: 'No microphone was found on this device.',
  busy: 'The microphone did not start. Another app may be using it.',
};
/** What stands between the page and the microphone, and what to do. */
export function MicNote({ problem, waits, onTry }: { problem: Exclude<Problem, 'silent' | 'cut'>; /** Sound is in this page that a reload would lose. */ waits?: boolean; onTry: () => void }) {
  if (problem === 'none') return <Note alert><span>There is no microphone to ask for here. Open this page in Safari.</span><CopyAddress /></Note>;
  return <Note alert><span>{waits ? MIC[problem].replace('Then reload.', 'Then press Try again. Don’t reload: something you said is still in this page.') : MIC[problem]}</span><Tap className="px-4" onClick={onTry}>Try again</Tap></Note>;
}
export const isMic = (p: Problem | undefined): p is Exclude<Problem, 'silent' | 'cut'> => p === 'none' || p === 'refused' || p === 'missing' || p === 'busy';
