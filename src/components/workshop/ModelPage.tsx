'use client';
// One model of the Workshop: where it stands and what is next, its preset once a version is approved, its versions side by
// side with their turntables turned as one, and the owner's decision at the foot. Read from /api/workshop/<id>, again
// every few seconds, so a version shows when the Modeler hands it in. Alma's column is the library's thread: the Modeler
// at work there is said here too.
import { useParams, useRouter } from 'next/navigation';
import { useMemo, useState } from 'react';
import type { TaskCard } from '@/server/types';
import type { WorkshopList, WorkshopView } from '@/server/workshop/view';
import { useThread } from '@/components/data/thread';
import { useUIActions } from '@/components/data/ui';
import { StepIntro } from '@/components/intro/StepIntro';
import { useJson } from '@/components/pages/postCommon';
import { Btn, Card, Dot } from '@/components/shell/atoms';
import { Header } from '@/components/shell/Header';
import { Loading, StageTitle } from '@/components/shell/StageTitle';
import { againstApproving } from '@/lib/workshop';
import { press, StatusChip, untoldWords, useFresh } from './common';
import { modelContext, WORKSHOP_CHIP } from './context';
import { CapAsk, DecideBar, DiscardRow, PresetCard, useNotesDraft, type Busy } from './Decide';
import { TurnBar, useTurn } from './turn';
import { useWorkshopContext } from './useWorkshopContext';
import { Versions } from './Versions';

/** The Modeler's latest job on this model, from the library's thread (its name is "modeler · <model name>"). */
function useModeler(name: string | undefined, since: string | undefined): TaskCard | undefined {
  const { tasks } = useThread();
  return useMemo(() => {
    if (!name || !since) return undefined;
    const want = `modeler · ${name}`.toLowerCase();
    return tasks.filter((t) => t.title.replace(/^Alma\s*›\s*/, '').toLowerCase().startsWith(want) && t.startedAt >= since).at(-1);
  }, [tasks, name, since]);
}

/** In the place of the version being made: who is at work on it, or that nobody is and how to go on. */
function Progress({ view, job, busy, onAgain }: { view: WorkshopView; job?: TaskCard; busy: Busy; onAgain: () => void }) {
  const { workingSince } = useThread();
  const at = !view.discarded && job && (job.state === 'running' || job.state === 'queued');
  if (at) {
    return (
      <div data-progress="working" className="flex flex-col gap-1.5 rounded-lg border border-line bg-well px-3 py-2.5 text-[12.5px] leading-normal">
        <span className="flex items-center gap-2"><Dot state="running" />The Modeler is building it in Blender.</span>
        {job.liveLine && <span className="truncate text-[12px] text-sub" title={job.liveLine}>{job.liveLine}</span>}
        <span className="text-[12px] text-mute">A round takes about 15 to 30 minutes. It shows here once it is handed in.</span>
      </div>
    );
  }
  if (view.discarded) return <span data-progress="stopped" className="text-[12.5px] leading-normal text-sub">Stopped: the model is discarded.</span>;
  const alma = workingSince !== undefined;
  return (
    <div data-progress={alma ? 'alma' : 'nobody'} className="flex flex-col items-start gap-2 rounded-lg border border-line bg-well px-3 py-2.5 text-[12.5px] leading-normal">
      <span className="flex items-center gap-2"><Dot state={alma ? 'running' : 'waiting'} />{alma ? 'Alma is on it.' : job ? `The Modeler stopped before handing v${view.open?.v} in.` : 'No Modeler is at work on it.'}</span>
      {!alma && <span className="text-[12px] text-sub">{job ? 'Its report is in the thread with Alma: what it needs from you, or the check it could not pass.' : 'Alma sends one when the open Blender is free.'}</span>}
      {!alma && (view.blocked ? <span className="text-[12px] text-sub">{view.blocked}</span> : <Btn disabled={!!busy} onClick={onAgain} className="h-7 px-2.5 text-[12.5px]">{busy === 'again' ? 'Asking…' : 'Ask Alma to go on'}</Btn>)}
    </div>
  );
}

function nextWords(view: WorkshopView): string {
  const v = view.versions[0]?.v;
  if (view.discarded) return '';
  if (view.open) return view.open.v === 1 ? 'Round 1 is open. The first version shows here once the Modeler hands it in.' : `Round ${view.open.round} is open, made from ${view.open.by === 'owner' ? 'your notes' : 'what Alma asked for'}. Meanwhile, v${v} is here to compare.`;
  if (view.status === 'approved') return `v${v} is approved: Blender films may use it. A change makes a new version, and v${v} stays as it is.`;
  if (view.capped) return `v${v} waits for you.`;
  return `v${v} waits for you: turn it, read the checks, then approve it or give notes for round ${view.rounds + 1}.`;
}

