'use client';
// The Workshop: every model of the library, made with Alma outside any film, the newest round first. Each card: its
// front picture, name, style and status, the newest version's checks in one line, and "Waiting for you" when that version
// needs the owner. New model opens the form. Where the owner has universes (Universes.tsx), a row under the title picks one, and
// the page shows its characters only: those in none are folded at the foot, as discarded ones are. The switch that lets the
// owner's own assistant approve for them stands there too. Read from /api/workshop.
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
import { andWords, universesWith, type Universe } from '@/lib/universe';
import { cn } from '@/lib/utils';
import { pickUniverse, useUniversePick } from '@/components/data/universe';
import { AssistantSwitch } from './AssistantSwitch';
import { LostLine, modelFileUrl, StatusChip, useFresh, VerdictLine, WaitRing } from './common';
import { listContext } from './context';
import { NewModel } from './NewModel';
import { BrokenUniverses, UniverseForm, UniverseHead, UniverseRow, waitsForOwner } from './Universes';
import { useWorkshopContext } from './useWorkshopContext';

/** `inside`: the universes it is in, where the page does not say so already. */
function ModelCard({ m, styles, inside = [], dim }: { m: WorkshopRow; styles: WorkshopList['styles']; inside?: Universe[]; dim?: boolean }) {
  const style = styles.find((s) => s.id === m.style)?.name ?? m.style;
  const waits = waitsForOwner(m) && !dim;
  // an older version approved, with a newer one there: said in words, and it is no longer the owner's turn
  const older = m.status === 'in review' && !m.waits && m.approved !== null;
  const facts = [style, m.type === 'prop' ? 'prop' : '', m.v ? `v${m.v}` : 'no version yet', m.approved && (m.approved !== m.v || m.status === 'draft') ? `v${m.approved} approved` : '', m.status === 'draft' && m.v ? `v${m.v + 1} being made` : '', fmtDate(m.at), andWords(inside.map((u) => u.name))].filter(Boolean).join(' · ');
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
        <span className={cn('text-[12px] text-sub', inside.length ? 'line-clamp-3 leading-snug [overflow-wrap:anywhere]' : 'truncate')} title={facts}>{facts}</span>
        {m.v && <VerdictLine v={verdict(m.gates)} className="text-[12px] leading-snug" />}
        {older && <span className="text-[12px] leading-snug text-ink-2">{standing({ newest: m.v, approved: m.approved ?? undefined, waits: false, rounds: m.rounds }).bar}</span>}
        {m.forYou && m.approved && <span data-for-you="" className="text-[12px] leading-snug text-ink-2 [overflow-wrap:anywhere]">{m.approved === m.v ? 'Approved' : `v${m.approved} approved`} by {m.forYou}, for you</span>}
        {m.notReady && <span data-not-ready="" className="text-[12px] leading-snug text-bad">Not ready: {m.notReady}</span>}
        {!!m.paid && <span data-paid={m.paid.n} className="text-[12px] leading-snug text-ink-2">{m.paid.n === 1 ? 'A price' : `${m.paid.n} prices`} to answer: {euros(m.paid.eur)}</span>}
        {waits && (
          <span className="inline-flex items-center gap-1.5 text-[12.5px] font-medium">
            <WaitRing />Waiting for you
          </span>
        )}
      </span>
    </Link>
  );
}

const GRID = 'grid grid-cols-[repeat(auto-fill,minmax(210px,1fr))] gap-3 max-[760px]:grid-cols-2 max-[760px]:gap-2.5 max-[420px]:grid-cols-1';

/** Models folded away at the foot, by what they are and how many. */
function Fold({ label, models, styles, dim }: { label: string; models: WorkshopRow[]; styles: WorkshopList['styles']; dim?: boolean }) {
  const [open, setOpen] = useState(false);
  if (!models.length) return null;
  return (
    <div className="flex flex-col">
      <button type="button" aria-expanded={open} onClick={() => setOpen((v) => !v)}
        className={cn('-mx-1 flex w-fit cursor-pointer items-center gap-1.5 rounded-md border-0 bg-transparent px-1 py-1.5 text-[12.5px] font-medium text-sub transition-colors hover:text-ink', !dim && 'max-[760px]:min-h-11')}>
        <IconChevronDown size={13} className={cn('transition-transform duration-200', open ? 'rotate-0' : '-rotate-90')} />{label} · {models.length}
        {!dim && models.some(waitsForOwner) && <><WaitRing /><span className="sr-only">, waits for you</span></>}
      </button>
      <Reveal open={open}><div className={cn(GRID, 'pt-2')}>{models.map((m) => <ModelCard key={m.id} m={m} styles={styles} dim={dim} />)}</div></Reveal>
    </div>
  );
}

