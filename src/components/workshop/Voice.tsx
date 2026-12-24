'use client';
// A character's default voice on its page: the one it has, or that one it has is not used and why; the voices made for it in
// voice rounds, the library's and the ones it had before, each to hear and to choose; and asking Alma for new ones. What a
// voice may be, which one is chosen and how far a round has come is the server's word (server/workshop/voice.ts, jobs.ts);
// choosing is a click like approving. A round's price and its go are the paid jobs' own cards, at the top of the page.
// Until a voice is chosen the newest round lies open; after that every other voice is folded away.
import { useEffect, useRef, useState } from 'react';
import type { VoiceOption, WorkshopVoice } from '@/server/workshop/voice';
import type { WorkshopView } from '@/server/workshop/view';
import { PlayButton, PlayLine } from '@/components/media/Sound';
import { useJson } from '@/components/pages/postCommon';
import { Btn, Card } from '@/components/shell/atoms';
import { IconCheck, IconChevronDown } from '@/components/shell/icons';
import { Reveal } from '@/components/shell/Reveal';
import { euros, pitchWord, voicesComing, WORDS_MAX } from '@/lib/workshop';
import { cn } from '@/lib/utils';
import type { Busy } from './Decide';
import { bringIntoView, Question } from './common';

const first = (s: string, up: boolean): string => `${up ? s.charAt(0).toUpperCase() : s.charAt(0).toLowerCase()}${s.slice(1)}`;
/** "Roger", "a cloned voice": in the middle of a sentence. */
const called = (o: VoiceOption): string => (/^A /.test(o.name) ? first(o.name, false) : o.name);
const roundWords = (round: string): string => (/^r?\d+$/.test(round) ? `Round ${round.replace(/^r/, '')}` : first(round, true));
export const voicesWords = (n: number): string => (n === 1 ? '1 voice' : `${n} voices`);

/** To the voice card, the keyboard with it. */
export const goToVoices = (): void => bringIntoView(document.querySelector<HTMLElement>('[data-voice-card]'), true, true);

/** To a round that is ready to hear, once the fold it may be in has opened. */
export const goToRound = (round: string): void => { setTimeout(() => bringIntoView(document.querySelector<HTMLElement>(`[data-voice-round="${CSS.escape(round)}"]`), true, true), 260); };

/** The voice in the preset's facts: its name to hear, or that there is none, or none a film would use. */
export function PresetVoice({ voice }: { voice?: WorkshopVoice }) {
  const now = voice?.now;
  return (
    <div data-voice={!now ? 'none' : now.use ? 'use' : 'unused'} className="flex min-w-0 flex-col gap-1">
      <dt className="text-[12px] text-sub">Voice</dt>
      <dd className="m-0 flex min-w-0 flex-col gap-0.5 text-[13px] leading-snug">
        {!now ? <span className="text-sub">no default voice yet</span> : now.use ? (
          <span className="flex min-w-0 items-center gap-2">
            {now.play && <PlayButton path={now.play} label={`the voice, ${called(now)}`} className="-my-1 size-6" />}
            <span className="min-w-0 [overflow-wrap:anywhere]">{now.name}</span>
          </span>
        ) : <span className="text-bad">{now.name}, not used</span>}
        <button type="button" onClick={goToVoices} className="w-fit cursor-pointer border-0 bg-transparent p-0 text-left text-[12px] text-sub underline underline-offset-2 hover:text-ink">{!now ? 'Choose one' : now.use ? 'Change it' : 'See why'}</button>
      </dd>
    </div>
  );
}

