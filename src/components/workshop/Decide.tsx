'use client';
// What the owner decides on a model: the bar at the foot of its page (notes for the next round, and approve), written in
// while the pictures scroll above it; Alma's question once three rounds are made and nothing is approved; the character
// preset an approved version is, with who approved it when their assistant did, and the way to take that back; and discarding. Approving anything but a newest version with clean checks asks once more,
// naming the version.
import { useCallback, useEffect, useRef, useState } from 'react';
import type { WorkshopView } from '@/server/workshop/view';
import { Btn, Card } from '@/components/shell/atoms';
import { Reveal } from '@/components/shell/Reveal';
import { IconCheck } from '@/components/shell/icons';
import { fmtNum } from '@/components/lib/format';
import { againstApproving, faceWords, rigWords, standing, TAKEN_BACK, verdict, WORDS_MAX, type ForYou } from '@/lib/workshop';
import { cn } from '@/lib/utils';
import { Question, VerdictLine, whenAt } from './common';
import { PresetVoice } from './Voice';

export type Busy = 'notes' | 'approve' | 'take-back' | 'go' | 'tell' | 'again' | 'discard' | 'restore' | 'delete' | 'voice' | 'ask-voices' | 'heard-voices' | undefined;

/** Where the model stands, in words (lib/workshop.ts). */
export const standingOf = (view: WorkshopView): { next: string; bar: string } => standing({
  newest: view.versions[0]?.v, newestApproved: view.versions[0]?.approved, approved: view.preset?.v, notReady: view.preset && !view.preset.ready, waits: view.waits, rounds: view.rounds,
  ...(view.open ? { open: { v: view.open.v, round: view.open.round, mine: view.open.by === 'owner' } } : {}),
});

// ---- The notes being written: kept in this browser, each with the version they are about, until they are sent

const PREFIX = 'hh:workshop-notes:';
const kept = new Map<string, string>();              // for a visit with storage blocked
const keyOf = (id: string, v: number) => `${PREFIX}${id}:v${v}`;
function readNotes(key: string): string { try { return localStorage.getItem(key) ?? ''; } catch { return kept.get(key) ?? ''; } }
function writeNotes(key: string, s: string): void {
  if (s) kept.set(key, s); else kept.delete(key);
  try { if (s) localStorage.setItem(key, s); else localStorage.removeItem(key); } catch { /* kept above */ }
}
export interface Notes { text: string; set: (s: string) => void; older?: { v: number; text: string }; take: () => void; drop: () => void }
/** The notes on version `v`, and any written on an older one and never sent: they stay theirs until the owner takes them
 *  over, or drops them. */
export function useNotes(id: string, v: number | undefined): Notes {
  const [state, setState] = useState<{ of: string; text: string; older?: { v: number; text: string } }>({ of: '', text: '' });
  const read = useCallback(() => {
    if (v === undefined) return;
    const older = Array.from({ length: v - 1 }, (_, i) => v - 1 - i).map((n) => ({ v: n, text: readNotes(keyOf(id, n)) })).find((x) => x.text.trim());
    setState({ of: keyOf(id, v), text: readNotes(keyOf(id, v)), ...(older ? { older } : {}) });
  }, [id, v]);
  // eslint-disable-next-line react-hooks/set-state-in-effect -- the kept words, read once the page is in the browser
  useEffect(() => { read(); }, [read]);
  const mine = v !== undefined && state.of === keyOf(id, v);
  const set = (s: string) => { if (v === undefined) return; writeNotes(keyOf(id, v), s); setState((x) => ({ ...x, of: keyOf(id, v), text: s })); };
  const drop = () => { if (state.older) writeNotes(keyOf(id, state.older.v), ''); read(); };
  const take = () => { if (!state.older || v === undefined) return; writeNotes(keyOf(id, v), [state.text.trim(), state.older.text].filter(Boolean).join('\n').slice(0, WORDS_MAX)); drop(); };
  return { text: mine ? state.text : '', set, ...(mine && state.older ? { older: state.older } : {}), take, drop };
}

