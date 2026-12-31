'use client';
// The Workshop: every model of the library, made with Alma outside any film, the newest round first. Each card: its
// front picture, name, style and status, the newest version's checks in one line, and "Waiting for you" when that version
// needs the owner. New model opens the form. Discarded models are folded away at the foot, and the switch that lets the
// owner's own assistant approve for them stands there. Read from /api/workshop.
import Link from 'next/link';
import { useState } from 'react';
import type { WorkshopList, WorkshopRow } from '@/server/workshop/view';
import { Header } from '@/components/shell/Header';
import { StepIntro } from '@/components/intro/StepIntro';
import { Loading, PageBody, StageTitle } from '@/components/shell/StageTitle';
import { Btn, Card } from '@/components/shell/atoms';
import { Reveal } from '@/components/shell/Reveal';
import { IconChevronDown, IconPlus } from '@/components/shell/icons';
import { fmtDate } from '@/components/lib/format';
import { euros, standing, verdict } from '@/lib/workshop';
import { cn } from '@/lib/utils';
import { AssistantSwitch } from './AssistantSwitch';
import { LostLine, modelFileUrl, StatusChip, useFresh, VerdictLine } from './common';
import { listContext } from './context';
import { NewModel } from './NewModel';
import { useWorkshopContext } from './useWorkshopContext';

function ModelCard({ m, styles, dim }: { m: WorkshopRow; styles: WorkshopList['styles']; dim?: boolean }) {
  const style = styles.find((s) => s.id === m.style)?.name ?? m.style;
  const waits = (m.waits || !!m.paid) && !dim;
  // an older version approved, with a newer one there: said in words, and it is no longer the owner's turn
  const older = m.status === 'in review' && !m.waits && m.approved !== null;
  const facts = [style, m.type === 'prop' ? 'prop' : '', m.v ? `v${m.v}` : 'no version yet', m.approved && (m.approved !== m.v || m.status === 'draft') ? `v${m.approved} approved` : '', m.status === 'draft' && m.v ? `v${m.v + 1} being made` : '', fmtDate(m.at)].filter(Boolean).join(' · ');
  return (
    <Link href={`/workshop/${m.id}`} data-model={m.id}
      className={cn('group flex min-w-0 flex-col overflow-hidden rounded-[10px] border border-edge bg-panel text-ink no-underline transition-colors hover:border-edge-strong', dim && 'opacity-70')}>
      <span className="relative block aspect-square w-full border-b border-line bg-tile">
        {m.picture ? (
          // eslint-disable-next-line @next/next/no-img-element
          <img src={modelFileUrl(m.id, m.picture, 640)} alt={`${m.name}, v${m.v}, from the front`} loading="lazy" className="absolute inset-0 size-full object-cover" />
        ) : (
          <span className="absolute inset-0 flex items-center justify-center px-4 text-center text-[12.5px] leading-normal text-mute">{m.v ? `v${m.v} has no picture` : m.paid ? 'Not made yet' : 'No version yet'}</span>
        )}
        <StatusChip status={older ? 'approved' : m.status} className="absolute left-2.5 top-2.5 bg-bg/85 backdrop-blur" />
      </span>
      <span className="flex min-w-0 flex-col gap-1.5 px-3.5 pb-3.5 pt-3">
        <span className="line-clamp-2 text-[14px] font-medium leading-snug [overflow-wrap:anywhere]" title={m.name}>{m.name}</span>
        <span className="truncate text-[12px] text-sub" title={facts}>{facts}</span>
        {m.v && <VerdictLine v={verdict(m.gates)} className="text-[12px] leading-snug" />}
        {older && <span className="text-[12px] leading-snug text-ink-2">{standing({ newest: m.v, approved: m.approved ?? undefined, waits: false, rounds: m.rounds }).bar}</span>}
        {m.forYou && m.approved && <span data-for-you="" className="text-[12px] leading-snug text-ink-2 [overflow-wrap:anywhere]">{m.approved === m.v ? 'Approved' : `v${m.approved} approved`} by {m.forYou}, for you</span>}
        {m.notReady && <span data-not-ready="" className="text-[12px] leading-snug text-bad">Not ready: {m.notReady}</span>}
        {!!m.paid && <span data-paid={m.paid.n} className="text-[12px] leading-snug text-ink-2">{m.paid.n === 1 ? 'A price' : `${m.paid.n} prices`} to answer: {euros(m.paid.eur)}</span>}
        {waits && (
          <span className="inline-flex items-center gap-1.5 text-[12.5px] font-medium">
            <span aria-hidden="true" className="box-border size-[7px] flex-none rounded-full border-[1.5px] border-ink bg-bg" />Waiting for you
          </span>
        )}
      </span>
    </Link>
  );
}

