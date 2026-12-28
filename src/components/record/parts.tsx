'use client';
// Small pieces of the record page: a note, a button for a finger, a line's words, and what is wrong with the microphone.
import { useState } from 'react';
import type { RecordLine } from '@/server/record/state';
import { Btn } from '@/components/shell/atoms';
import { cn } from '@/lib/utils';
import type { Problem } from './recorder';

export const plural = (n: number, one: string): string => `${n} ${one}${n === 1 ? '' : 's'}`;
export const list = (words: (string | number)[]): string => (words.length > 1 ? `${words.slice(0, -1).join(', ')} and ${words.at(-1)}` : words.join(''));

export function Note({ children, alert, className }: { children: React.ReactNode; alert?: boolean; className?: string }) {
  return <div role={alert ? 'alert' : 'status'} className={cn('flex flex-col items-start gap-3 rounded-[9px] border bg-panel px-4 py-3 text-[15px] leading-normal [overflow-wrap:anywhere]', alert ? 'border-warn/60' : 'border-edge', className)}>{children}</div>;
}

/** At least 44 px high. */
export function Tap({ className, ...rest }: React.ComponentProps<typeof Btn>) {
  return <Btn className={cn('h-auto min-h-11 rounded-full px-3 text-[15px]', className)} {...rest} />;
}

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
export function MicNote({ problem, onTry }: { problem: Exclude<Problem, 'silent' | 'cut'>; onTry: () => void }) {
  if (problem === 'none') return <Note alert><span>There is no microphone to ask for here. Open this page in Safari.</span><CopyAddress /></Note>;
  return <Note alert><span>{MIC[problem]}</span><Tap className="px-4" onClick={onTry}>Try again</Tap></Note>;
}
export const isMic = (p: Problem | undefined): p is Exclude<Problem, 'silent' | 'cut'> => p === 'none' || p === 'refused' || p === 'missing' || p === 'busy';
