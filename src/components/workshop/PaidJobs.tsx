'use client';
// "Waiting for you", at the top of a character's page: every paid job Alma had quoted for it. One that waits shows its price,
// what is sent and the owner's two answers; an answered one stays as a line (being made, failed, nobody knows if it was sent)
// until what it made is on the page; and what the model has cost always shows. All of it is the server's (workshop/jobs.ts), so
// a reload shows the same. Nothing is paid before a yes: the server writes the press on the job's card, and refuses one for
// anything but what the page showed. `children`: other rows that wait for the owner, above the prices.
//
// One press never answers two jobs: an answered card keeps its place and its height for a while, and whenever the list changes
// under the pointer the buttons rest for a moment.
import { useEffect, useRef, useState } from 'react';
import type { JobLine, PaidJob } from '@/server/workshop/jobs';
import type { WorkshopView } from '@/server/workshop/view';
import { Btn, Dot } from '@/components/shell/atoms';
import { fmtDate } from '@/components/lib/format';
import { dollars, euros } from '@/lib/workshop';
import { cn } from '@/lib/utils';
import type { Busy } from './Decide';

const REST_MS = 1200;
const HOLD_MS = 6000;

const listOf = (names: string[]): string => (names.length < 2 ? names.join('') : `${names.slice(0, -1).join(', ')} and ${names.at(-1)}`);

/** What a job makes, for someone who never heard of the service. */
function whatOf(j: PaidJob): { title: string; about: string } {
  if (j.kind === 'model') {
    return { title: `Generate the model for ${euros(j.eur)}?`, about: `${j.service} makes the whole figure ${j.files.length ? `from ${listOf(j.files)}` : 'from the words below'}, in a few minutes. The Modeler then gives it bones, a mouth and a blink, and checks it. Some come out in a shape the checks refuse; another try is another price, and is asked again.` };
  }
  if (j.kind === 'rig') return { title: `Buy its bones for ${euros(j.eur)}?`, about: `${j.service} works out how the figure bends, since the Modeler’s own way did not pass the checks. It may not pass them either.` };
  if (j.kind === 'voice-clone') return { title: `Clone a voice for ${euros(j.eur)}?`, about: `${j.service} copies ${listOf(j.files) || 'a voice made here'} into a voice that can say anything. Hearing it speak is a second, small price, asked on its own.` };
  if (j.kind === 'voice') {
    const [n, names] = [j.voices?.length ?? 0, listOf(j.voices ?? [])];
    return { title: `${n === 1 ? 'Make one voice' : n ? `Make ${n} voices` : 'Make these voices'} for ${euros(j.eur)}?`, about: `${j.service} speaks the character’s line${n === 1 ? ` as ${names}` : n ? ` as ${names}, once each` : ''}. You hear ${n === 1 ? 'it' : 'them'} on this page and choose.` };
  }
  return { title: `Pay ${euros(j.eur)} for ${j.service}?`, about: 'Alma asked for this for the model.' };
}

/** An answered job by what it makes, for the middle of a line: "the generated model", "Blade’s voice". */
function nameOf(j: Pick<JobLine, 'kind' | 'service' | 'voices'>): { it: string; many: boolean } {
  if (j.kind === 'model') return { it: 'the generated model', many: false };
  if (j.kind === 'rig') return { it: 'its bought bones', many: true };
  if (j.kind === 'voice-clone') return { it: 'the cloned voice', many: false };
  if (j.kind === 'voice') return j.voices?.length === 1 ? { it: `${j.voices[0]}’s voice`, many: false } : { it: j.voices?.length ? `the voices of ${listOf(j.voices)}` : 'the voices', many: true };
  return { it: `the job at ${j.service}`, many: false };
}
const first = (s: string): string => s.charAt(0).toUpperCase() + s.slice(1);

/** "at 22:54", with its day when that was not today. */
function when(at?: string): string {
  if (!at) return '';
  const d = new Date(at);
  return ` at ${d.toTimeString().slice(0, 5)}${d.toDateString() === new Date().toDateString() ? '' : `, ${fmtDate(at)}`}`;
}

const dot = (s: string): string => (/[.!?…]$/.test(s.trim()) ? s.trim() : `${s.trim()}.`);

/** An answered job in one plain line, and what the owner may do about it. `idle`: Alma is not at work, or it has taken
 *  longer than it should. */
