'use client';
// What the owner decides on a model: the bar at the foot of its page (notes for the next round, and approve), written in
// while the pictures scroll above it; Alma's question once three rounds are made; the character preset an approved
// version is; and discarding. Approving a version that failed something, or that has no sheet, asks once more.
import { useEffect, useState } from 'react';
import type { WorkshopView } from '@/server/workshop/view';
import { Btn, Card } from '@/components/shell/atoms';
import { Reveal } from '@/components/shell/Reveal';
import { IconCheck } from '@/components/shell/icons';
import { fmtNum } from '@/components/lib/format';
import { againstApproving, faceWords, rigWords, verdict, WORDS_MAX } from '@/lib/workshop';
import { cn } from '@/lib/utils';
import { VerdictLine } from './common';

export type Busy = 'notes' | 'approve' | 'confirm' | 'again' | 'discard' | 'restore' | 'delete' | undefined;

/** The notes being written, kept in this browser until they are sent. */
export function useNotesDraft(id: string): [string, (s: string) => void] {
  const key = `hh:workshop-notes:${id}`;
  const [text, setText] = useState('');
  // eslint-disable-next-line react-hooks/set-state-in-effect -- the kept words, read once the page is in the browser
  useEffect(() => { try { setText(localStorage.getItem(key) ?? ''); } catch { /* storage blocked: kept for this visit */ } }, [key]);
  return [text, (s) => { setText(s); try { if (s) localStorage.setItem(key, s); else localStorage.removeItem(key); } catch { /* as above */ } }];
}

/** The second press that a version with something against it needs. */
export function SureApprove({ view, v, busy, onYes, onNo }: { view: WorkshopView; v: number; busy: Busy; onYes: () => void; onNo: () => void }) {
  const x = view.versions.find((y) => y.v === v);
  const why = x && againstApproving({ gates: x.gates, sheet: !!x.items, noSheet: x.noSheet });
  return (
    <div role="alertdialog" aria-label={`Approve v${v}?`} data-sure={v} className="flex flex-wrap items-center gap-x-3 gap-y-2 text-[13px]">
      <span className="min-w-0 flex-[1_1_260px] leading-normal"><b className="font-medium">Approve v{v}{why ? ' all the same' : ''}?</b> <span className="text-sub">{why ? `${why} ` : ''}{view.preset ? `Films get v${v} from then on, in place of v${view.preset.v}.` : 'Blender films may use it from then on.'}</span></span>
      <span className="flex flex-none gap-2"><Btn ghost disabled={!!busy} onClick={onNo}>Not yet</Btn><Btn primary disabled={!!busy} onClick={onYes}>{busy === 'approve' ? 'Approving…' : `Yes, approve v${v}`}</Btn></span>
    </div>
  );
}

