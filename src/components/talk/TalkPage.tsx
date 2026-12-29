'use client';
// One talk (/talk/<slug>): the owner tells it on their phone, in as many parts as they like. It stands alone (Shell.tsx), one column of
// 480 px at most, as the record page does. The one big button is at the foot, under the thumb: Record, Pause, Go on. Pause ends the
// part, so the phone may lock while they think. While it records there is nothing else to press, and the questions stay in sight.
import Link from 'next/link';
import { useParams } from 'next/navigation';
import { useEffect, useRef, useSyncExternalStore } from 'react';
import { LANGUAGES, type TalkView } from '@/lib/talk';
import { Card } from '@/components/shell/atoms';
import { Loading } from '@/components/shell/StageTitle';
import { Choice, clock, isMic, Mark, Meter, MicNote, Note, Tap } from '@/components/record/parts';
import type { Recorder } from '@/components/record/recorder';
import { useMicBefore } from '@/components/record/useRecorder';
import { cn } from '@/lib/utils';
import { ComingPart, NewPart, Part } from './Part';
import { allOnMac, askWhich, beforeDone, big, countWords, doneWords, gapWords, holeWords, lastWords, partWords, screenWords, troubleWords, wishWords } from './say';
import { learnt, nothingLearnt, watchLearnt } from './dark';
import { Stray } from './Stray';
import { ACCEPT } from './picked';
import { useAsksBeforeClosing, useTalk, type TalkStore } from './useTalk';

const QUIET_SECONDS = 20;
const useLearnt = () => useSyncExternalStore(watchLearnt, learnt, nothingLearnt);
/** Whether this browser knows of keeping a screen on at all. */
const useCanLock = () => useSyncExternalStore(() => () => undefined, () => 'wakeLock' in navigator, () => true);
const useQuiet = (recorder: Recorder): boolean => useSyncExternalStore(recorder.subscribe, () => (recorder.running().quiet ?? 0) >= QUIET_SECONDS, () => false);

const HINT = 'Long pauses are fine, and so is saying it twice.';
const SMALL = 'm-0 text-[13px] leading-normal [overflow-wrap:anywhere]';

function Prompts({ prompts, large }: { prompts: string[]; large: boolean }) {
  return (
    <ul role="list" aria-label="What to talk about" className="m-0 flex list-none flex-col gap-2 p-0">
      {prompts.map((p, i) => <li key={i} dir="auto" className={cn('border-l-2 border-edge-strong pl-3 leading-snug text-ink-2 [overflow-wrap:anywhere]', large ? 'text-[20px]' : 'text-[17px]')}>{p}</li>)}
    </ul>
  );
}

/** What is to be known while it records: each line is there only when it is so. */
function WhileItRuns({ store }: { store: TalkStore }) {
  const { recorder, mic, sending, gap } = store;
  const screen = screenWords(useLearnt(), !!mic.dims);
  // one at a time records, and the others have ended
  const mine = sending.find((s) => !s.ended);
  const quiet = useQuiet(recorder);
  const trouble = troubleWords(sending, true);
  return (
    <>
      <Meter recorder={recorder} className="text-[28px]" />
      <p className={cn(SMALL, 'text-sub')}>{mine?.saved ? `Saved up to ${clock(mine.saved)}` : 'Recording'}</p>
      {screen && !screen.bad && <p className={cn(SMALL, 'text-sub')}>{screen.text}</p>}
      <div role="status" className={cn(SMALL, 'flex flex-col gap-1 text-warn empty:sr-only')}>
        {quiet && <span>I hear nothing. Is the microphone covered?</span>}
        {trouble && <span>{trouble}</span>}
        {mic.off && <span>Your phone keeps the microphone from this page just now.</span>}
        {!mic.off && mic.holes && <span>{holeWords(mic.holes)}</span>}
        {gap && <span>{gapWords(gap)}</span>}
        {screen?.bad && <span>{screen.text}</span>}
      </div>
    </>
  );
}

const lengthOf = (view: TalkView, take: string | undefined): number | undefined => view.parts.flatMap((p) => [p, ...(p.others ?? [])]).find((r) => r.take === take)?.seconds;