export function lineOf(j: JobLine, idle: boolean): { text: string; more?: string; tone: 'running' | 'waiting' | 'done' | 'warn' | 'bad' } {
  const { it, many } = nameOf(j);
  const [is, was] = many ? ['are', 'were'] : ['is', 'was'];
  const price = j.eur === undefined ? '' : ` for ${euros(j.eur)}`;
  const yes = j.at ? `You said yes${when(j.at)}.` : '';
  const b = j.batch;
  const things = j.kind.startsWith('voice') ? 'voices' : 'parts';
  const made = (n: number) => `${n} of ${b!.of} ${things} ${n === 1 ? 'was' : 'were'} made`;
  const failed = b?.names?.failed.length ? `${listOf(b.names.failed)} failed` : `${b?.failed} failed`;
  const lost = b?.names?.lost.length ? listOf(b.names.lost) : `${b?.lost}`;
  const unsent = b?.unsent ? ` ${b.names?.unsent.length ? listOf(b.names.unsent) : `${b.unsent} of the ${b.of} ${things}`} ${b.unsent === 1 ? 'was' : 'were'} never sent, and cost nothing.` : '';
  const forNothing = (eur?: number) => `The connection broke or the work was stopped. You may have paid ${eur === undefined ? 'for it' : euros(eur)} and got nothing, and it is counted here. Look under Requests on fal.ai before you say yes to another.`;
  const forMade = b?.made ? ` You paid ${euros(b.madeEur)} for what was made.` : '';
  switch (j.state) {
    case 'given': return j.why ? { text: `${first(it)} will not be made${price}. ${yes}`, more: `${j.why} Nothing was paid. Ask Alma for a new price.`, tone: 'warn' } : { text: `${first(it)} ${is} to be made${price}. ${yes}`, more: 'Alma has not sent it to the service yet, so nothing is paid so far.', tone: 'waiting' };
    case 'making': {
      const some = b && b.made + b.failed ? `${made(b.made)}${b.failed ? `, ${failed}` : ''} so far. ` : '';
      return idle ? { text: `${first(it)} ${is} not here yet. ${yes}`, more: b ? `${some}What was sent is paid for. The rest is taking long.` : `It was sent and paid for${j.eur === undefined ? '' : ` (${euros(j.eur)})`}. This is taking long.`, tone: 'warn' }
        : { text: `${first(it)} ${is} being made${price}. ${yes}`, more: some.trim() || undefined, tone: 'running' };
    }
    case 'done': return { text: `${first(it)} ${is} made${price}. ${yes}`, more: j.kind === 'model' || j.kind === 'rig' ? 'The version made from it shows below once the Modeler hands it in.' : undefined, tone: 'done' };
    case 'failed': return b && b.failed < b.of
      ? { text: `${made(b.made)}, ${failed}. ${yes}`, more: `${j.why ? `${dot(j.why)} ` : ''}What failed is counted as €0 here; Billing on fal.ai says whether it was charged.${forMade}`, tone: 'bad' }
      : { text: `${first(it)} could not be made. ${yes}`, more: `${j.why ? `${dot(j.why)} ` : ''}Counted as €0 here; Billing on fal.ai says whether it was charged. Another try is a new price.`, tone: 'bad' };
    case 'unknown': return b && b.lost < b.of
      ? { text: `${made(b.made)}${b.failed ? `, ${failed}` : ''}; nobody knows whether ${lost} ${b.lost === 1 ? 'was' : 'were'} sent. ${yes}`, more: `${forNothing(b.lostEur)}${unsent}${forMade}`, tone: 'warn' }
      : { text: `Nobody knows whether ${it} ${was} sent. ${yes}`, more: forNothing(j.eur), tone: 'warn' };
    default: return { text: `The price for ${it} has changed. ${yes}`, more: `${j.why ? `${j.why} ` : ''}${j.at ? '' : 'Nothing was paid. '}Ask Alma for a new price.`, tone: 'warn' };
  }
}

/** Minutes after which a job that is under way may be asked after, whatever Alma is doing. */
const LONG_MIN = 15;
const longAgo = (at?: string): boolean => !!at && new Date().getTime() - Date.parse(at) > LONG_MIN * 60_000;

const BOX = 'flex min-w-0 flex-col gap-3 rounded-[10px] border bg-panel px-4 py-3.5';
const DOT = { warn: 'bg-warn', bad: 'bg-bad' } as const;

