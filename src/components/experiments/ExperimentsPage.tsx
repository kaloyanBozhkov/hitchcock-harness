'use client';
// Experiments: every test where one shot was made again in two or three ways, newest first.
// Each row: the title, the question in one line, the date, the film and shot, the status, the total cost and the
// winner, and a quiet "Waiting for you" when a card of its film waits on it. Read from `<experiments folder>/<id>/experiment.json` (src/server/experiments.ts); nothing here writes.
import Link from 'next/link';
import type { ExperimentList, ExperimentRow } from '@/server/experiments';
import { Header } from '@/components/shell/Header';
import { StepIntro } from '@/components/intro/StepIntro';
import { Loading, PageBody, StageTitle } from '@/components/shell/StageTitle';
import { Card } from '@/components/shell/atoms';
import { IconChevronRight } from '@/components/shell/icons';
import { fmtDate } from '@/components/lib/format';
import { useJson } from '@/components/pages/postCommon';
import { Status, useFilmTitle } from './common';
import { useExperimentsContext } from './ExperimentsAlma';
import { listContext } from './context';

function Row({ e, film }: { e: ExperimentRow; film?: string }) {
  const where = [fmtDate(e.date), [film, e.shot].filter(Boolean).join(' · ')].filter(Boolean).join(' · ');
  return (
    <Link href={`/experiments/${encodeURIComponent(e.id)}`}
      className="group grid grid-cols-[minmax(0,1fr)_auto] items-center gap-x-4 gap-y-2 border-t border-line px-4 py-3.5 text-ink no-underline transition-colors first:border-t-0 hover:bg-raised max-[760px]:grid-cols-1">
      <div className="flex min-w-0 flex-col gap-1">
        <span className="truncate text-[13.5px] font-medium" title={e.title}>{e.title}</span>
        {e.broken ? (
          <span className="truncate text-[12.5px] text-mute" title={e.detail ?? e.broken}>Could not read this one: {e.broken}</span>
        ) : e.question ? (
          <span className="truncate text-[12.5px] text-sub" title={e.question}>{e.question}</span>
        ) : null}
        {where && <span className="truncate text-[12px] text-mute">{where}</span>}
      </div>
      <div className="flex flex-none flex-wrap items-center justify-end gap-x-4 gap-y-1.5 text-[12.5px] max-[760px]:justify-start">
        {/* a card of its film waits for the user on it (a still to approve, a go): answered on its page */}
        {!!e.waiting && (
          <span data-exp-waiting={e.waiting} className="inline-flex flex-none items-center gap-1.5 whitespace-nowrap text-ink duration-200 animate-in fade-in motion-reduce:animate-none">
            <span aria-hidden="true" className="box-border size-[7px] flex-none rounded-full border-[1.5px] border-ink bg-bg" />
            {e.waiting === 1 ? 'Waiting for you' : `${e.waiting} waiting for you`}
          </span>
        )}
        {e.winnerName && <span className="max-w-[260px] truncate text-sub" title={`Winner: ${e.winnerName}`}>Winner: <span className="text-ink">{e.winnerName}</span></span>}
        {(e.cost || e.expected) && (
          <span className="whitespace-nowrap tabular-nums text-sub">
            {e.cost && (e.made ? e.cost : `${e.cost} expected`)}
            {e.expected && <span className="text-mute">{e.cost ? ' + ' : ''}{e.expected} expected</span>}
          </span>
        )}
        <Status status={e.status} />
        <IconChevronRight size={14} className="text-mute transition-transform group-hover:translate-x-0.5 max-[760px]:hidden" />
      </div>
    </Link>
  );
}

export function ExperimentsPage() {
  const { data, error } = useJson<ExperimentList>('/api/experiments');
  const filmTitle = useFilmTitle();
  // what Alma is told about this page with every message (ExperimentsAlma.tsx)
  useExperimentsContext(listContext(data, filmTitle));
  return (
    <>
      <Header crumbs={[{ label: 'Experiments' }]} meta="The same shot made in different ways, side by side" phoneSub="The same shot made in different ways" />
      <PageBody wide>
        <StageTitle kicker="Hitchcock Harness · across all films" title="Experiments"
          sub="Each experiment makes one shot again in two or three ways, to see which way gives the result you want. The newest is first." />
        <StepIntro step="experiments" />
        {!data ? (
          <Loading error={error ?? 'Reading the experiments…'} />
        ) : !data.items.length ? (
          <Card dashed className="px-4 py-6 text-[13px] leading-normal text-sub duration-200 animate-in fade-in motion-reduce:animate-none">
            {data.note ?? 'No experiments yet.'} {data.note && data.note !== 'No experiments yet.' ? 'It is' : 'They are kept in'} <span className="break-all font-mono text-[12px] text-ink-3">{data.root}</span>.
          </Card>
        ) : (
          <Card className="overflow-hidden duration-200 animate-in fade-in motion-reduce:animate-none">
            {data.items.map((e) => <Row key={e.id} e={e} film={filmTitle(e.film)} />)}
          </Card>
        )}
      </PageBody>
    </>
  );
}