/** The foot of the page, always there. */
function Foot({ view, store, button }: { view: TalkView; store: TalkStore; button: React.RefObject<HTMLButtonElement | null> }) {
  const { mic, recorder, sending, last, notice, record, again, wish, choose: chosen } = store;
  const before = useMicBefore();
  const [known, canLock] = [useLearnt(), useCanLock()];
  // its buttons go with the answer: the focus goes to the one that is always there
  const choose = (id?: string) => { button.current?.focus({ preventScroll: true }); chosen(id); };
  const runs = mic.phase === 'recording';
  const idle = mic.phase === 'idle';
  const trouble = before === 'none' ? before : isMic(mic.problem) ? mic.problem : undefined;
  const which = idle ? askWhich(last, view, sending) : undefined;
  const at = idle ? wish ? { text: wishWords(wish.loose) } : which ?? lastWords(last, mic, view, sending) : undefined;
  const stuck = idle ? troubleWords(sending, false) : undefined;
  const off = idle ? !view.room || trouble === 'none' : !runs;
  const some = view.parts.length > 0 || sending.length > 0;
  // on a page this low it would lie over the buttons of a word that is put right (Mend.tsx)
  return (
    <footer className="sticky bottom-0 z-10 flex [@media(max-height:500px)]:group-has-[[data-mending]]/talk:static flex-col gap-2 border-t border-line bg-bg px-4 pb-[max(12px,env(safe-area-inset-bottom))] pt-3">
      {notice && <p role="alert" className={cn(SMALL, 'text-bad')}>{notice}</p>}
      {idle && trouble && <MicNote problem={trouble} waits={sending.some((s) => s.loose)} onTry={() => record(again?.part)} />}
      {idle && !view.room && <Note alert>Your Mac has no room for a recording. Free some space first.</Note>}
      {runs && <WhileItRuns store={store} />}
      <p role="status" className={cn(SMALL, 'text-[15px] empty:sr-only', (at && 'bad' in at && at.bad) || stuck ? 'text-warn' : 'text-sub')}>
        {[at?.text, idle && !which && !wish ? holeWords(last?.holes, last?.seconds, lengthOf(view, last?.take)) : undefined, stuck].filter(Boolean).join(' ') || (mic.phase === 'asking' ? 'Waiting for the microphone…' : mic.phase === 'stopping' ? 'Stopping…' : idle && !some ? HINT : '')}
      </p>
      {which?.id && (
        <div className="flex flex-wrap gap-2">
          <Tap className="flex-1 justify-center" onClick={() => choose(which.id)}>Use the new one</Tap>
          <Tap className="flex-1 justify-center" onClick={() => choose()}>Keep the old one</Tap>
        </div>
      )}
      {idle && screenWords(known, undefined, canLock) && <p className={cn(SMALL, 'text-warn')}>{screenWords(known, undefined, canLock)!.text}</p>}
      {/* one button from Record to Pause and back, never `disabled` while it has the focus: a screen reader stays on it */}
      <button ref={button} type="button" aria-disabled={off || undefined} onClick={off ? undefined : runs ? recorder.stop : () => record()}
        className={cn('inline-flex min-h-16 w-full cursor-pointer items-center justify-center gap-3 rounded-full border-0 px-6 py-2 text-[20px] font-semibold text-bg aria-disabled:cursor-not-allowed aria-disabled:opacity-50', runs ? 'bg-bad' : 'bg-ink')}>
        <Mark stop={runs} className="size-4" />{runs || mic.phase === 'stopping' ? 'Pause' : some ? 'Go on' : 'Record'}
      </button>
    </footer>
  );
}

function Parts({ view, store, onRecord, onGone }: { view: TalkView; store: TalkStore; onRecord: (part: string) => void; onGone: () => void }) {
  const { sending, others } = store;
  const known = new Set(view.parts.map((p) => p.take));
  const fresh = sending.filter((s) => s.ended && s.trouble !== 'gone' && !known.has(s.take));
  const left = others.filter((c) => c.bytes > 0 && !known.has(c.take));
  if (!view.parts.length && !fresh.length && !left.length) return null;
  return (
    <Card aria-label="The parts">
      <ol role="list" className="m-0 list-none p-0">
        {view.parts.map((p) => <Part key={p.part} part={p} sending={sending.find((s) => s.take === p.take)} store={store} onRecord={onRecord} />)}
        {left.map((c) => <ComingPart key={c.take} coming={c} onKeep={(x) => void store.keepWhatCame(x)} />)}
        {fresh.map((s) => <NewPart key={s.take} sending={s} again={view.parts.find((p) => p.part === s.part)?.n} store={store} onGone={onGone} />)}
      </ol>
    </Card>
  );
}

/** A voice memo that is there already, or any other recording. */
function AddRecording({ store, room }: { store: TalkStore; room: boolean }) {
  const picker = useRef<HTMLInputElement>(null);
  const { add, adding, addError } = store;
  return (
    <div className="flex flex-col gap-1.5">
      <input ref={picker} type="file" accept={ACCEPT} hidden aria-label="Add a recording" onChange={(e) => {
        const file = e.target.files?.[0];
        // the same file can be picked once more
        e.target.value = '';
        if (file) void add(file);
      }} />
      <Tap disabled={adding || !room} className="self-start px-4" onClick={() => picker.current?.click()}>{adding ? 'Reading the file…' : 'Add a recording'}</Tap>
      <p role={addError ? 'alert' : undefined} className={cn(SMALL, addError ? 'text-bad' : 'text-sub')}>{addError ?? 'It becomes the next part. From Voice Memos: tap Share, then Save to Files.'}</p>
    </div>
  );
}

