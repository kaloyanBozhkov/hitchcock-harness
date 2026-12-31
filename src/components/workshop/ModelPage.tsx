'use client';
// One model of the Workshop: where it stands and what is next, its preset once a version is approved, its versions side by
// side with their turntables turned as one, and the owner's decision at the foot. Read from /api/workshop/<id>, again
// every few seconds, so a version shows when the Modeler hands it in. Alma's column is the library's thread: the Modeler
// at work there is said here too.
import { useParams, useRouter } from 'next/navigation';
import { useMemo, useState } from 'react';
import type { TaskCard } from '@/server/types';
import type { JobLine } from '@/server/workshop/jobs';
import type { WorkshopView } from '@/server/workshop/view';
import { andWords } from '@/lib/universe';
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

/** What comes after a paid model or its bones, by how that stands, when Alma is not at work. `ask`: her "go on" is the way. */
function afterPaid(j: JobLine): { text: string; ask: boolean } {
  const rig = j.kind === 'rig';
  const it = rig ? 'bones' : 'model';
  switch (j.state) {
    case 'given': return j.why ? { text: `The price of its ${it} no longer holds. Ask Alma for a new one.`, ask: true } : { text: `It goes on once its ${it} ${rig ? 'are' : 'is'} made: see the top of this page.`, ask: false };
    case 'making': return { text: `Nobody is waiting for its ${it} now: see the top of this page.`, ask: false };
    case 'done': return { text: rig ? 'Its bones are here. Ask Alma to send the Modeler.' : 'The model is made. Ask Alma to send the Modeler.', ask: true };
    case 'failed': return { text: rig ? 'Its bones could not be made. Ask Alma how to go on.' : 'The model could not be made. Ask Alma for another price, or to build it by hand.', ask: true };
    case 'unknown': return { text: `Nobody knows whether its ${it} ${rig ? 'were' : 'was'} sent. Look on fal.ai first, then ask Alma to go on.`, ask: true };
    default: return { text: `The price of its ${it} has changed. Ask Alma for a new one.`, ask: true };
  }
}

/** In the place of the version being made: who is at work on it, or that nobody is and how to go on. */
function Progress({ view, job, busy, onAgain }: { view: WorkshopView; job?: TaskCard; busy: Busy; onAgain: () => void }) {
  const { workingSince } = useThread();
  const at = !view.discarded && job && (job.state === 'running' || job.state === 'queued');
  const price = view.jobs.prices.find((j) => j.kind === 'model' || j.kind === 'rig');
  // the newest one said yes to, unless a Modeler went out after it: then its report says more
  const paid = view.jobs.answered.filter((j) => (j.kind === 'model' || j.kind === 'rig') && !(job && j.at && job.startedAt > j.at)).at(-1);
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
  if (price) return <div data-progress="price" className="flex items-center gap-2 rounded-lg border border-line bg-well px-3 py-2.5 text-[12.5px] leading-normal"><Dot state="waiting" />It goes on once you answer the price of its {price.kind === 'rig' ? 'bones' : 'model'}, at the top of this page.</div>;
  const alma = workingSince !== undefined;
  const of = paid && !alma ? afterPaid(paid) : undefined;
  if (of && !of.ask) return <div data-progress="paid" className="flex items-center gap-2 rounded-lg border border-line bg-well px-3 py-2.5 text-[12.5px] leading-normal"><Dot state="waiting" />{of.text}</div>;
  return (
    <div data-progress={alma ? 'alma' : 'nobody'} className="flex flex-col items-start gap-2 rounded-lg border border-line bg-well px-3 py-2.5 text-[12.5px] leading-normal">
      <span className="flex items-center gap-2"><Dot state={alma ? 'running' : 'waiting'} />{alma ? 'Alma is on it.' : of ? of.text : job ? `The Modeler stopped before handing v${view.open?.v} in.` : 'No Modeler is at work on it.'}</span>
      {!alma && !of && <span className="text-[12px] text-sub">{job ? 'Its report is in the thread with Alma: what it needs from you, or the check it could not pass.' : generated ? 'Alma puts its price on this page first. After your yes she has it made and sends the Modeler.' : 'Alma sends one when the open Blender is free.'}</span>}
      {!alma && (view.blocked ? <span className="text-[12px] text-sub">{view.blocked}</span> : <Btn disabled={!!busy} onClick={onAgain} className="h-7 px-2.5 text-[12.5px]">{busy === 'again' ? 'Asking…' : 'Ask Alma to go on'}</Btn>)}
    </div>
  );
}

