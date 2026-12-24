'use client';
// A character's default voice on its page: the one it has, or that one it has is not used and why; the voices made for it in
// voice rounds, the library's and the ones it had before, each to hear and to choose; and asking Alma for new ones. What a
// voice may be, and which one is chosen, is the server's word (server/workshop/voice.ts); choosing is a click like
// approving. A round's price and its go are the paid jobs' own cards.
import { useState } from 'react';
import type { VoiceOption, WorkshopVoice } from '@/server/workshop/voice';
import type { WorkshopView } from '@/server/workshop/view';
import { PlayButton, PlayLine } from '@/components/media/Sound';
import { useJson } from '@/components/pages/postCommon';
import { Btn, Card } from '@/components/shell/atoms';
import { IconCheck, IconChevronDown } from '@/components/shell/icons';
import { Reveal } from '@/components/shell/Reveal';
import { WORDS_MAX } from '@/lib/workshop';
import { cn } from '@/lib/utils';
import type { Busy } from './Decide';
import { Question } from './common';

const capital = (s: string): string => `${s.charAt(0).toUpperCase()}${s.slice(1)}`;
const lower = (s: string): string => `${s.charAt(0).toLowerCase()}${s.slice(1)}`;
/** "Roger", "a cloned voice": in the middle of a sentence. */
const called = (o: VoiceOption): string => (/^(A|Option) /.test(o.name) ? lower(o.name) : o.name);
const facts = (o: VoiceOption): string => [o.service, o.hz && `${Math.round(o.hz)} Hz`, ...o.settings].filter(Boolean).join(' · ');

/** The voice in the preset's facts: its name to hear, or that there is none, or none a film would use. */
export function PresetVoice({ voice }: { voice?: WorkshopVoice }) {
  const now = voice?.now;
  const go = () => document.querySelector<HTMLElement>('[data-voice-card]')?.scrollIntoView({ behavior: matchMedia('(prefers-reduced-motion: reduce)').matches ? 'auto' : 'smooth', block: 'center' });
  const link = 'w-fit cursor-pointer border-0 bg-transparent p-0 text-left text-[12px] text-sub underline underline-offset-2 hover:text-ink';
  return (
    <div data-voice={!now ? 'none' : now.use ? 'use' : 'unused'} className="flex min-w-0 flex-col gap-1">
      <dt className="text-[12px] text-sub">Voice</dt>
      <dd className="m-0 flex min-w-0 flex-col gap-0.5 text-[13px] leading-snug">
        {!now ? <span className="text-sub">no default voice yet</span> : now.use ? (
          <>
            <span className="flex min-w-0 items-center gap-2">
              {now.play && <PlayButton path={now.play} label={`the voice, ${called(now)}`} className="-my-1 size-6" />}
              <span className="min-w-0 [overflow-wrap:anywhere]">{now.name}</span>
            </span>
            <span className="text-[12px] text-sub">{now.service}</span>
          </>
        ) : <span className="text-bad">{now.name}, not used</span>}
        <button type="button" onClick={go} className={link}>{!now ? 'Choose one' : now.use ? 'Change it' : 'See why'}</button>
      </dd>
    </div>
  );
}

/** `asking`: the second question about this voice, in the place of its button. */
function Row({ o, busy, onUse, sub, asking }: { o: VoiceOption; busy: Busy; onUse: (o: VoiceOption) => void; sub?: string; asking?: React.ReactNode }) {
  return (
    <li data-voice-option={o.key} data-refused={o.refused ? '' : undefined} className="grid grid-cols-[32px_minmax(0,1fr)_auto] items-center gap-x-3 gap-y-1.5 border-t border-line px-3 py-2.5 first:border-t-0">
      {o.play ? <PlayButton path={o.play} label={called(o)} /> : <span />}
      <span className="flex min-w-0 flex-col gap-0.5">
        <span className="text-[13px] leading-snug [overflow-wrap:anywhere]"><span className="font-medium">{o.name}</span>{o.words && <span className="text-sub"> · {o.words}</span>}</span>
        <span className="text-[12px] leading-snug text-sub [overflow-wrap:anywhere]">{[sub, facts(o)].filter(Boolean).join(' · ')}</span>
      </span>
      {o.current ? <span className="inline-flex items-center gap-1.5 text-[12px] font-medium"><IconCheck size={12} />Default</span>
        : !o.refused && !asking && <Btn data-ask={`voice-${o.key}`} disabled={!!busy} onClick={() => onUse(o)} aria-label={`Use this voice: ${called(o)}`} className="h-8 px-2.5 text-[12.5px]">Use this voice</Btn>}
      {o.play && <PlayLine path={o.play} idle seconds={o.seconds} className="col-span-2 col-start-2" />}
      {asking && <div className="col-span-3">{asking}</div>}
      {o.refused && <span className="col-span-2 col-start-2 text-[12px] leading-snug text-sub">Can’t be the default. {o.refused}</span>}
      {o.clone && !o.refused && <span className="col-span-2 col-start-2 text-[12px] leading-snug text-sub">fal.ai deletes a clone after 7 unused days. The recording it was made from is kept with it, so it can be made again, for about €1.45.</span>}
    </li>
  );
}
const List = ({ children, label }: { children: React.ReactNode; label: string }) => <ul aria-label={label} className="m-0 flex list-none flex-col rounded-lg border border-line bg-well p-0">{children}</ul>;