function Done({ view, store }: { view: TalkView; store: TalkStore }) {
  if (!view.parts.length) return null;
  if (view.done) return <Note>{doneWords(view, store.sending, store.elsewhere)}</Note>;
  return (
    <div className="flex flex-col gap-2">
      <Tap disabled={!allOnMac(store.sending, store.elsewhere)} className="h-12 w-full justify-center text-[16px]" onClick={() => void store.act('done', {})}>I’m done</Tap>
      <p role="status" className={cn(SMALL, 'text-center text-sub')}>{beforeDone(store.sending, store.elsewhere)}</p>
    </div>
  );
}

export function TalkPage() {
  const { slug } = useParams<{ slug: string }>();
  const store = useTalk(slug);
  const { view, error, mic, sending, wish, again, record, neverMind } = store;
  const button = useRef<HTMLButtonElement>(null);
  // a recording that runs, or that the browser did not store, is lost with the page
  useAsksBeforeClosing(mic.phase !== 'idle' || !!wish?.loose || sending.some((s) => s.loose));
  const idle = mic.phase === 'idle';
  // the questions are at the top, and in sight from the first second
  useEffect(() => { if (!idle) window.scrollTo(0, 0); }, [idle]);
  if (!view) return <main className="mx-auto flex min-h-dvh w-full max-w-[480px] flex-col justify-center gap-4 p-4">{error ? <><Note alert>{error}</Note><Stray slug={slug} sending={sending} /></> : <Loading error="Opening your talk…" />}</main>;
  // its own button goes while it records: the one that ends it takes the focus
  const recordAgain = (part: string) => { button.current?.focus({ preventScroll: true }); record(part); };
  return (
    <main className="group/talk mx-auto flex min-h-dvh w-full max-w-[480px] flex-col">
      <header className="sticky top-0 z-10 flex flex-col gap-0.5 border-b border-line bg-bg px-4 pb-3 pt-[max(12px,env(safe-area-inset-top))]">
        <h1 className="m-0 line-clamp-2 text-[17px] font-semibold leading-snug tracking-[-0.01em] [overflow-wrap:anywhere]">{view.title}</h1>
        <p className="m-0 text-[13px] text-sub">{countWords(view, sending)}</p>
        {error && idle && <p role="alert" className={cn(SMALL, 'mt-1.5 text-warn')}>{error} What you see here may be old.</p>}
      </header>
      <div className="flex flex-1 flex-col gap-5 px-4 pb-8 pt-4">
        {!idle && again && (
          <div className="flex flex-wrap items-center justify-between gap-x-3 gap-y-2">
            <p className="m-0 min-w-0 flex-[1_1_180px] text-[15px] leading-normal text-sub">{big(partWords(again.n))} again. The old one counts until the new one is there.</p>
            <Tap className="px-4" aria-label={`Never mind: ${partWords(again.n)} stays as it was`} aria-disabled={mic.phase === 'stopping' || undefined} onClick={() => { button.current?.focus({ preventScroll: true }); neverMind(); }}>Never mind</Tap>
          </div>
        )}
        {view.prompts.length > 0 ? <Prompts prompts={view.prompts} large={!idle} /> : !idle && <p className="m-0 text-[20px] leading-snug text-sub">{HINT}</p>}
        {idle && (
          <>
            <Stray slug={slug} sending={sending} />
            <Parts view={view} store={store} onRecord={recordAgain} onGone={() => button.current?.focus({ preventScroll: true })} />
            <AddRecording store={store} room={view.room} />
            <div className="flex flex-col gap-1.5">
              <div className="flex flex-wrap items-center gap-x-3 gap-y-2">
                <span className="text-[15px] text-sub">I speak</span>
                <Choice name="The language you speak" options={LANGUAGES} value={view.language} onPick={(language) => void store.act('language', { language })} />
              </div>
              <p className={cn(SMALL, 'text-sub')}>One language in each part. This is for the next one.</p>
            </div>
            <Done view={view} store={store} />
            <Link href="/talk" className="inline-flex min-h-11 items-center self-start text-[15px] text-sub underline underline-offset-4">All talks</Link>
          </>
        )}
      </div>
      <Foot view={view} store={store} button={button} />
    </main>
  );
}