/** `asking`: the second question about this voice, in the place of its button. `fixed`: it cannot be chosen from here. */
function Row({ o, busy, onUse, asking, fixed }: { o: VoiceOption; busy: Busy; onUse: (o: VoiceOption) => void; asking?: React.ReactNode; fixed?: boolean }) {
  const figures = [o.hz && `${Math.round(o.hz)} Hz`, ...o.settings].filter(Boolean).join(', ');
  const facts = [o.hz && pitchWord(o.hz), o.service, o.film && `from ${o.film}`].filter(Boolean).join(' · ');
  return (
    <li data-voice-option={o.key} data-refused={o.refused ? '' : undefined} className="grid grid-cols-[32px_minmax(0,1fr)_auto] items-center gap-x-3 gap-y-1.5 border-t border-line px-3 py-2.5 first:border-t-0">
      {o.play ? <PlayButton path={o.play} label={o.n ? `voice ${o.n}, ${called(o)}` : called(o)} /> : <span />}
      <span className="flex min-w-0 flex-col gap-0.5">
        <span className="text-[13px] leading-snug [overflow-wrap:anywhere]">{o.n && <span className="text-sub">Voice {o.n} · </span>}<span className="font-medium">{o.name}</span>{o.words && <span className="text-sub"> · {o.words}</span>}</span>
        {facts && <span title={figures || undefined} className="text-[12px] leading-snug text-sub [overflow-wrap:anywhere]">{facts}</span>}
      </span>
      {o.current ? <span className="inline-flex items-center gap-1.5 text-[12px] font-medium"><IconCheck size={12} />Default</span>
        : !o.refused && !asking && !fixed && <Btn data-ask={`voice-${o.key}`} disabled={!!busy} onClick={() => onUse(o)} aria-label={`Use this voice: ${o.n ? `voice ${o.n}, ` : ''}${called(o)}`} className="h-8 px-2.5 text-[12.5px]">Use this voice</Btn>}
      {o.play && <PlayLine path={o.play} idle seconds={o.seconds} className="col-span-2 col-start-2" />}
      {asking && <div className="col-span-3">{asking}</div>}
      {o.refused && <span className="col-span-2 col-start-2 text-[12px] leading-snug text-sub">{o.refused}</span>}
      {o.clone && !o.refused && <span className="col-span-2 col-start-2 text-[12px] leading-snug text-sub">fal.ai deletes a clone after 7 unused days. The recording it was made from is kept with it, so it can be made again{o.clone.eur ? `, for about ${euros(o.clone.eur)}` : ''}.</span>}
    </li>
  );
}
const List = ({ children, label }: { children: React.ReactNode; label: string }) => <ul aria-label={label} className="m-0 flex list-none flex-col rounded-lg border border-line bg-well p-0">{children}</ul>;

/** A line that opens what is under it. */
function Fold({ label, open, onFlip, children, ...rest }: { label: string; open: boolean; onFlip: () => void; children: React.ReactNode } & Record<`data-${string}`, string>) {
  return (
    <div className="flex flex-col gap-1.5" {...rest}>
      <button type="button" aria-expanded={open} onClick={onFlip} className="-mx-1 flex w-fit cursor-pointer items-center gap-1.5 rounded-md border-0 bg-transparent px-1 py-1 text-[12.5px] font-medium text-sub transition-colors hover:text-ink">
        <IconChevronDown size={13} className={cn('transition-transform duration-200', !open && '-rotate-90')} />{label}
      </button>
      <Reveal open={open}>{children}</Reveal>
    </div>
  );
}
/** The same, opened and closed by the owner alone. */
function OwnFold({ label, children, ...rest }: { label: string; children: React.ReactNode } & Record<`data-${string}`, string>) {
  const [open, setOpen] = useState(false);
  return <Fold label={label} open={open} onFlip={() => setOpen((x) => !x)} {...rest}>{children}</Fold>;
}

type Pick = { busy: Busy; onUse: (o: VoiceOption) => void; asking: (o: VoiceOption) => React.ReactNode };
/** Voices that can be chosen, and the ones that cannot behind one line, each with why. */
function Voices({ options, label, none, busy, onUse, asking }: Pick & { options: VoiceOption[]; label: string; none?: string }) {
  const rows = (o: VoiceOption) => <Row key={o.key} o={o} busy={busy} onUse={onUse} asking={asking(o)} />;
  const cannot = options.filter((o) => o.refused);
  const can = options.filter((o) => !o.refused);
  return (
    <div className="flex flex-col gap-1.5">
      {can.length ? <List label={label}>{can.map(rows)}</List> : none && <p className="m-0 text-[12.5px] leading-normal text-sub">{none}</p>}
      {cannot.length > 0 && <OwnFold label={`${cannot.length} that can’t be the default`}><List label={`${label}, that cannot be the default`}>{cannot.map(rows)}</List></OwnFold>}
    </div>
  );
}