function Line({ j, alma, busy, rest, onTell }: { j: JobLine; alma: boolean; busy: Busy; rest: boolean; onTell: () => Promise<boolean> }) {
  const open = (j.state === 'given' && !j.why) || j.state === 'making';
  const idle = !alma || longAgo(j.at);
  const x = lineOf(j, idle);
  // the button is off while it sends, which takes the keyboard from it: it goes on to this job's box
  const tell = async (box: HTMLElement | null) => { if (await onTell()) box?.focus({ preventScroll: true }); };
  return (
    <div data-job-line={j.quote} data-state={j.state} className="flex min-w-0 flex-col gap-1.5 text-[13px] leading-normal">
      <span className="flex min-w-0 items-baseline gap-2">
        {x.tone === 'warn' || x.tone === 'bad' ? <span aria-hidden="true" className={cn('size-2 flex-none rounded-full', DOT[x.tone])} /> : <Dot state={x.tone} />}
        <span className={cn('min-w-0 [overflow-wrap:anywhere]', x.tone === 'bad' && 'text-bad')}>{x.text.trim()}</span>
      </span>
      {x.more && <span className="max-w-[760px] pl-4 text-[12.5px] text-sub [overflow-wrap:anywhere]">{x.more}</span>}
      {open && !idle && <span className="pl-4 text-[12.5px] text-sub">Alma is on it.</span>}
      {open && idle && (
        <span className="flex flex-wrap items-center gap-x-3 gap-y-1.5 pl-4">
          <Btn disabled={!!busy || rest} onClick={(e) => void tell(e.currentTarget.closest<HTMLElement>('[data-job-box]'))} className="h-7 px-2.5 text-[12.5px] max-[760px]:h-9">{busy === 'tell' ? 'Telling her…' : 'Tell Alma again'}</Btn>
          <span className="min-w-0 flex-[1_1_220px] text-[12.5px] text-sub">You can press this again: it is paid for once.</span>
        </span>
      )}
    </div>
  );
}

function Price({ j, several, busy, pressed, rest, onAnswer }: { j: PaidJob; /** More than one waits: the words tell them apart. */ several: boolean; busy: Busy; pressed: boolean; rest: boolean; onAnswer: (yes: boolean, box: HTMLElement) => void }) {
  const what = whatOf(j);
  const { spent, cap, after, over, said } = j.budget;
  const box = useRef<HTMLElement>(null);
  return (
    <article ref={box} data-paid-job={j.quote} aria-label={what.title} className={cn(BOX, 'border-edge-strong')}>
      <div className="flex min-w-0 items-center gap-2">
        <span aria-hidden="true" className="box-border size-[7px] flex-none rounded-full border-[1.5px] border-ink bg-bg" />
        <h2 className="m-0 min-w-0 text-[14px] font-medium leading-snug">{what.title}</h2>
      </div>
      <p className="m-0 max-w-[760px] text-[13px] leading-normal text-ink-3">{what.about}</p>
      {j.words && (
        <details open={several} className="max-w-[760px] text-[12.5px] leading-normal text-sub">
          <summary className="w-fit cursor-pointer hover:text-ink">The words that are sent</summary>
          <p className="m-0 mt-1.5 whitespace-pre-wrap rounded-lg border border-line bg-well px-3 py-2 text-ink-3 [overflow-wrap:anywhere]">{j.words}</p>
        </details>
      )}
      {over ? (
        <p className="m-0 max-w-[760px] text-[12.5px] leading-normal text-warn">This goes past the model’s limit of {euros(cap)}: it has cost {euros(spent)}, and would have cost {euros(after)}.{said ? '' : ' That was not so when Alma asked for the price, so ask her for it once more.'}</p>
      ) : <p className="m-0 text-[12.5px] leading-normal text-sub">You pay it on your fal.ai account, {dollars(j.usd)} in dollars.</p>}
      {j.lost && (
        <p role="note" data-lost-job={j.lost} className="m-0 max-w-[760px] text-[12.5px] leading-normal text-warn">
          An earlier try of the same may have been paid for already, and nothing came back. Look under Requests on fal.ai before you say yes.
        </p>
      )}
      <div className="flex flex-wrap gap-2">
        <Btn primary disabled={!!busy || rest || (over && !said)} onClick={() => onAnswer(true, box.current!)}>{pressed && busy === 'go' ? 'Sending…' : `Yes, pay ${euros(j.eur)}`}</Btn>
        <Btn disabled={!!busy || rest} onClick={() => onAnswer(false, box.current!)}>No, don’t make it</Btn>
      </div>
    </article>
  );
}