const GRID = 'grid grid-cols-[repeat(auto-fill,minmax(210px,1fr))] gap-3 max-[760px]:grid-cols-2 max-[760px]:gap-2.5 max-[420px]:grid-cols-1';

export function WorkshopPage() {
  const { data, error, lost, again } = useFresh<WorkshopList>('/api/workshop');
  const [making, setMaking] = useState(false);
  const [showOld, setShowOld] = useState(false);
  useWorkshopContext(listContext(data), 'Ask Alma about a model…');
  const open = making && !!data && !data.blocked;
  return (
    <>
      <Header crumbs={[{ label: 'Workshop' }]} meta="Characters for Blender films, made outside any film" phoneSub="Characters for Blender films" />
      <PageBody wide>
        <StageTitle kicker="Hitchcock Harness · across all films" title="Workshop"
          sub="Characters made with Alma, one version at a time. Look at each version, send notes, and approve the one your Blender films may use."
          right={data && !data.blocked && !open && <Btn primary onClick={() => setMaking(true)}><IconPlus size={13} />New model</Btn>} />
        <StepIntro step="workshop" />
        <LostLine lost={lost} />
        {data?.blocked && <p role="status" data-blocked="" className="m-0 max-w-[720px] rounded-[9px] border border-dashed border-edge-strong px-4 py-3 text-[12.5px] leading-normal text-sub">New models can’t be made now. {data.blocked}</p>}
        <Reveal open={open}>{data && <NewModel list={data} onClose={() => setMaking(false)} />}</Reveal>
        {!data ? (
          <Loading error={error ?? 'Reading the Workshop…'} />
        ) : !data.models.length ? (
          <Card dashed className="px-4 py-6 text-[13px] leading-normal text-sub duration-200 animate-in fade-in motion-reduce:animate-none">
            {data.note ?? 'No models yet.'} {!data.blocked && 'Press New model, and say who it is in a line or two. '}Models are kept in <span className="break-all font-mono text-[12px] text-ink-3">{data.root}</span>.
          </Card>
        ) : (
          <div className={cn(GRID, 'duration-200 animate-in fade-in motion-reduce:animate-none')}>{data.models.map((m) => <ModelCard key={m.id} m={m} styles={data.styles} />)}</div>
        )}
        {!!data?.unreadable.length && (
          <Card dashed data-unreadable={data.unreadable.join()} className="px-4 py-3.5 text-[13px] leading-normal text-sub">
            {data.unreadable.length === 1 ? 'One model could not be read' : `${data.unreadable.length} models could not be read`}: {data.unreadable.map((n) => <span key={n} className="mr-2 font-mono text-[12px] text-ink-3">{n}</span>)}
            <span className="block">Its meta.json is broken. Nothing is lost: ask Alma to look at it.</span>
          </Card>
        )}
        {!!data?.discarded.length && (
          <div className="flex flex-col">
            <button type="button" aria-expanded={showOld} onClick={() => setShowOld((v) => !v)}
              className="-mx-1 flex w-fit cursor-pointer items-center gap-1.5 rounded-md border-0 bg-transparent px-1 py-1.5 text-[12.5px] font-medium text-sub transition-colors hover:text-ink">
              <IconChevronDown size={13} className={cn('transition-transform duration-200', showOld ? 'rotate-0' : '-rotate-90')} />Discarded · {data.discarded.length}
            </button>
            <Reveal open={showOld}><div className={cn(GRID, 'pt-2')}>{data.discarded.map((m) => <ModelCard key={m.id} m={m} styles={data.styles} dim />)}</div></Reveal>
          </div>
        )}
        {data && !data.note && <AssistantSwitch list={data} again={again} />}
      </PageBody>
    </>
  );
}