export function DecideBar({ view, busy, error, notes, setNotes, writing, setWriting, sure, setSure, onApprove, onNotes }: {
  view: WorkshopView; busy: Busy; error?: string; notes: string; setNotes: (s: string) => void;
  writing: boolean; setWriting: (b: boolean) => void; sure?: number; setSure: (v?: number) => void; onApprove: (v: number) => void; onNotes: () => void;
}) {
  const newest = view.versions[0];
  if (!newest || view.discarded) return null;
  const can = !view.open;                      // a round is open: older versions can still be approved, notes wait
  if (!can && sure === undefined && !error) return null;
  const mine = can && !newest.current;
  const against = againstApproving({ gates: newest.gates, sheet: !!newest.items, noSheet: newest.noSheet });
  return (
    <div aria-label="Your decision" data-decide="" className="sticky bottom-0 z-20 mt-auto flex flex-col border-t border-edge-strong bg-bg/95 px-6 py-3 backdrop-blur max-[760px]:px-4">
      <Reveal open={writing && can && sure === undefined}>
        <div className="flex flex-col gap-2 pb-3">
          <label htmlFor="workshop-notes" className="lbl">Your notes on v{newest.v}</label>
          <textarea id="workshop-notes" value={notes} maxLength={WORDS_MAX} rows={3} autoFocus onChange={(e) => setNotes(e.target.value)}
            onKeyDown={(e) => { if (e.key === 'Enter' && (e.metaKey || e.ctrlKey) && notes.trim() && !busy) { e.preventDefault(); onNotes(); } }}
            placeholder="A rounder belly, a smaller hat, the eyes a little further apart"
            className="scroll max-h-[32vh] min-h-[72px] w-full resize-y rounded-lg border border-edge bg-well px-3 py-2.5 text-[14px] leading-normal text-ink outline-none placeholder:text-mute focus:border-edge-strong max-[760px]:text-[16px]" />
          <span className="text-[12px] leading-normal text-sub">v{newest.v} stays as it is. The Modeler makes v{newest.v + 1} from your notes, and answers each one.</span>
        </div>
      </Reveal>
      {sure !== undefined ? (
        <SureApprove view={view} v={sure} busy={busy} onYes={() => onApprove(sure)} onNo={() => setSure(undefined)} />
      ) : can && (
        <div className="flex flex-wrap items-center gap-x-3 gap-y-2">
          <span className="flex min-w-0 flex-[1_1_180px] flex-col gap-0.5 text-[13px]">
            <span className="font-medium">{newest.current ? `v${newest.v} is approved` : `v${newest.v} waits for you`}</span>
            <VerdictLine v={verdict(newest.gates)} className="text-[12px]" />
          </span>
          <span className="flex flex-none flex-wrap gap-2">
            {writing
              ? <><Btn ghost disabled={!!busy} onClick={() => setWriting(false)}>Close</Btn><Btn primary={!mine || !!notes.trim()} disabled={!!busy || !notes.trim() || !!view.blocked} title={view.blocked} onClick={onNotes}>{busy === 'notes' ? 'Sending…' : `Send, start round ${view.rounds + 1}`}</Btn></>
              : !view.capped && <Btn primary={mine && !!against && !view.blocked} disabled={!!busy || !!view.blocked} title={view.blocked} onClick={() => setWriting(true)}>{newest.current ? 'Ask for a change' : 'Give notes'}</Btn>}
            {mine && !writing && <Btn primary={!against} disabled={!!busy} onClick={() => (against ? setSure(newest.v) : onApprove(newest.v))}><IconCheck size={13} />{busy === 'approve' ? 'Approving…' : `Approve v${newest.v}`}</Btn>}
          </span>
        </div>
      )}
      {can && view.blocked && !view.capped && <p className="m-0 pt-2 text-[12px] leading-normal text-sub">No notes for now. {view.blocked}</p>}
      {error && <p role="alert" className="m-0 pt-2 text-[12.5px] leading-normal text-bad">{error}</p>}
    </div>
  );
}

/** Alma asks how to go on once the rounds are at the cap: the next round starts only on the owner's yes to it. */
export function CapAsk({ view, busy, onMore, onTalk }: { view: WorkshopView; busy: Busy; onMore: () => void; onTalk: () => void }) {
  const newest = view.versions[0];
  return (
    <article data-cap-ask="" aria-label="Alma asks how to go on" className="flex min-w-0 flex-col gap-3 rounded-[10px] border border-edge-strong bg-panel px-4 py-3.5">
      <div className="flex min-w-0 items-center gap-2">
        <span aria-hidden="true" className="box-border size-[7px] flex-none rounded-full border-[1.5px] border-ink bg-bg" />
        <h2 className="m-0 min-w-0 text-[14px] font-medium leading-snug">{view.rounds} rounds are made. How shall we go on?</h2>
      </div>
      <p className="m-0 max-w-[760px] text-[13px] leading-normal text-ink-3">
        {view.preset
          ? `v${view.preset.v} is approved and stays so. I can make another round from your notes, or we talk first about what you would change.`
          : `None of the ${view.versions.length} versions is approved yet. When three rounds have not got there, more of the same notes seldom do: tell me what still bothers you and I may see another way to build it. Or I make one more round from your notes.`}
        {newest && !newest.current && ` You can still approve ${view.versions.length > 1 ? 'any version' : `v${newest.v}`}.`}
      </p>
      <div className="flex flex-wrap gap-2">
        <Btn disabled={!!busy} onClick={onTalk}>Talk it over with Alma</Btn>
        <Btn disabled={!!busy || !!view.blocked} title={view.blocked} onClick={onMore}>One more round</Btn>
      </div>
    </article>
  );
}