export function WaitingArea({ view, busy, alma, said, onAnswer, onTell, onDismiss, children }: {
  view: WorkshopView; busy: Busy; /** Alma is at work in the thread. */ alma: boolean; /** What the last press answered, when that has to be read. */ said?: string;
  onAnswer: (j: PaidJob, yes: boolean) => Promise<boolean>; onTell: (j: JobLine) => Promise<boolean>; onDismiss: () => void; children?: React.ReactNode;
}) {
  const { prices, answered, spent, cap } = view.jobs;
  // the card just answered: it keeps its place and height until the hold ends
  const [held, setHeld] = useState<{ j: PaidJob; yes: boolean; height: number }>();
  const [pressed, setPressed] = useState<string>();
  const head = useRef<HTMLHeadingElement>(null);
  const kept = useRef<HTMLDivElement>(null);
  const alert = useRef<HTMLDivElement>(null);
  // the list as it stands; when it changes, the buttons rest
  const list = [...prices.map((j) => j.card), ...answered.map((j) => `${j.card}:${j.state}`), held?.j.card ?? ''].join();
  const [seen, setSeen] = useState(list);
  const [resting, setResting] = useState(false);
  if (seen !== list) { setSeen(list); setResting(true); }
  useEffect(() => { if (!resting) return; const t = setTimeout(() => setResting(false), REST_MS); return () => clearTimeout(t); }, [resting, seen]);
  // the keyboard goes to what the press made of the card, and on to the heading when that goes
  useEffect(() => {
    if (!held) return;
    kept.current?.focus({ preventScroll: true });
    const t = setTimeout(() => { if (kept.current?.contains(document.activeElement)) head.current?.focus({ preventScroll: true }); setHeld(undefined); }, HOLD_MS);
    return () => clearTimeout(t);
  }, [held]);
  useEffect(() => { if (said) { alert.current?.focus({ preventScroll: true }); alert.current?.scrollIntoView({ block: 'nearest' }); } }, [said]);

  async function answer(j: PaidJob, yes: boolean, box: HTMLElement) {
    const height = box.offsetHeight;
    setPressed(j.card);
    if (await onAnswer(j, yes)) setHeld({ j, yes, height });
    setPressed(undefined);
  }
  const rows = [
    ...prices.filter((j) => j.card !== held?.j.card).map((j) => ({ order: j.order, key: j.card, price: j, line: undefined as JobLine | undefined })),
    ...answered.map((j) => ({ order: j.order, key: j.card, price: undefined as PaidJob | undefined, line: j as JobLine | undefined })),
    ...(held && !answered.some((j) => j.card === held.j.card) ? [{ order: held.j.order, key: held.j.card, price: undefined, line: undefined }] : []),
  ].sort((a, b) => a.order - b.order);
  const other = children !== undefined && children !== null && children !== false;
  const waits = prices.length > 0 || other;
  const sum = prices.reduce((n, j) => n + j.eur, 0);
  const title = prices.length > 1 ? `Waiting for you · ${prices.length} prices, ${euros(sum)} together` : prices.length ? `Waiting for you · a price, ${euros(sum)}` : waits ? 'Waiting for you' : 'Paid on fal.ai';
  return (
    <section aria-label={waits ? 'Waiting for you' : 'Paid on fal.ai'} data-paid={prices.length} className="flex flex-col gap-2.5">
      <div className="flex flex-wrap items-baseline justify-between gap-x-4 gap-y-1">
        <h2 ref={head} tabIndex={-1} className="lbl m-0 outline-none">{title}</h2>
        <span data-spent={spent} className="text-[12.5px] text-sub tabular-nums">Spent {euros(spent)} of {euros(cap)}</span>
      </div>
      {said && (
        <div ref={alert} role="alert" tabIndex={-1} data-said="" className="flex items-baseline gap-3 rounded-[10px] border border-bad/60 px-4 py-3 text-[13px] leading-normal text-bad outline-none">
          <span className="min-w-0 flex-1 [overflow-wrap:anywhere]">{dot(said)}</span>
          <button type="button" onClick={() => { onDismiss(); head.current?.focus({ preventScroll: true }); }} className="flex-none cursor-pointer text-[12.5px] text-sub underline underline-offset-2 hover:text-ink">Dismiss</button>
        </div>
      )}
      {children}
      {rows.map(({ key, price, line }) => {
        if (price) return <Price key={key} j={price} several={prices.length > 1} busy={busy} pressed={pressed === key} rest={resting} onAnswer={(yes, box) => void answer(price, yes, box)} />;
        const mine = held?.j.card === key ? held : undefined;
        return (
          <div key={key} data-job-box={key} ref={mine ? kept : undefined} tabIndex={-1} style={mine && { minHeight: mine.height }} className={cn(BOX, 'border-line outline-none', mine && 'border-edge-strong')}>
            {line ? <Line j={line} alma={alma} busy={busy} rest={resting} onTell={() => onTell(line)} />
              : <span data-answered={mine?.yes ? 'yes' : 'no'} className="text-[13px] leading-normal">{mine?.yes ? 'You said yes. It is on its way.' : 'You said no. Nothing was paid, and this price is closed.'}</span>}
          </div>
        );
      })}
    </section>
  );
}
