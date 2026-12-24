'use client';
// A version's checks: the line that says it all, then each check with its word, what it looks at and, when it did not
// pass, what failed and by how much. Every number is a press away. Nothing here turns a failure into a pass.
import { useState } from 'react';
import type { WorkshopVersion } from '@/server/workshop/view';
import { GATE_ABOUT, GATE_WORD, verdict, type Gate, type GateResult, type Measure, type Tone } from '@/lib/workshop';
import { IconChevronDown } from '@/components/shell/icons';
import { Reveal } from '@/components/shell/Reveal';
import { cn } from '@/lib/utils';
import { ToneDot, VerdictLine } from './common';

const TONE_OF: Record<GateResult, Tone> = { pass: 'ok', 'n/a': 'ok', warn: 'warn', fail: 'bad', not_run: 'unknown', unknown: 'unknown' };
/** "joint_collapse" → "joint collapse"; "face.lids_closed" → "face: lids closed" */
const nameWords = (s: string): string => s.replace(/\./g, ': ').replace(/_/g, ' ');
const valueWords = (v: Measure['value']): string => (v === null ? 'not measured' : typeof v === 'number' ? String(Math.round(v * 10_000) / 10_000) : v);

const STATE_WORD: Partial<Record<Measure['state'], string>> = { fail: 'failed', warn: 'past the limit' };

function Numbers({ list }: { list: Measure[] }) {
  return (
    <ul className="m-0 flex list-none flex-col gap-1.5 p-0">
      {list.map((m, i) => (
        <li key={`${m.name}-${i}`} className="flex min-w-0 flex-col text-[12px] leading-snug">
          <span className="flex items-baseline justify-between gap-3">
            <span className="min-w-0 text-ink-3 [overflow-wrap:anywhere]">{nameWords(m.name)}</span>
            <span className={cn('flex-none font-mono text-[11.5px] tabular-nums', m.state === 'fail' ? 'text-bad' : m.state === 'warn' ? 'text-warn' : 'text-ink-2')}>{STATE_WORD[m.state] && <span className="font-sans">{STATE_WORD[m.state]} · </span>}{valueWords(m.value)}</span>
          </span>
          {(m.limit || m.note) && <span className="text-[11.5px] text-mute [overflow-wrap:anywhere]">{[m.limit && m.state !== 'reported' && !/^reported/.test(m.limit) ? `wanted ${m.limit}` : m.limit, m.note].filter(Boolean).join(' · ')}</span>}
        </li>
      ))}
    </ul>
  );
}

function GateRow({ g }: { g: Gate }) {
  // past a limit that does not hold for this kind of model (its author's own weights): said, but the check did pass
  const allowed = g.result === 'pass' ? g.measures.filter((m) => m.state === 'warn').length : 0;
  const wrong = g.measures.filter((m) => m.state === 'fail' || (m.state === 'warn' && !allowed));
  const named = g.failed.filter((f) => !wrong.some((m) => m.name === f));
  const off = g.result === 'n/a';
  const looks = g.title === 'Clip check' ? 'each of its own movements' : GATE_ABOUT[g.key];
  return (
    <li data-gate={g.key} data-result={g.result} className="flex min-w-0 flex-col gap-1.5 border-t border-line py-2 first:border-t-0">
      <span className="flex items-baseline gap-2 text-[12.5px]">
        {off ? <span aria-hidden="true" className="w-2 flex-none text-center text-mute">–</span> : <ToneDot tone={TONE_OF[g.result]} />}
        <span className="flex min-w-0 flex-1 flex-col">
          <span className={off ? 'text-sub' : ''}>{g.title}</span>
          {looks && <span className="text-[11.5px] leading-snug text-mute">{looks}</span>}
        </span>
        <span className={cn('flex-none text-right', g.result === 'fail' ? 'font-medium text-bad' : g.result === 'warn' ? 'max-w-[92px] text-warn' : g.result === 'pass' ? 'text-ink-2' : 'text-sub')}>{GATE_WORD[g.result]}</span>
      </span>
      {allowed > 0 && <span className="ml-4 text-[12px] leading-snug text-sub">{allowed === 1 ? '1 number is' : `${allowed} numbers are`} past the usual limit, which is allowed for this kind of rig.</span>}
      {(named.length > 0 || wrong.length > 0) && (
        <span className="ml-4 flex flex-col gap-1.5 rounded-lg border border-line bg-well px-2.5 py-2">
          {named.map((f) => <span key={f} className="text-[12px] leading-snug text-ink-3 [overflow-wrap:anywhere]">{nameWords(f)}</span>)}
          <Numbers list={wrong} />
        </span>
      )}
    </li>
  );
}

export function Checks({ v }: { v: WorkshopVersion }) {
  const [open, setOpen] = useState(false);
  const gates = v.gates ?? [];
  // the ones that failed first, then the ones past a limit
  const RANK = { fail: 0, warn: 1, ok: 2, reported: 2 };
  const all = gates.flatMap((g) => g.measures.map((m) => ({ ...m, name: `${g.title.toLowerCase()}.${m.name}` }))).sort((a, b) => RANK[a.state] - RANK[b.state]);
  return (
    <div className="flex min-w-0 flex-col gap-2">
      <VerdictLine v={verdict(gates)} className="text-[13.5px] font-medium leading-snug" />
      {v.gatesFromRecord && <span className="text-[12px] leading-snug text-sub">From the model’s own record: there is no review sheet of this version, so no numbers, and the figure check is not known.</span>}
      <ul className="m-0 flex list-none flex-col p-0">{gates.map((g) => <GateRow key={g.key} g={g} />)}</ul>
      {all.length > 0 && (
        <div className="flex flex-col">
          <button type="button" aria-expanded={open} onClick={() => setOpen((x) => !x)}
            className="-mx-1 flex w-fit cursor-pointer items-center gap-1.5 rounded-md border-0 bg-transparent px-1 py-0.5 text-[12.5px] font-medium text-sub transition-colors hover:text-ink">
            <IconChevronDown size={13} className={cn('transition-transform duration-200', open ? 'rotate-0' : '-rotate-90')} />{open ? 'Hide the numbers' : `All ${all.length} numbers`}
          </button>
          <Reveal open={open}><div className="scroll mt-2 max-h-[360px] overflow-y-auto rounded-lg border border-line bg-well px-2.5 py-2"><Numbers list={all} /></div></Reveal>
        </div>
      )}
    </div>
  );
}