export function WorkshopPage() {
  const { data, error, lost, again } = useFresh<WorkshopList>('/api/workshop');
  const [making, setMaking] = useState(false);
  const pick = useUniversePick();
  const picked = data?.universes.find((u) => u.id === pick);
  // the universe's form: `u` is the one it changes, kept while it closes; `n` begins it anew each time
  const [form, setForm] = useState<{ open: boolean; u?: Universe; n: number }>({ open: false, n: 0 });
  // what is typed there is never taken away by another press: that one asks for Save or Cancel first
  const [edited, setEdited] = useState(false);
  const [asked, setAsked] = useState(0);
  const show = (u?: Universe) => { if (form.open && edited) setAsked((n) => n + 1); else setForm((f) => ({ open: true, u, n: f.n + 1 })); };
  const close = () => setForm((f) => ({ ...f, open: false }));
  useWorkshopContext(listContext(data, picked), 'Ask Alma about a model…');
  const pickOne = (id: string) => {
    const other = form.open && !!form.u && form.u.id !== id;
    if (other && edited) { setAsked((n) => n + 1); return; }
    pickUniverse(id);
    if (other) close();
  };
  /** The form where it was asked for: a new one under the row, Change under the head. */
  const formOf = (change: boolean) => (
    <Reveal open={form.open && !!form.u === change}>
      {data && !!form.u === change && <UniverseForm key={form.n} list={data} u={form.u} asked={asked} onEdited={setEdited} onClose={close} onDone={(id) => { if (!form.u) pickUniverse(id); again(); close(); }} />}
    </Reveal>
  );
  const open = making && !!data && !data.blocked;
  const isIn = (m: WorkshopRow) => !!picked?.characters.includes(m.id);
  const inNone = (m: WorkshopRow) => !!data && !universesWith(m.id, data.universes).length;
  const models = data && (picked ? data.models.filter(isIn) : data.models);
  return (
    <>
      <Header crumbs={[{ label: 'Workshop' }]} meta="Characters for Blender films, made outside any film" phoneSub="Characters for Blender films" />
      <PageBody wide>
        <StageTitle kicker="Hitchcock Harness · across all films" title="Workshop"
          sub="Characters made with Alma, one version at a time. Look at each version, send notes, and approve the one your Blender films may use."
          right={data && !data.blocked && !open && <Btn primary onClick={() => setMaking(true)}><IconPlus size={13} />New model</Btn>} />
        {data && !data.note && <UniverseRow list={data} picked={picked} onPick={pickOne} onNew={() => show()} making={form.open && !form.u} />}
        {formOf(false)}
        <StepIntro step="workshop" />
        <LostLine lost={lost} />
        {data?.blocked && <p role="status" data-blocked="" className="m-0 max-w-[720px] rounded-[9px] border border-dashed border-edge-strong px-4 py-3 text-[12.5px] leading-normal text-sub">New models can’t be made now. {data.blocked}</p>}
        <Reveal open={open}>{data && <NewModel list={data} universe={picked} onClose={() => setMaking(false)} />}</Reveal>
        {data && picked && <UniverseHead list={data} u={picked} n={models!.length} onChange={() => show(picked)} changing={form.open} onSaved={again} />}
        {formOf(true)}
        {!data || !models ? (
          <Loading error={error ?? 'Reading the Workshop…'} />
        ) : picked && !models.length ? (
          <Card dashed data-nobody={picked.id} className="px-4 py-6 text-[13px] leading-normal text-sub duration-200 animate-in fade-in motion-reduce:animate-none">
            Nobody is in {picked.name} yet. Press Change to put characters in{data.blocked ? '' : ', or New model to make one'}.
          </Card>
        ) : !data.models.length ? (
          <Card dashed className="px-4 py-6 text-[13px] leading-normal text-sub duration-200 animate-in fade-in motion-reduce:animate-none">
            {data.note ?? 'No models yet.'} {!data.blocked && 'Press New model, and say who it is in a line or two. '}Models are kept in <span className="break-all font-mono text-[12px] text-ink-3">{data.root}</span>.
          </Card>
        ) : (
          <div key={picked?.id} className={cn(GRID, 'duration-200 animate-in fade-in motion-reduce:animate-none')}>{models.map((m) => <ModelCard key={m.id} m={m} styles={data.styles} inside={picked ? [] : universesWith(m.id, data.universes)} />)}</div>
        )}
        {!!data?.unreadable.length && (
          <Card dashed data-unreadable={data.unreadable.join()} className="px-4 py-3.5 text-[13px] leading-normal text-sub">
            {data.unreadable.length === 1 ? 'One model could not be read' : `${data.unreadable.length} models could not be read`}: {data.unreadable.map((n) => <span key={n} className="mr-2 font-mono text-[12px] text-ink-3">{n}</span>)}
            <span className="block">Its meta.json is broken. Nothing is lost: ask Alma to look at it.</span>
          </Card>
        )}
        {data && <BrokenUniverses list={data} />}
        {data && picked && <Fold key={`none-${picked.id}`} label="In no universe" models={data.models.filter(inNone)} styles={data.styles} />}
        {data && <Fold label="Discarded" models={picked ? data.discarded.filter((m) => isIn(m) || inNone(m)) : data.discarded} styles={data.styles} dim />}
        {data && !data.note && <AssistantSwitch list={data} again={again} />}
      </PageBody>
    </>
  );
}