function SureApprove({ view, v, busy, onYes, onNo }: { view: WorkshopView; v: number; busy: Busy; onYes: () => void; onNo: () => void }) {
  const x = view.versions.find((y) => y.v === v);
  const newest = view.versions[0];
  const why = [
    x && newest && x !== newest ? `It is not the newest: v${newest.v} is.` : '',
    x?.changed ? `It is not what was handed in: ${x.changed}.` : '',
    (x && againstApproving({ gates: x.gates, sheet: !!x.items, noSheet: x.noSheet })) ?? '',
  ].filter(Boolean).join(' ');
  const then = x?.current ? 'It is approved already, but not by your last click; this is that click.' : view.preset ? `Films get v${v} from then on, in place of v${view.preset.v}.` : 'Blender films may use it from then on.';
  return (
    <Question label={`Approve v${v}?`} back={v === newest?.v && !x?.current ? 'approve' : `approve-${v}`} onNo={onNo} data-sure={v} className="text-[13px]">
      <span className="min-w-0 flex-[1_1_260px] leading-normal"><b className="font-medium">Approve v{v}{why ? ' all the same' : ''}?</b> <span className="text-sub">{why} {then}</span></span>
      <span className="flex flex-none gap-2"><Btn ghost data-no="" disabled={!!busy} onClick={onNo}>Not yet</Btn><Btn primary disabled={!!busy} onClick={onYes}>{busy === 'approve' ? 'Approving…' : `Yes, approve v${v}`}</Btn></span>
    </Question>
  );
}