/** Read again whenever the default changes (`of`), so that its mark is where it belongs. */
function LibraryList({ id, of, ...pick }: Pick & { id: string; of?: string }) {
  const { data, error } = useJson<{ voices: VoiceOption[] }>(`/api/workshop/${encodeURIComponent(id)}/voices`, of ?? 'none');
  if (!data) return <p className={cn('m-0 text-[12.5px]', error ? 'text-bad' : 'text-sub')}>{error ?? 'Reading the library…'}</p>;
  return <Voices options={data.voices.map((o) => ({ ...o, current: o.of && o.of === of ? true : undefined }))} label="Voices in the library" none={data.voices.length ? 'No voice in the library can be a default voice.' : 'No voices in the library yet. A voice picked in a film lands there.'} {...pick} />;
}

/** How far a round of voices has come, in the server's words and as the rows at the top of the page have it; undefined when
 *  none is under way. After `asked` and `failed` the owner may ask again. */
export function roundUnderWay(view: WorkshopView): { state: 'asked' | 'priced' | 'given' | 'making' | 'failed'; words: string } | undefined {
  const count = (list: { kind: string; voices?: string[] }[]) => list.filter((j) => j.kind.startsWith('voice')).reduce((n, j) => n + (j.voices?.length ?? 1), 0);
  const inState = (state: string) => count(view.jobs.answered.filter((j) => j.state === state && voicesComing(j)));
  const making = inState('making');
  if (making) return { state: 'making', words: `${voicesWords(making)} ${making === 1 ? 'is' : 'are'} being made. ${making === 1 ? 'It shows' : 'They show'} here to hear and choose.` };
  const given = inState('given');
  if (given) return { state: 'given', words: `You said yes to ${voicesWords(given)}. ${given === 1 ? 'It shows' : 'They show'} here once Alma has had ${given === 1 ? 'it' : 'them'} made.` };
  const priced = count(view.jobs.prices);
  if (priced) return { state: 'priced', words: `The price of ${voicesWords(priced)} waits for your yes, at the top of this page.` };
  const asked = view.voice?.asked;
  if (asked) return { state: 'asked', words: `Alma was asked for voices at ${new Date(asked.at).toTimeString().slice(0, 5)}. Their price shows at the top of this page first; nothing is paid before your yes.` };
  return count(view.jobs.answered.filter((j) => j.state !== 'done')) ? { state: 'failed', words: 'The voices you said yes to are not all here: the top of this page says why. You can ask for others.' } : undefined;
}

/** New voices to hear, as a row of the waiting area at the top of the page; undefined with none. A price and voices being
 *  made are the paid jobs' own rows there. */
export function voiceRow(view: WorkshopView, onHear: () => void): React.ReactNode {
  const ready = view.voice?.ready;
  if (view.discarded || !ready) return undefined;
  const one = ready.n === 1;
  return (
    <div data-voices-ready={ready.round} className="flex min-w-0 flex-wrap items-center gap-x-3 gap-y-2 rounded-[10px] border border-edge-strong bg-panel px-4 py-3 text-[13px] leading-normal">
      <span className="flex min-w-0 flex-[1_1_220px] items-center gap-2"><span aria-hidden="true" className="box-border size-[7px] flex-none rounded-full border-[1.5px] border-ink bg-bg" /><span className="font-medium">{voicesWords(ready.n)} {one ? 'is' : 'are'} ready to hear</span></span>
      <Btn onClick={onHear}>Hear {one ? 'it' : 'them'}</Btn>
    </div>
  );
}

