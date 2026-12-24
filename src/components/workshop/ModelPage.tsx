'use client';
// One model of the Workshop: where it stands and what is next, its preset once a version is approved, its versions side by
// side with their turntables turned as one, and the owner's decision at the foot. Read from /api/workshop/<id>, again
// every few seconds, so a version shows when the Modeler hands it in. Alma's column is the library's thread: the Modeler
// at work there is said here too.
import { useParams, useRouter } from 'next/navigation';
import { useMemo, useState } from 'react';
import type { TaskCard } from '@/server/types';
import type { WorkshopView } from '@/server/workshop/view';
import { onceMoved, type Said } from '@/lib/workshop';
import { useThread } from '@/components/data/thread';
import { useUIActions } from '@/components/data/ui';
import { StepIntro } from '@/components/intro/StepIntro';
import { Btn, Dot } from '@/components/shell/atoms';
import { Header } from '@/components/shell/Header';
import { Loading, StageTitle } from '@/components/shell/StageTitle';
import { LostLine, press, StatusChip, untoldJobWords, untoldWords, useFresh } from './common';
import { modelContext, WORKSHOP_CHIP } from './context';
import { WaitingArea } from './PaidJobs';
import { CapAsk, DecideBar, DiscardRow, PresetCard, standingOf, useNotes, type Busy } from './Decide';
import { useTurn } from './turn';
import { useWorkshopContext } from './useWorkshopContext';
import { goToRound, VoiceCard, voiceRow } from './Voice';
import { Versions } from './Versions';

/** The Modeler's latest job on this model, from the library's thread: named exactly as the server says it is (`jobs`: by
 *  the model's id, or its name while no other has it), with or without its round. */
function useModeler(jobs: string[] | undefined, since: string | undefined): TaskCard | undefined {
  const { tasks } = useThread();
  const names = jobs?.join('\n').toLowerCase();
  return useMemo(() => {
    if (!names || !since) return undefined;
    const want = new Set(names.split('\n'));
    return tasks.filter((t) => want.has(t.title.replace(/^Alma\s*›\s*/, '').replace(/[ ,]+round \d+$/i, '').trim().toLowerCase()) && t.startedAt >= since).at(-1);
  }, [tasks, names, since]);
}

/** In the place of the version being made: who is at work on it, or that nobody is and how to go on. */
function Progress({ view, job, busy, onAgain }: { view: WorkshopView; job?: TaskCard; busy: Busy; onAgain: () => void }) {
  const { workingSince } = useThread();
  const at = !view.discarded && job && (job.state === 'running' || job.state === 'queued');
  const price = view.jobs.prices.find((j) => j.kind === 'model' || j.kind === 'rig');
  const making = view.jobs.answered.find((j) => (j.kind === 'model' || j.kind === 'rig') && (j.state === 'given' || j.state === 'making') && !j.why);
  const generated = view.start === 'generate' && view.rounds === 1;
  if (at) {
    return (
      <div data-progress="working" className="flex flex-col gap-1.5 rounded-lg border border-line bg-well px-3 py-2.5 text-[12.5px] leading-normal">
        <span className="flex items-center gap-2"><Dot state="running" />{generated ? 'The Modeler is rigging the generated model and checking it.' : 'The Modeler is building it in Blender.'}</span>
        {job.liveLine && <span className="truncate text-[12px] text-sub" title={job.liveLine}>{job.liveLine}</span>}
        <span className="text-[12px] text-mute">A round takes about 15 to 30 minutes. It shows here once it is handed in.</span>
      </div>
    );
  }
  if (view.discarded) return <span data-progress="stopped" className="text-[12.5px] leading-normal text-sub">Stopped: the model is discarded.</span>;
  if (price || making) return <div data-progress={price ? 'price' : 'paid'} className="flex items-center gap-2 rounded-lg border border-line bg-well px-3 py-2.5 text-[12.5px] leading-normal"><Dot state="waiting" />{price ? `It goes on once you answer the price of its ${price.kind === 'rig' ? 'bones' : 'model'}, at the top of this page.` : `It goes on once its ${making!.kind === 'rig' ? 'bones are' : 'model is'} made: see the top of this page.`}</div>;
  const alma = workingSince !== undefined;
  return (
    <div data-progress={alma ? 'alma' : 'nobody'} className="flex flex-col items-start gap-2 rounded-lg border border-line bg-well px-3 py-2.5 text-[12.5px] leading-normal">
      <span className="flex items-center gap-2"><Dot state={alma ? 'running' : 'waiting'} />{alma ? 'Alma is on it.' : job ? `The Modeler stopped before handing v${view.open?.v} in.` : 'No Modeler is at work on it.'}</span>
      {!alma && <span className="text-[12px] text-sub">{job ? 'Its report is in the thread with Alma: what it needs from you, or the check it could not pass.' : generated ? 'Alma puts its price on this page first. After your yes she has it made and sends the Modeler.' : 'Alma sends one when the open Blender is free.'}</span>}
      {!alma && (view.blocked ? <span className="text-[12px] text-sub">{view.blocked}</span> : <Btn disabled={!!busy} onClick={onAgain} className="h-7 px-2.5 text-[12.5px]">{busy === 'again' ? 'Asking…' : 'Ask Alma to go on'}</Btn>)}
    </div>
  );
}