export function DecideBar({ view, busy, error, clearError, notes, writing, setWriting, sure, setSure, onApprove, onNotes }: {
  view: WorkshopView; busy: Busy; error?: string; clearError: () => void; notes: Notes;
  writing: boolean; setWriting: (b: boolean) => void; sure?: number; setSure: (v?: number) => void; onApprove: (v: number) => void; onNotes: () => void;
}) {
  const box = useRef<HTMLTextAreaElement>(null);
  // the keyboard goes into the box when the owner opened it (Give notes, One more round), and at no other time
  const was = useRef(false);
  useEffect(() => { if (writing && !was.current) box.current?.focus({ preventScroll: true }); was.current = writing; }, [writing]);
  const newest = view.versions[0];
  if (!newest || view.discarded) return null;
  const can = !view.open;                      // a round is open: older versions can still be approved, notes wait
  if (!can && sure === undefined && !error) return null;
  const mine = can && !newest.current;
  const against = againstApproving({ gates: newest.gates, sheet: !!newest.items, noSheet: newest.noSheet }) ?? newest.changed;
  const asks = view.capped && !view.preset;    // Alma's question is on the page, and holds the way to another round
  const close = () => { setWriting(false); requestAnimationFrame(() => document.querySelector<HTMLElement>('[data-ask="notes"], [data-ask="more"]')?.focus({ preventScroll: true })); };
  return (
    <div role="region" aria-label="Your decision" data-decide="" tabIndex={-1} className="sticky bottom-0 z-20 mt-auto flex flex-col border-t border-edge-strong bg-bg/95 px-6 py-3 outline-none backdrop-blur max-[760px]:px-4">
      <Reveal open={writing && can && sure === undefined}>
        <div className="flex flex-col gap-2 pb-3" onKeyDown={(e) => { if (e.key === 'Escape') { e.stopPropagation(); close(); } }}>
          <label htmlFor="workshop-notes" className="lbl">Your notes on v{newest.v}</label>
          {notes.older && (
            <div data-older-notes={notes.older.v} className="flex flex-wrap items-center gap-x-3 gap-y-1.5 rounded-lg border border-line bg-well px-3 py-2 text-[12.5px] leading-normal">
              <span className="min-w-0 flex-[1_1_240px]">You wrote this on v{notes.older.v} and never sent it: <span className="text-sub">“{notes.older.text.length > 140 ? `${notes.older.text.slice(0, 139)}…` : notes.older.text}”</span></span>
              <span className="flex gap-2"><Btn onClick={() => { notes.take(); box.current?.focus({ preventScroll: true }); }} className="h-7 px-2.5 text-[12.5px]">Use it for v{newest.v}</Btn><Btn ghost onClick={() => { notes.drop(); box.current?.focus({ preventScroll: true }); }} className="h-7 px-2 text-[12.5px]">Drop it</Btn></span>
            </div>
          )}
          <textarea ref={box} id="workshop-notes" value={notes.text} maxLength={WORDS_MAX} rows={3} onChange={(e) => { notes.set(e.target.value); clearError(); }}
            onKeyDown={(e) => { if (e.key === 'Enter' && (e.metaKey || e.ctrlKey) && notes.text.trim() && !busy) { e.preventDefault(); onNotes(); } }}
            placeholder="A rounder belly, a smaller hat, the eyes a little further apart"
            className="scroll max-h-[32vh] min-h-[72px] w-full resize-y rounded-lg border border-edge bg-well px-3 py-2.5 text-[14px] leading-normal text-ink outline-none placeholder:text-mute focus:border-edge-strong max-[760px]:text-[16px]" />
          <span className="text-[12px] leading-normal text-sub">{view.capped ? `${view.rounds} rounds are made already; this starts one more. ` : ''}v{newest.v} stays as it is. The Modeler makes v{newest.v + 1} from your notes, and answers each one.</span>
        </div>
      </Reveal>
      {sure !== undefined ? (
        <SureApprove view={view} v={sure} busy={busy} onYes={() => onApprove(sure)} onNo={() => setSure(undefined)} />
      ) : can && (
        <div className="flex flex-wrap items-center gap-x-3 gap-y-2">
          <span className="flex min-w-0 flex-[1_1_180px] flex-col gap-0.5 text-[13px]">
            <span data-standing="" className="font-medium">{standingOf(view).bar}</span>
            <VerdictLine v={view.preset && !newest.current ? { ...verdict(newest.gates), words: `v${newest.v}: ${verdict(newest.gates).words}` } : verdict(newest.gates)} className="text-[12px]" />
          </span>
          <span className="flex flex-none flex-wrap gap-2">
            {writing
              ? <><Btn ghost disabled={!!busy} onClick={close}>Close</Btn><Btn primary={!mine || !!notes.text.trim()} disabled={!!busy || !notes.text.trim() || !!view.blocked} title={view.blocked} onClick={onNotes}>{busy === 'notes' ? 'Sending…' : `Send, start round ${view.rounds + 1}`}</Btn></>
              : !asks && <Btn data-ask="notes" primary={mine && !!against && !view.blocked} disabled={!!busy || !!view.blocked} title={view.blocked} onClick={() => setWriting(true)}>{view.preset ? 'Ask for a change' : 'Give notes'}</Btn>}
            {mine && !writing && <Btn data-ask="approve" primary={!against && !view.preset} disabled={!!busy} onClick={() => (against || view.preset ? setSure(newest.v) : onApprove(newest.v))}><IconCheck size={13} />{busy === 'approve' ? 'Approving…' : `Approve v${newest.v}`}</Btn>}
          </span>
        </div>
      )}
      {can && !writing && notes.older && !asks && <p className="m-0 pt-1.5 text-[12px] leading-normal text-sub">You have unsent notes from v{notes.older.v}: they are in the notes box.</p>}
      {can && view.blocked && !asks && <p className="m-0 pt-2 text-[12px] leading-normal text-sub">No notes for now. {view.blocked}</p>}
      {error && <p role="alert" className="m-0 flex items-baseline gap-3 pt-2 text-[12.5px] leading-normal text-bad"><span className="min-w-0">{error}</span><button type="button" onClick={clearError} className="flex-none cursor-pointer text-sub underline underline-offset-2 hover:text-ink">Dismiss</button></p>}
    </div>
  );
}

/** Alma asks how to go on once the rounds are at the cap and nothing is approved: the next round starts only on the
 *  owner's yes to it. */