export function ModelPage() {
  const id = useParams<{ id: string }>()?.id ?? '';
  const router = useRouter();
  const url = id ? `/api/workshop/${encodeURIComponent(id)}` : undefined;
  const { data, error, again } = useFresh<WorkshopView>(url);
  const { data: list } = useJson<WorkshopList>('/api/workshop');
  // what a press answered, until the next read has it too
  const [newer, setNewer] = useState<{ over?: WorkshopView; view: WorkshopView }>();
  const view = newer && newer.over === data ? newer.view : data;
  const [busy, setBusy] = useState<Busy>();
  const [failed, setFailed] = useState<string>();
  const [writing, setWriting] = useState(false);
  const [more, setMore] = useState(false);
  const [sure, setSure] = useState<number>();
  const [notes, setNotes] = useNotesDraft(id);
  const t = useTurn();
  const { about } = useUIActions();
  const job = useModeler(view?.name, view?.open?.at);
  useWorkshopContext(modelContext(view, id), 'Ask Alma about this model…');

  const crumbs = [{ label: 'Workshop', href: '/workshop' }, { label: view?.name ?? decodeURIComponent(id) }];
  const back = { label: 'Back to the Workshop', href: '/workshop', soft: true };
  if (!view) return <><Header crumbs={crumbs} back={back} /><Loading error={error ?? 'Reading the model…'} /></>;

  async function act(kind: NonNullable<Busy>, body: object = {}, tells = false): Promise<boolean> {
    setBusy(kind);
    setFailed(undefined);
    const r = await press(`${url}/${kind}`, body, tells);
    setBusy(undefined);
    if (r.error) { setFailed(r.error); return false; }
    if (r.deleted) { router.push('/workshop'); return true; }
    if (r.view) setNewer({ over: data, view: r.view });
    if (r.untold) setFailed(untoldWords(r.untold));
    again();
    return true;
  }
  const approve = (v: number) => { void act('approve', { v }).then((ok) => { if (ok) setSure(undefined); }); };
  /** From a version's own column: at once when nothing stands against it, else the bar asks once more. */
  const pick = (v: number) => {
    const x = view.versions.find((y) => y.v === v);
    if (x && !view.preset && !againstApproving({ gates: x.gates, sheet: !!x.items, noSheet: x.noSheet })) approve(v);
    else setSure(v);
  };
  const send = () => { void act('notes', { text: notes, ...(more ? { more: true } : {}) }, true).then((ok) => { if (ok) { setNotes(''); setWriting(false); setMore(false); } }); };
  const style = list?.styles.find((s) => s.id === view.style)?.name ?? view.style;
  const turns = view.versions.filter((v) => v.items?.some((i) => i.key === 'turntable' && i.files.length)).length;
  const next = nextWords(view);

  return (
    <>
      <Header crumbs={crumbs} back={back} meta={`${style} · ${view.type} · round ${view.rounds}`} phoneSub={`${style} · round ${view.rounds}`} />
      <section className="box-border flex w-full max-w-[1320px] flex-col gap-5 px-6 pb-8 pt-6 max-[760px]:px-4 max-[760px]:pt-5">
        <StageTitle kicker={`Workshop · ${style} ${view.type}`} title={<span className="[overflow-wrap:anywhere]">{view.name}</span>} sub={next || undefined} right={!view.discarded && <StatusChip status={view.status} />} />
        <StepIntro step="model" />
        {view.withoutClick.length > 0 && (
          <Card role="alert" data-without-click={view.withoutClick.join()} className="border-bad/60 px-4 py-3.5 text-[13px] leading-normal">
            <b className="font-medium">The app has no click of yours for the approval of {[...new Set(view.withoutClick)].map((v) => `v${v}`).join(' and ')}.</b>{' '}
            <span className="text-sub">Only the button on this page approves a version, and each press is written down (harness/workshop-approvals.jsonl). If you did not approve it, look at the versions again and approve the one you want. If you did, on another computer or before the app’s folder was made anew, say so.</span>
            <span className="mt-2.5 flex flex-wrap gap-2">{[...new Set(view.withoutClick)].map((v) => <Btn key={v} disabled={!!busy} onClick={() => void act('confirm', { v })}>Approving v{v} was me</Btn>)}</span>
          </Card>
        )}
        {view.capped && !view.discarded && !writing && (
          <CapAsk view={view} busy={busy} onMore={() => { setMore(true); setWriting(true); }}
            onTalk={() => about({ id: WORKSHOP_CHIP, label: `Model ${view.id}`, ref: modelContext(view, id).chip?.ref }, `How to go on with the model ${view.name} after ${view.rounds} rounds: no new round starts from this message, the user opens it on the Workshop page`, 'What still bothers you about it?')} />
        )}
        {view.discarded && <DiscardRow view={view} busy={busy} onDiscard={() => undefined} onRestore={() => void act('restore')} onDelete={() => void act('delete')} />}
        <PresetCard view={view} />
        {turns > 0 && <TurnBar t={t} many={turns > 1} />}
        <Versions view={view} t={t} onApprove={pick} making={<Progress view={view} job={job} busy={busy} onAgain={() => void act('again', {}, true)} />} />
        {!view.discarded && <DiscardRow view={view} busy={busy} onDiscard={() => void act('discard', {}, !!view.open)} onRestore={() => undefined} onDelete={() => undefined} />}
        {view.discarded && failed && <p role="alert" className="m-0 text-[12.5px] text-bad">{failed}</p>}
      </section>
      <DecideBar view={view} busy={busy} error={failed} notes={notes} setNotes={setNotes} writing={writing} setWriting={(b) => { setWriting(b); if (!b) setMore(false); }}
        sure={sure} setSure={setSure} onApprove={approve} onNotes={send} />
    </>
  );
}