/** How a paid job stands, or without one all of them and the round: what a message at the top is about. */
function standOf(view: WorkshopView, card?: string): string {
  const all = [...view.jobs.prices.map((j) => [j.card, 'price', j.budget.over]), ...view.jobs.answered.map((j) => [j.card, j.state, !!j.why])];
  return JSON.stringify(card ? all.find((x) => x[0] === card) ?? 'gone' : [all, view.open?.round, view.versions[0]?.v]);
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
  // until what it is about has moved on (`as`: how that stood when it was said)
  const [said, setSaid] = useState<{ text: string; card?: string; as: string }>();
  const { workingSince } = useThread();
  const job = useModeler(view?.modelers, view?.open?.at);
  useWorkshopContext(modelContext(view, id), 'Ask Alma about this model…');
  const moment = view && `${newest}·${view.open?.v}·${view.preset?.v}·${view.discarded}`;
  const [seen, setSeen] = useState(moment);
  if (seen !== moment) { setSeen(moment); if (seen !== undefined && !busy) setFailed(onceMoved); }
  if (said && view && !busy && standOf(view, said.card) !== said.as) setSaid(undefined);
  if (on && newest !== undefined && (on.v !== newest || view?.open)) setOn(undefined);

  const crumbs = [{ label: 'Workshop', href: '/workshop' }, { label: view?.name ?? decodeURIComponent(id) }];
  const back = { label: 'Back to the Workshop', href: '/workshop', soft: true };
  if (!view) return <><Header crumbs={crumbs} back={back} /><Loading error={error ?? 'Reading the model…'} /></>;

  /** `say`: where the voice card shows a refusal, beside what was pressed; else it stands at the top or the foot of the page. */
  async function act(kind: NonNullable<Busy>, body: object = {}, tells = false, say?: (s: Said) => void): Promise<boolean> {
    const top = !say && (kind === 'go' || kind === 'tell' || newest === undefined);
    setBusy(kind);
    setFailed(undefined);
    setSaid(undefined);
    setVoiceFailed(undefined);
    const r = await press(`${url}/${kind}`, body, tells);
    const card = (body as { card?: string }).card;
    if (r.error && top) {
      // a refusal is often of something that moved: what it is now is read with it, so that the words are about what shows
      const now = await fetch(url!).then((x) => (x.ok ? (x.json() as Promise<WorkshopView>) : undefined)).catch(() => undefined);
      if (now) setNewer({ over: data, view: now });
      setBusy(undefined);
      setSaid({ text: r.error, ...(card ? { card } : {}), as: standOf(now ?? view!, card) });
      again();
      return false;
    }
    setBusy(undefined);
    if (r.error) { (say ?? setFailed)({ text: r.error }); again(); return false; }
    if (r.deleted) { router.push('/workshop'); return true; }
    if (r.view) setNewer({ over: data, view: r.view });
    if (r.untold && say) say({ text: `Alma did not get the message (${r.untold}). Ask again.`, keep: true });
    else if (r.untold && top) setSaid({ text: kind === 'go' || kind === 'tell' ? untoldJobWords(r.untold, kind === 'tell' || (body as { yes?: boolean }).yes === true) : untoldWords(r.untold), ...(card ? { card } : {}), as: standOf(r.view ?? view!, card) });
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
  const inside = andWords(view.universes);
  const head = inside && ` · in ${inside}`;

  return (
    <>
      <Header crumbs={crumbs} back={back} meta={`${view.styleName} · ${view.type} · round ${view.rounds}${head}`} phoneSub={`${view.styleName} · round ${view.rounds}${head}`} />
      <section className="box-border flex w-full max-w-[2400px] flex-col gap-5 px-6 pb-8 pt-6 max-[760px]:px-4 max-[760px]:pt-5">
        <LostLine lost={lost} />
        <StageTitle kicker={`Workshop · ${view.styleName} ${view.type}`} title={<span className="[overflow-wrap:anywhere]">{view.name}</span>} sub={inside ? <>{next && <span className="block">{next}</span>}<span data-universes="" className="block [overflow-wrap:anywhere]">In {inside}.</span></> : next || undefined}
          right={!view.discarded && <StatusChip status={view.status === 'in review' && !view.waits ? 'approved' : view.status} />} />
        <WaitingArea view={view} busy={busy} alma={workingSince !== undefined} said={said?.text} onDismiss={() => setSaid(undefined)}
          onAnswer={(j, yes) => act('go', { card: j.card, sum: j.sum, yes }, true)} onTell={(j) => act('tell', { card: j.card }, true)}>{voiceRow(view, hear)}</WaitingArea>
        <StepIntro step="model" />
        {view.capped && !view.preset && !view.discarded && !writing && (
          <CapAsk view={view} busy={busy} onMore={() => write(true)}
            onTalk={() => about({ id: WORKSHOP_CHIP, label: `Model ${view.id}`, ref: modelContext(view, id).chip?.ref }, `How to go on with the model ${view.name} after ${view.rounds} rounds: no new round starts from this message, the user opens it on the Workshop page`, 'What still bothers you about it?')} />
        )}
        {view.discarded && <DiscardRow view={view} busy={busy} onDiscard={() => undefined} onRestore={() => void act('restore')} onDelete={() => void act('delete')} />}
        <PresetCard view={view} busy={busy} onTakeBack={(v) => void act('take-back', { v })} />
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