function LibraryList({ id, busy, onUse, asking }: { id: string; busy: Busy; onUse: (o: VoiceOption) => void; asking: (o: VoiceOption) => React.ReactNode }) {
  const { data, error } = useJson<{ voices: VoiceOption[] }>(`/api/workshop/${encodeURIComponent(id)}/voices`);
  const [all, setAll] = useState(false);
  if (!data) return <p className={cn('m-0 text-[12.5px]', error ? 'text-bad' : 'text-sub')}>{error ?? 'Reading the library…'}</p>;
  const can = data.voices.filter((o) => !o.refused);
  const cannot = data.voices.length - can.length;
  return (
    <div className="flex flex-col gap-2">
      {can.length ? <List label="Voices in the library">{can.map((o) => <Row key={o.key} o={o} busy={busy} onUse={onUse} sub={o.title} asking={asking(o)} />)}</List>
        : <p className="m-0 text-[12.5px] leading-normal text-sub">{cannot ? 'No voice in the library can be a default voice.' : 'No voices in the library yet. A voice picked in a film lands there.'}</p>}
      {cannot > 0 && <button type="button" aria-expanded={all} onClick={() => setAll((x) => !x)} className={FOLD}><IconChevronDown size={13} className={cn('transition-transform duration-200', !all && '-rotate-90')} />{cannot} that can’t be used</button>}
      <Reveal open={all}><List label="Voices that cannot be used">{data.voices.filter((o) => o.refused).map((o) => <Row key={o.key} o={o} busy={busy} onUse={onUse} sub={o.title} />)}</List></Reveal>
    </div>
  );
}

const FOLD = '-mx-1 flex w-fit cursor-pointer items-center gap-1.5 rounded-md border-0 bg-transparent px-1 py-1 text-[12.5px] font-medium text-sub transition-colors hover:text-ink';