export function CapAsk({ view, busy, onMore, onTalk }: { view: WorkshopView; busy: Busy; onMore: () => void; onTalk: () => void }) {
  return (
    <article data-cap-ask="" aria-label="Alma asks how to go on" className="flex min-w-0 flex-col gap-3 rounded-[10px] border border-edge-strong bg-panel px-4 py-3.5">
      <div className="flex min-w-0 items-center gap-2">
        <span aria-hidden="true" className="box-border size-[7px] flex-none rounded-full border-[1.5px] border-ink bg-bg" />
        <h2 className="m-0 min-w-0 text-[14px] font-medium leading-snug">{view.rounds} rounds are made. How shall we go on?</h2>
      </div>
      <p className="m-0 max-w-[760px] text-[13px] leading-normal text-ink-3">
        None of the {view.versions.length} versions is approved yet. When three rounds have not got there, more of the same notes seldom do: tell me what still bothers you and I may see another way to build it. Or I make one more round from your notes. You can still approve any version.
      </p>
      <div className="flex flex-wrap gap-2">
        <Btn disabled={!!busy} onClick={onTalk}>Talk it over with Alma</Btn>
        <Btn data-ask="more" disabled={!!busy || !!view.blocked} title={view.blocked} onClick={onMore}>One more round</Btn>
      </div>
    </article>
  );
}

/** An approval the owner's assistant made for them: who, what it looked at and when, and the way to take it back. */
function ApprovedForYou({ v, by, before, waits, busy, onTakeBack }: { v: number; by: ForYou; /** Another version was approved before it. */ before: boolean; /** Taken back, it is the one to decide on. */ waits: boolean; busy: Busy; onTakeBack?: () => void }) {
  const [sure, setSure] = useState(false);
  return (
    <div data-for-you={v} className="flex flex-col gap-2 border-t border-line pt-3 text-[13px] leading-normal">
      <div className="flex flex-wrap items-start justify-between gap-x-4 gap-y-2">
        <span className="flex min-w-0 flex-[1_1_260px] flex-col gap-0.5 [overflow-wrap:anywhere]">
          <span><b className="font-medium">Approved by {by.name}, for you</b><span className="text-sub">{whenAt(by.at)}</span></span>
          <span className="text-sub">{by.looked ? `Looked at: ${by.looked}` : 'It did not say what it looked at.'}</span>
          {by.despite?.map((d) => (
            <span key={d.said} data-despite={d.result} className={cn('mt-1 flex flex-col border-l pl-2.5', d.result === 'fail' ? 'border-bad/60' : 'border-warn/60')}>
              <span className="text-[12px] text-sub">{d.result === 'fail' ? 'Failed check' : 'Warning'} · {d.said.replace(/_/g, ' ')}</span>
              <span>Why it may stay: {d.reason}</span>
            </span>
          ))}
        </span>
        {onTakeBack && !sure && <Btn data-ask="take-back" disabled={!!busy} onClick={() => setSure(true)}>Take it back…</Btn>}
      </div>
      {onTakeBack && sure && (
        <Question label={`Take back the approval of v${v}?`} back="take-back" onNo={() => setSure(false)}>
          <span className="min-w-0 flex-[1_1_260px]"><b className="font-medium">Take back the approval of v{v}?</b> <span className="text-sub">{TAKEN_BACK(v, waits)}{before ? ' New films get the version that was approved before it.' : ''}</span></span>
          <span className="flex flex-none flex-wrap gap-2"><Btn ghost data-no="" disabled={!!busy} onClick={() => setSure(false)}>Leave it</Btn><Btn disabled={!!busy} onClick={onTakeBack}>{busy === 'take-back' ? 'Taking it back…' : 'Yes, take it back'}</Btn></span>
        </Question>
      )}
    </div>
  );
}