/** The bundle a film gets: the approved version, its rig, its mouth and its voice (#116 fills the voice's place). */
export function PresetCard({ view }: { view: WorkshopView }) {
  const p = view.preset;
  if (!p) return null;
  const gates = view.versions.find((v) => v.v === p.v)?.gates;
  const said = verdict(gates);
  const facts: [string, string][] = [
    ['Version', `v${p.v}`], ['Style', `${p.style.id}${p.style.version ? ` v${p.style.version}` : ''}`], ['Height', p.height === undefined ? 'not known' : `${fmtNum(p.height)} m`],
    ['Rig', rigWords(p.rig)], ['Mouth', faceWords(p.face)],
  ];
  return (
    <Card data-preset={p.v} aria-label={view.type === 'character' ? 'Character preset' : 'Approved prop'} className="flex flex-col gap-3 border-ink/60 px-4 py-3.5">
      <div className="flex flex-wrap items-baseline justify-between gap-x-4 gap-y-1">
        <span className="lbl">{view.type === 'character' ? 'Character preset' : 'Approved prop'}</span>
        {view.withoutClick.includes(p.v) ? <span className="text-[12.5px] font-medium text-bad">Not ready: no click of yours</span>
          : <span className="inline-flex items-center gap-1.5 text-[12.5px] font-medium"><IconCheck size={13} />Ready to cast</span>}
      </div>
      <dl className="m-0 grid grid-cols-[repeat(auto-fit,minmax(105px,1fr))] gap-x-4 gap-y-3">
        {facts.map(([k, x]) => <div key={k} className="flex min-w-0 flex-col gap-1"><dt className="text-[12px] text-sub">{k}</dt><dd className="m-0 text-[13px] leading-snug">{x}</dd></div>)}
        {view.type === 'character' && <div data-voice="" className="flex min-w-0 flex-col gap-1"><dt className="text-[12px] text-sub">Voice</dt><dd className="m-0 text-[13px] leading-snug text-sub">no default voice yet</dd></div>}
      </dl>
      {said.tone !== 'ok' && <VerdictLine v={said} className="text-[12.5px]" />}
      <p className="m-0 text-[12.5px] leading-normal text-sub">Blender films in the {p.style.id} style may use it. Picking it from a film’s Characters page is not built yet.</p>
    </Card>
  );
}

/** Discard hides; the files go only on a press of their own, and a second one after it. */
export function DiscardRow({ view, busy, onDiscard, onRestore, onDelete }: { view: WorkshopView; busy: Busy; onDiscard: () => void; onRestore: () => void; onDelete: () => void }) {
  const [ask, setAsk] = useState<'discard' | 'delete'>();
  const made = view.versions.length ? `${view.versions.map((v) => `v${v.v}`).reverse().join(', ')} and all of its working files` : 'its working files';
  if (view.discarded) {
    return (
      <Card dashed data-discarded="" className="flex flex-col gap-3 px-4 py-3.5 text-[13px] leading-normal">
        <span><b className="font-medium">This model is discarded.</b> <span className="text-sub">It is off the Workshop’s list, and nothing of it is deleted.{view.preset ? ` Its approved v${view.preset.v} stays, since a film may use it.` : ''}</span></span>
        {ask === 'delete' ? (
          <div role="alertdialog" aria-label="Delete it for good?" className="flex flex-wrap items-center gap-x-3 gap-y-2">
            <span className="min-w-0 flex-[1_1_260px]"><b className="font-medium">Delete {view.name} for good?</b> <span className="text-sub">This deletes {made}. It cannot be undone.</span></span>
            <span className="flex gap-2"><Btn disabled={!!busy} onClick={() => setAsk(undefined)}>Keep it</Btn><Btn disabled={!!busy} onClick={onDelete} className="border-bad text-bad">{busy === 'delete' ? 'Deleting…' : 'Yes, delete it for good'}</Btn></span>
          </div>
        ) : (
          <div className="flex flex-wrap gap-2">
            <Btn disabled={!!busy} onClick={onRestore}>{busy === 'restore' ? 'Bringing it back…' : 'Bring it back'}</Btn>
            {view.deletable && <Btn ghost disabled={!!busy} onClick={() => setAsk('delete')}>Delete its files…</Btn>}
          </div>
        )}
      </Card>
    );
  }
  return (
    <div className="flex flex-col border-t border-line pt-3 text-[13px] leading-normal">
      {ask === 'discard' ? (
        <div role="alertdialog" aria-label="Discard this model?" className="flex flex-wrap items-center gap-x-3 gap-y-2">
          <span className="min-w-0 flex-[1_1_260px]"><b className="font-medium">Discard {view.name}?</b> <span className="text-sub">It leaves the Workshop’s list. Nothing is deleted, and you can bring it back.{view.open ? ' The round being made is stopped.' : ''}</span></span>
          <span className="flex gap-2"><Btn ghost disabled={!!busy} onClick={() => setAsk(undefined)}>Keep it</Btn><Btn disabled={!!busy} onClick={() => { setAsk(undefined); onDiscard(); }}>Discard it</Btn></span>
        </div>
      ) : (
        <Btn ghost disabled={!!busy} onClick={() => setAsk('discard')} className={cn('-ml-2.5 w-fit')}>{busy === 'discard' ? 'Discarding…' : 'Discard this model…'}</Btn>
      )}
    </div>
  );
}