/** `others`: whether the voices beside the default are open; the page opens them when new ones are ready to hear. */
export function VoiceCard({ view, busy, error, others, setOthers, onUse, onAsk }: { view: WorkshopView; busy: Busy; error?: string; others: boolean; setOthers: (open: boolean) => void; onUse: (o: VoiceOption) => Promise<boolean>; onAsk: (text: string) => Promise<boolean> }) {
  const [open, setOpen] = useState<'ask' | 'library'>();
  const [text, setText] = useState('');
  // the voice asked about, as it was when the owner pressed: its sum goes with the yes
  const [sure, setSure] = useState<VoiceOption>();
  const refused = useRef<HTMLParagraphElement>(null);
  const status = useRef<HTMLParagraphElement>(null);
  const chosen = useRef<HTMLDivElement>(null);
  useEffect(() => { if (error) bringIntoView(refused.current); }, [error]);
  const voice = view.voice;
  if (!voice || view.discarded) return null;
  const { now, blocked } = voice;
  // every voice stands in one place: the default at the top of the card, one it had before among the earlier ones, any other
  // in its round
  const elsewhere = new Set([now?.of, ...voice.earlier.map((o) => o.of)]);
  const rounds = voice.rounds.map((r) => ({ ...r, options: r.options.filter((o) => !o.of || !elsewhere.has(o.of)) })).filter((r) => r.options.length);
  const under = roundUnderWay(view);
  const later = (f: () => void) => requestAnimationFrame(() => requestAnimationFrame(f));
  const choose = (o: VoiceOption) => { void onUse(o).then((ok) => { setSure(undefined); if (ok) { setOthers(false); later(() => bringIntoView(chosen.current, true)); } }); };
  const press = (o: VoiceOption) => (now?.use ? setSure(o) : choose(o));
  const ask = () => { void onAsk(text).then((ok) => { if (ok) { setText(''); setOpen(undefined); later(() => bringIntoView(status.current, true)); } }); };
  const flip = (k: 'ask' | 'library') => setOpen((x) => (x === k ? undefined : k));
  const asking = (o: VoiceOption) => (sure?.key !== o.key ? undefined : (
    <Question label={`Change the voice to ${called(sure)}?`} back={`voice-${sure.key}`} onNo={() => setSure(undefined)} data-sure-voice={sure.key} className="rounded-lg border border-edge-strong bg-panel px-3 py-2.5 text-[13px]">
      <span className="min-w-0 flex-[1_1_240px] leading-normal"><b className="font-medium">Change the voice to {called(sure)}?</b> <span className="text-sub">Films that have {view.name} already keep the voice they have. {first(now ? called(now) : 'this one', true)} stays in the earlier voices.</span></span>
      <span className="flex flex-none gap-2"><Btn ghost data-no="" disabled={!!busy} onClick={() => setSure(undefined)}>Keep {now ? called(now) : 'it'}</Btn><Btn primary disabled={!!busy} onClick={() => choose(sure)}>{busy === 'voice' ? 'Changing…' : 'Yes, change it'}</Btn></span>
    </Question>
  ));
  const pick = { busy, onUse: press, asking };
  const count = rounds.reduce((n, r) => n + r.options.filter((o) => !o.refused).length, 0);
  const list = (r: (typeof rounds)[number]) => <Voices options={r.options} label={`Voices of ${roundWords(r.round).toLowerCase()}`} none="None of these can be the default." {...pick} />;
  const again = under?.state === 'asked' || under?.state === 'failed';
  return (
    <Card data-voice-card="" tabIndex={-1} aria-label="Voice" className="flex flex-col gap-3.5 px-4 py-3.5 outline-none focus-visible:border-edge-strong">
      <div className="flex flex-wrap items-baseline justify-between gap-x-4 gap-y-1">
        <span className="lbl">Voice</span>
        <span className={cn('text-[12.5px]', now && !now.use ? 'font-medium text-bad' : 'text-sub')}>{!now ? 'No default voice yet' : now.use ? 'Its default voice' : 'Not used'}</span>
      </div>
      {now ? (
        <div ref={chosen} tabIndex={-1} aria-label={now.use ? `The default voice is ${called(now)}` : 'The default voice is not used'} role="group" className="flex flex-col gap-2 rounded-lg outline-none">
          <List label="The default voice"><Row o={{ ...now, refused: undefined, current: now.use || undefined, clone: now.use ? now.clone : undefined }} busy={busy} onUse={choose} fixed={!now.noClick} /></List>
          {!now.use && (
            <p role="alert" data-voice-unused="" className="m-0 text-[12.5px] leading-normal">{now.why}{' '}
              <span className="text-sub">Films cast this character without it. {now.noClick ? 'If you want it, listen and press Use this voice; if not, choose another.' : 'Choose another.'}</span>
            </p>
          )}
        </div>
      ) : <p className="m-0 max-w-[760px] text-[12.5px] leading-normal text-sub">Choose one and {view.name} sounds the same in every film. Without one, each film chooses its own.</p>}
      {error && <p ref={refused} role="alert" className="m-0 text-[12.5px] leading-normal text-bad">{error}</p>}

      {now?.use ? rounds.length > 0 && (
        <Fold label={`Other voices · ${count}`} open={others} onFlip={() => setOthers(!others)} data-other-voices="">
          <div className="flex flex-col gap-3">{rounds.map((r) => <div key={r.round} data-voice-round={r.round} tabIndex={-1} role="group" aria-label={`Voices of ${roundWords(r.round).toLowerCase()}`} className="flex flex-col gap-1.5 rounded-lg outline-none">{rounds.length > 1 && <span className="text-[12px] text-sub">{roundWords(r.round)}</span>}{list(r)}</div>)}</div>
        </Fold>
      ) : rounds.map((r, i) => (i === 0
        ? <div key={r.round} data-voice-round={r.round} tabIndex={-1} role="group" aria-label={`Voices of ${roundWords(r.round).toLowerCase()}`} className="flex flex-col gap-1.5 rounded-lg outline-none"><span className="text-[12px] text-sub">{rounds.length > 1 ? `${roundWords(r.round)}, the newest` : 'Voices made for it'}</span>{list(r)}</div>
        : <OwnFold key={r.round} label={`${roundWords(r.round)} · ${voicesWords(r.options.length)}`} data-voice-round={r.round}>{list(r)}</OwnFold>))}

      {under && <p ref={status} tabIndex={-1} role="status" data-voices-state={under.state} className="m-0 text-[12.5px] leading-normal text-sub outline-none">{under.words}</p>}
      <div className="flex flex-wrap gap-2">
        {(!under || again) && <Btn aria-expanded={open === 'ask'} disabled={!!busy || !!blocked} title={blocked} onClick={() => flip('ask')}>{under?.state === 'asked' ? 'Ask again' : voice.rounds.length ? 'Ask for more voices' : 'Ask for voices'}</Btn>}
        <Btn aria-expanded={open === 'library'} disabled={!!busy} onClick={() => flip('library')}>From the library</Btn>
      </div>
      {blocked && <p className="m-0 text-[12px] leading-normal text-sub">No new voices for now. {blocked}</p>}
      <Reveal open={open === 'ask' && (!under || again)}>
        <div className="flex flex-col gap-2">
          <label htmlFor="workshop-voice" className="lbl">What should it sound like?</label>
          <textarea id="workshop-voice" value={text} maxLength={WORDS_MAX} rows={2} onChange={(e) => setText(e.target.value)} placeholder="Low and gruff, an older man, kind underneath"
            className="scroll max-h-[32vh] min-h-[60px] w-full resize-y rounded-lg border border-edge bg-well px-3 py-2.5 text-[14px] leading-normal text-ink outline-none placeholder:text-mute focus:border-edge-strong max-[760px]:text-[16px]" />
          <div className="flex flex-wrap items-center gap-x-3 gap-y-2">
            <span className="min-w-0 flex-[1_1_260px] text-[12px] leading-normal text-sub">You can leave it empty. Alma picks up to six voices that fit, and shows you the price before any is made.{voice.six ? ` Six cost up to about ${euros(voice.six)}.` : ''}</span>
            <Btn primary disabled={!!busy} onClick={ask}>{busy === 'ask-voices' ? 'Sending…' : 'Send to Alma'}</Btn>
          </div>
        </div>
      </Reveal>
      {open === 'library' && <LibraryList id={view.id} of={now?.use ? now.of : undefined} {...pick} />}
      {voice.earlier.length > 0 && <OwnFold label={`Earlier voices · ${voice.earlier.length}`} data-earlier-voices=""><Voices options={voice.earlier} label="Earlier voices" {...pick} /></OwnFold>}
    </Card>
  );
}