/** The bundle a film gets: the approved version, its rig, its mouth and its default voice. */
export function PresetCard({ view, busy, onTakeBack }: { view: WorkshopView; busy: Busy; onTakeBack: (v: number) => void }) {
  const p = view.preset;
  if (!p) return null;
  const approved = view.versions.find((v) => v.v === p.v);
  const said = verdict(approved?.gates);
  const facts: [string, string][] = [
    ['Version', `v${p.v}`], ['Style', `${p.style.id}${p.style.version ? ` v${p.style.version}` : ''}`], ['Height', p.height === null ? 'not known' : `${fmtNum(p.height)} m`],
    ['Rig', rigWords(p.rig)], ['Mouth', faceWords(p.face)],
  ];
  return (
    <Card data-preset={p.v} aria-label={view.type === 'character' ? 'Character preset' : 'Approved prop'} data-ready={p.ready} className={cn('flex flex-col gap-3 px-4 py-3.5', p.ready ? 'border-ink/60' : 'border-bad/60')}>
      <div className="flex flex-wrap items-baseline justify-between gap-x-4 gap-y-1">
        <span className="lbl">{view.type === 'character' ? 'Character preset' : 'Approved prop'}</span>
        {!p.ready ? <span className="text-[12.5px] font-medium text-bad">Not ready</span>
          : <span className="inline-flex items-center gap-1.5 text-[12.5px] font-medium"><IconCheck size={13} />Ready to cast</span>}
      </div>
      <dl className="m-0 grid grid-cols-[repeat(auto-fit,minmax(105px,1fr))] gap-x-4 gap-y-3">
        {facts.map(([k, x]) => <div key={k} className="flex min-w-0 flex-col gap-1"><dt className="text-[12px] text-sub">{k}</dt><dd className="m-0 text-[13px] leading-snug">{x}</dd></div>)}
        {view.type === 'character' && <PresetVoice voice={view.voice} />}
      </dl>
      {said.tone !== 'ok' && <VerdictLine v={said} className="text-[12.5px]" />}
{p.ready
        ? <p className="m-0 text-[12.5px] leading-normal text-sub">Blender films in the {p.style.id} style may use it. To put it into one, open the film’s Characters page and press Cast from the Workshop.</p>
        : (
          <p role="alert" data-not-ready="" className="m-0 text-[12.5px] leading-normal">
            {p.why ? `${p.why.charAt(0).toUpperCase()}${p.why.slice(1)}. ` : ''}
            <span className="text-sub">{p.noClick ? `The app’s record of approvals does not say that. If you want v${p.v}, look at it and press Approve v${p.v} again; if not, approve another.` : view.discarded ? 'Bring it back to use it.' : 'Films cannot use it as it is. Approve another version, or ask for a change, which makes a new one.'}</span>
          </p>
        )}
      {approved?.forYou && <ApprovedForYou key={p.v} v={p.v} by={approved.forYou} before={view.versions.some((v) => v.approved && !v.current)} waits={!view.open && view.versions[0]?.v === p.v} busy={busy} onTakeBack={view.discarded ? undefined : () => onTakeBack(p.v)} />}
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
          <Question label="Delete it for good?" back="delete" onNo={() => setAsk(undefined)}>
            <span className="min-w-0 flex-[1_1_260px]"><b className="font-medium">Delete {view.name} for good?</b> <span className="text-sub">This deletes {made}. It cannot be undone.</span></span>
            <span className="flex gap-2"><Btn data-no="" disabled={!!busy} onClick={() => setAsk(undefined)}>Keep it</Btn><Btn disabled={!!busy} onClick={onDelete} className="border-bad text-bad">{busy === 'delete' ? 'Deleting…' : 'Yes, delete it for good'}</Btn></span>
          </Question>
        ) : (
          <div className="flex flex-wrap gap-2">
            <Btn disabled={!!busy} onClick={onRestore}>{busy === 'restore' ? 'Bringing it back…' : 'Bring it back'}</Btn>
            {view.deletable && <Btn ghost data-ask="delete" disabled={!!busy} onClick={() => setAsk('delete')}>Delete its files…</Btn>}
          </div>
        )}
      </Card>
    );
  }
  return (
    <div className="flex flex-col border-t border-line pt-3 text-[13px] leading-normal">
      {ask === 'discard' ? (
        <Question label="Discard this model?" back="discard" onNo={() => setAsk(undefined)}>
          <span className="min-w-0 flex-[1_1_260px]"><b className="font-medium">Discard {view.name}?</b> <span className="text-sub">It leaves the Workshop’s list. Nothing is deleted, and you can bring it back.{view.open ? ' The round being made is stopped.' : ''}</span></span>
          <span className="flex gap-2"><Btn ghost data-no="" disabled={!!busy} onClick={() => setAsk(undefined)}>Keep it</Btn><Btn disabled={!!busy} onClick={() => { setAsk(undefined); onDiscard(); }}>Discard it</Btn></span>
        </Question>
      ) : (
        <Btn ghost data-ask="discard" disabled={!!busy} onClick={() => setAsk('discard')} className="-ml-2.5 w-fit">{busy === 'discard' ? 'Discarding…' : 'Discard this model…'}</Btn>
      )}
    </div>
  );
}
