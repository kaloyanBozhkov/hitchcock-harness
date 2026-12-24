'use client';
// What costs money on a model's page: each paid job Alma had quoted for it, with its price, what is sent and what the model
// has spent, and the owner's two answers. Nothing is paid before the first of them. The server writes the press on the
// job's card (workshop/jobs.ts), and refuses one for a price that changed since the page showed it.
import type { PaidJob } from '@/server/workshop/jobs';
import type { WorkshopView } from '@/server/workshop/view';
import { Btn } from '@/components/shell/atoms';
import { euros } from '@/lib/workshop';
import type { Busy } from './Decide';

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

function Job({ j, busy, onAnswer }: { j: PaidJob; busy: Busy; onAnswer: (yes: boolean) => void }) {
  const what = whatOf(j);
  const { spent, cap, after, over, said } = j.budget;
  return (
    <article data-paid-job={j.quote} aria-label={what.title} className="flex min-w-0 flex-col gap-3 rounded-[10px] border border-edge-strong bg-panel px-4 py-3.5">
      <div className="flex min-w-0 items-center gap-2">
        <span aria-hidden="true" className="box-border size-[7px] flex-none rounded-full border-[1.5px] border-ink bg-bg" />
        <h2 className="m-0 min-w-0 text-[14px] font-medium leading-snug">{what.title}</h2>
      </div>
      <p className="m-0 max-w-[760px] text-[13px] leading-normal text-ink-3">{what.about}</p>
      {j.words && (
        <details className="max-w-[760px] text-[12.5px] leading-normal text-sub">
          <summary className="w-fit cursor-pointer hover:text-ink">The words that are sent</summary>
          <p className="m-0 mt-1.5 whitespace-pre-wrap rounded-lg border border-line bg-well px-3 py-2 text-ink-3 [overflow-wrap:anywhere]">{j.words}</p>
        </details>
      )}
      <p className={over ? 'm-0 text-[12.5px] leading-normal text-warn' : 'm-0 text-[12.5px] leading-normal text-sub'}>
        {over ? `This goes past the model’s limit of ${euros(cap)}: it has cost ${euros(spent)}, and would have cost ${euros(after)}.${said ? '' : ' That was not so when Alma asked for the price, so ask her for it once more.'}` : `${spent ? `This model has cost ${euros(spent)} so far` : 'This model has cost nothing so far'}, and may cost ${euros(cap)}.`}{(!over || said) && <> You pay it on your fal.ai account, about ${j.usd.toFixed(2)} in dollars.</>}
      </p>
      <div className="flex flex-wrap gap-2">
        <Btn primary disabled={!!busy || (over && !said)} onClick={() => onAnswer(true)}>{busy === 'go' ? 'Sending…' : `Yes, pay ${euros(j.eur)}`}</Btn>
        <Btn disabled={!!busy} onClick={() => onAnswer(false)}>Not now</Btn>
      </div>
    </article>
  );
}

export function PaidJobs({ view, busy, onAnswer }: { view: WorkshopView; busy: Busy; onAnswer: (j: PaidJob, yes: boolean) => void }) {
  if (!view.paid.length) return null;
  return (
    <section aria-label="Waiting for your yes" data-paid={view.paid.length} className="flex flex-col gap-2.5">
      <span className="lbl">Waiting for you · {view.paid.length === 1 ? 'a price' : `${view.paid.length} prices`}</span>
      {view.paid.map((j) => <Job key={j.card} j={j} busy={busy} onAnswer={(yes) => onAnswer(j, yes)} />)}
    </section>
  );
}