export function ModelPage() {
  const id = useParams<{ id: string }>()?.id ?? '';
  const router = useRouter();
  const url = id ? `/api/workshop/${encodeURIComponent(id)}` : undefined;
  const { data, error, lost, again } = useFresh<WorkshopView>(url);
  // what a press answered, until the next read has it too
  const [newer, setNewer] = useState<{ over?: WorkshopView; view: WorkshopView }>();
  const view = newer && newer.over === data ? newer.view : data;
  const newest = view?.versions[0]?.v;
  const [busy, setBusy] = useState<Busy>();
  const [failed, setFailed] = useState<Said>();
  const [voiceFailed, setVoiceFailed] = useState<Said>();
  const [others, setOthers] = useState(false);
  // the notes box is open on one version: when another is handed in, or a round opens, it closes, its words kept
  const [on, setOn] = useState<{ v: number; more: boolean }>();
  const writing = !!on && on.v === newest && !view?.open;
  // the version asked about, with its files as they were when the owner pressed
  const [sure, setSure] = useState<{ v: number; files?: string }>();
  const notes = useNotes(id, newest);
  const t = useTurn();
  const { about } = useUIActions();
  // what a press answered that belongs to the prices, or has no bar at the foot to be said in: said at the top
  const [said, setSaid] = useState<string>();
  const { workingSince } = useThread();
  const job = useModeler(view?.modelers, view?.open?.at);
  useWorkshopContext(modelContext(view, id), 'Ask Alma about this model…');
  const moment = view && `${newest}·${view.open?.v}·${view.preset?.v}·${view.discarded}`;
  const [seen, setSeen] = useState(moment);
  if (seen !== moment) { setSeen(moment); if (seen !== undefined && !busy) setFailed(onceMoved); }
  if (on && newest !== undefined && (on.v !== newest || view?.open)) setOn(undefined);

  const crumbs = [{ label: 'Workshop', href: '/workshop' }, { label: view?.name ?? decodeURIComponent(id) }];
  const back = { label: 'Back to the Workshop', href: '/workshop', soft: true };
  if (!view) return <><Header crumbs={crumbs} back={back} /><Loading error={error ?? 'Reading the model…'} /></>;

  /** `say`: where the voice card shows a refusal, beside what was pressed; else it stands at the top or the foot of the page. */
  async function act(kind: NonNullable<Busy>, body: object = {}, tells = false, say?: (s: Said) => void): Promise<boolean> {
    const top = kind === 'go' || kind === 'tell' || newest === undefined;
    setBusy(kind);
    setFailed(undefined);
    setSaid(undefined);
    setVoiceFailed(undefined);
    const r = await press(`${url}/${kind}`, body, tells);
    setBusy(undefined);
    if (r.error) { if (say) say({ text: r.error }); else if (top) setSaid(r.error); else setFailed({ text: r.error }); again(); return false; }
    if (r.deleted) { router.push('/workshop'); return true; }
    if (r.view) setNewer({ over: data, view: r.view });
    if (r.untold && say) say({ text: `Alma did not get the message (${r.untold}). Ask again.`, keep: true });
    else if (r.untold && top) setSaid(kind === 'go' || kind === 'tell' ? untoldJobWords(r.untold, kind === 'tell' || (body as { yes?: boolean }).yes === true) : untoldWords(r.untold));
    else if (r.untold) setFailed({ text: untoldWords(r.untold), keep: true });
    again();
    return !r.untold || kind !== 'ask-voices';
  }
  const filesOf = (v: number) => view.versions.find((x) => x.v === v)?.files;
  const ask = (v?: number) => setSure(v === undefined ? undefined : { v, files: filesOf(v) });
  const approve = (v: number) => { void act('approve', { v, files: sure?.v === v ? sure.files : filesOf(v) }).then(() => setSure(undefined)); };
  const write = (more: boolean) => { setFailed(undefined); if (newest !== undefined) setOn({ v: newest, more }); };
  // past the cap, opening the box is the yes: Alma's "One more round", or "Ask for a change" on an approved model
  const send = () => { if (on) void act('notes', { text: notes.text, v: on.v, more: on.more }, true).then((ok) => { if (!ok) return;
    notes.set('');
    setOn(undefined);
    // the box is gone: the keyboard goes on to what it started, unless the owner has taken it elsewhere
    requestAnimationFrame(() => requestAnimationFrame(() => { if (document.activeElement === document.body) document.querySelector<HTMLElement>('[data-making]')?.focus(); }));
  }); };
  const hear = () => {
    const round = view.voice?.ready?.round;
    if (!round) return;
    setOthers(true);
    goToRound(round);
    void act('heard-voices', { round }, false, setVoiceFailed);
  };
  const next = view.discarded ? '' : standingOf(view).next;

  return (
    <>
      <Header crumbs={crumbs} back={back} meta={`${view.styleName} · ${view.type} · round ${view.rounds}`} phoneSub={`${view.styleName} · round ${view.rounds}`} />
      <section className="box-border flex w-full max-w-[2400px] flex-col gap-5 px-6 pb-8 pt-6 max-[760px]:px-4 max-[760px]:pt-5">
        <LostLine lost={lost} />
        <StageTitle kicker={`Workshop · ${view.styleName} ${view.type}`} title={<span className="[overflow-wrap:anywhere]">{view.name}</span>} sub={next || undefined}
          right={!view.discarded && <StatusChip status={view.status === 'in review' && !view.waits ? 'approved' : view.status} />} />
        <WaitingArea view={view} busy={busy} alma={workingSince !== undefined} said={said} onDismiss={() => setSaid(undefined)}
          onAnswer={(j, yes) => act('go', { card: j.card, sum: j.sum, yes }, true)} onTell={(j) => void act('tell', { card: j.card }, true)}>{voiceRow(view, hear)}</WaitingArea>
        <StepIntro step="model" />
        {view.capped && !view.preset && !view.discarded && !writing && (
          <CapAsk view={view} busy={busy} onMore={() => write(true)}
            onTalk={() => about({ id: WORKSHOP_CHIP, label: `Model ${view.id}`, ref: modelContext(view, id).chip?.ref }, `How to go on with the model ${view.name} after ${view.rounds} rounds: no new round starts from this message, the user opens it on the Workshop page`, 'What still bothers you about it?')} />
        )}
        {view.discarded && <DiscardRow view={view} busy={busy} onDiscard={() => undefined} onRestore={() => void act('restore')} onDelete={() => void act('delete')} />}
        <PresetCard view={view} />
        <VoiceCard view={view} busy={busy} error={voiceFailed?.text} others={others} setOthers={setOthers} onUse={(o) => act('voice', { key: o.key, of: o.of }, false, setVoiceFailed)} onAsk={(text) => act('ask-voices', { text }, true, setVoiceFailed)} />
        <Versions view={view} t={t} onApprove={ask} making={<Progress view={view} job={job} busy={busy} onAgain={() => void act('again', {}, true)} />} />
        {!view.discarded && <DiscardRow view={view} busy={busy} onDiscard={() => void act('discard', {}, !!view.open)} onRestore={() => undefined} onDelete={() => undefined} />}
        {view.discarded && newest !== undefined && failed && <p role="alert" className="m-0 text-[12.5px] text-bad">{failed.text}</p>}
      </section>
      <DecideBar view={view} busy={busy} error={failed?.text} clearError={() => setFailed(undefined)} notes={notes} writing={writing} setWriting={(b) => (b ? write(!!view.preset) : setOn(undefined))}
        sure={sure?.v} setSure={ask} onApprove={approve} onNotes={send} />
    </>
  );
}