export function VoiceCard({ view, busy, error, onUse, onAsk }: { view: WorkshopView; busy: Busy; error?: string; onUse: (o: VoiceOption) => Promise<boolean>; onAsk: (text: string) => Promise<boolean> }) {
  const [open, setOpen] = useState<'ask' | 'library'>();
  const [old, setOld] = useState(false);
  const [text, setText] = useState('');
  const [asked, setAsked] = useState<string>();
  // the voice asked about, as it was when the owner pressed: its sum goes with the yes
  const [sure, setSure] = useState<VoiceOption>();
  const voice = view.voice;
  if (!voice || view.discarded) return null;
  const { now, rounds, earlier, blocked } = voice;
  const newest = rounds[0]?.round ?? 'none';
  const choose = (o: VoiceOption) => { void onUse(o).then(() => setSure(undefined)); };
  const press = (o: VoiceOption) => (now?.use ? setSure(o) : choose(o));
  const asking = (o: VoiceOption) => (sure?.key !== o.key ? undefined : (
    <Question label={`Change the voice to ${called(sure)}?`} back={`voice-${sure.key}`} onNo={() => setSure(undefined)} data-sure-voice={sure.key} className="rounded-lg border border-edge-strong bg-panel px-3 py-2.5 text-[13px]">
      <span className="min-w-0 flex-[1_1_240px] leading-normal"><b className="font-medium">Change the voice to {called(sure)}?</b> <span className="text-sub">Films that have {view.name} already keep the voice they have. {capital(now ? called(now) : 'This one')} stays in the earlier voices.</span></span>
      <span className="flex flex-none gap-2"><Btn ghost data-no="" disabled={!!busy} onClick={() => setSure(undefined)}>Keep {now ? called(now) : 'it'}</Btn><Btn primary disabled={!!busy} onClick={() => choose(sure)}>{busy === 'voice' ? 'Changing…' : 'Yes, change it'}</Btn></span>
    </Question>
  ));
  const ask = () => { void onAsk(text).then((ok) => { if (ok) { setAsked(newest); setText(''); setOpen(undefined); } }); };
  const flip = (k: 'ask' | 'library') => setOpen((x) => (x === k ? undefined : k));
  return (
    <Card data-voice-card="" aria-label="Voice" className="flex flex-col gap-3.5 px-4 py-3.5">
      <div className="flex flex-wrap items-baseline justify-between gap-x-4 gap-y-1">
        <span className="lbl">Voice</span>
        <span className={cn('text-[12.5px]', now && !now.use ? 'font-medium text-bad' : 'text-sub')}>{!now ? 'No default voice yet' : now.use ? 'Its default voice' : 'Not used'}</span>
      </div>
      {now ? (
        <div className="flex flex-col gap-2">
          <List label="The default voice"><Row o={{ ...now, refused: undefined, current: now.use || undefined, clone: now.use ? now.clone : undefined }} busy={busy} onUse={choose} /></List>
          {!now.use && (
            <p role="alert" data-voice-unused="" className="m-0 text-[12.5px] leading-normal">{now.why}{' '}
              <span className="text-sub">Films cast this character without it. {now.noClick ? 'If you want it, listen and press Use this voice; if not, choose another.' : 'Choose another.'}</span>
            </p>
          )}
        </div>
      ) : <p className="m-0 max-w-[760px] text-[12.5px] leading-normal text-sub">Choose one and {view.name} sounds the same in every film. Without one, each film chooses its own.</p>}

      {error && <p role="alert" className="m-0 text-[12.5px] leading-normal text-bad">{error}</p>}

      {rounds.map((r) => (
        <div key={r.round} data-voice-round={r.round} className="flex flex-col gap-1.5">
          <span className="text-[12px] text-sub">{rounds.length > 1 ? `Voices from round ${r.round.replace(/^r/, '')}` : 'Voices made for it'}</span>
          <List label={`Voices from round ${r.round}`}>{r.options.map((o) => <Row key={o.key} o={o} busy={busy} onUse={press} asking={asking(o)} />)}</List>
        </div>
      ))}

      <div className="flex flex-wrap gap-2">
        <Btn aria-expanded={open === 'ask'} disabled={!!busy || !!blocked} title={blocked} onClick={() => flip('ask')}>{rounds.length ? 'Ask for more voices' : 'Ask for voices'}</Btn>
        <Btn aria-expanded={open === 'library'} disabled={!!busy} onClick={() => flip('library')}>From the library</Btn>
      </div>
      {blocked && <p className="m-0 text-[12px] leading-normal text-sub">No new voices for now. {blocked}</p>}
      {asked === newest && open !== 'ask' && !view.paid.some((j) => j.kind.startsWith('voice')) && <p role="status" data-voices-asked="" className="m-0 text-[12.5px] leading-normal text-sub">Alma was asked for voices. Their price shows at the top of this page first, and nothing is paid until you say yes to it.</p>}
      <Reveal open={open === 'ask'}>
        <div className="flex flex-col gap-2">
          <label htmlFor="workshop-voice" className="lbl">What should it sound like?</label>
          <textarea id="workshop-voice" value={text} maxLength={WORDS_MAX} rows={2} onChange={(e) => setText(e.target.value)} placeholder="Low and gruff, an older man, kind underneath"
            className="scroll max-h-[32vh] min-h-[60px] w-full resize-y rounded-lg border border-edge bg-well px-3 py-2.5 text-[14px] leading-normal text-ink outline-none placeholder:text-mute focus:border-edge-strong max-[760px]:text-[16px]" />
          <div className="flex flex-wrap items-center gap-x-3 gap-y-2">
            <span className="min-w-0 flex-[1_1_260px] text-[12px] leading-normal text-sub">You can leave it empty. Alma picks up to six voices that fit, and shows you the price before any is made. Six cost up to about 10 cents.</span>
            <Btn primary disabled={!!busy} onClick={ask}>{busy === 'ask-voices' ? 'Sending…' : 'Send to Alma'}</Btn>
          </div>
        </div>
      </Reveal>
      {open === 'library' && <LibraryList id={view.id} busy={busy} onUse={press} asking={asking} />}
      {earlier.length > 0 && (
        <div className="flex flex-col gap-1.5">
          <button type="button" aria-expanded={old} onClick={() => setOld((x) => !x)} className={FOLD}><IconChevronDown size={13} className={cn('transition-transform duration-200', !old && '-rotate-90')} />Earlier voices · {earlier.length}</button>
          <Reveal open={old}><List label="Earlier voices">{earlier.map((o) => <Row key={o.key} o={o} busy={busy} onUse={press} asking={asking(o)} />)}</List></Reveal>
        </div>
      )}
    </Card>
  );
}
