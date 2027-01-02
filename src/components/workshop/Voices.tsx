'use client';
// The voices of the picked universe, under its head (Universes.tsx): whose voice each of its characters and its narrator has in every new film. Chosen
// here once, by PUT /api/universes/<id>, which universe.py voice answers. Closed it is one line.
import { useId, useState } from 'react';
import type { WorkshopList } from '@/server/workshop/view';
import { HowChoice, VoiceRows, WORD } from '@/components/record/HowItSounds';
import { Btn, Card } from '@/components/shell/atoms';
import { IconChevronDown } from '@/components/shell/icons';
import { Reveal } from '@/components/shell/Reveal';
import { DEFAULT_HOW } from '@/lib/how';
import { NARRATOR, type Universe, type UniverseVoice } from '@/lib/universe';
import { cn } from '@/lib/utils';
import { press } from './common';

const NONE = 'none';
type Save = (of: string, v: UniverseVoice | undefined) => void;

function Row({ of, name, v, words, list, busy, save }: { of: string; name: string; v?: UniverseVoice; words: string; list: WorkshopList; busy: boolean; save: Save }) {
  const [open, setOpen] = useState(false);
  const id = useId();
  // without the voice box there is nothing to choose but the owner's own, unless another was chosen before
  const others = list.boxless === 'none' && (!v || v.voice === 'own') ? [] : list.voices;
  return (
    <li data-voice-of={of} className="border-t border-line">
      <button type="button" aria-expanded={open} aria-controls={id} onClick={() => setOpen(!open)} className="flex min-h-12 w-full cursor-pointer items-center gap-3 border-0 bg-transparent px-4 py-2 text-left">
        <span className="min-w-0 flex-1 text-[14px] font-medium leading-snug text-ink [overflow-wrap:anywhere]">{name}</span>
        <span className={cn('min-w-0 text-right text-[13px] leading-snug [overflow-wrap:anywhere]', v ? 'text-ink-2' : 'text-sub')}>{words}</span>
        <IconChevronDown size={14} className={cn('flex-none text-sub transition-transform duration-200 motion-reduce:transition-none', open && 'rotate-180')} />
      </button>
      <div id={id}>
        {open && (
          <div className="flex max-w-[480px] flex-col gap-3 px-4 pb-4 pt-1">
            <VoiceRows label={`The voice of ${name}`} now={v?.voice ?? NONE} off={busy} onPick={(voice) => save(of, voice === NONE ? undefined : { ...v, voice })}
              options={[{ id: NONE, name: 'Not chosen yet' }, { id: 'own', name: 'My voice' }, ...others.map((x) => ({ ...x, locked: !!list.boxless }))]} />
            {v && <HowChoice who={name} how={v.how ?? DEFAULT_HOW} off={busy} onPick={(how) => save(of, { ...v, how })} />}
          </div>
        )}
      </div>
    </li>
  );
}

export function Voices({ list, u, onSaved, className }: { list: WorkshopList; u: Universe; onSaved: () => void; className?: string }) {
  const [open, setOpen] = useState(false);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string>();
  // what was pressed shows at once, until the list is read anew
  const [pressed, setPressed] = useState<{ from: Universe; voices: Universe['voices'] }>();
  const id = useId();
  const voices = pressed?.from === u ? pressed.voices : u.voices;
  const nameOf = (voice: string): string => (voice === 'own' ? 'My voice' : list.voices.find((x) => x.id === voice)?.name ?? `${voice}, which is not there any more`);
  const words = (of: string): string => (voices[of] ? `${nameOf(voices[of].voice)}, ${WORD[voices[of].how ?? DEFAULT_HOW].toLowerCase()}` : 'Not chosen yet');
  const people = [{ of: NARRATOR, name: 'Narrator' }, ...list.models.filter((m) => u.characters.includes(m.id) && m.id !== NARRATOR).map((m) => ({ of: m.id, name: m.name }))];
  const n = people.filter((p) => voices[p.of]).length;
  const save: Save = async (of, v) => {
    setBusy(true);
    setError(undefined);
    setPressed({ from: u, voices: { ...Object.fromEntries(Object.entries(voices).filter(([k]) => k !== of)), ...(v ? { [of]: v } : {}) } });
    const r = await press<{ universe?: Universe }>(`/api/universes/${encodeURIComponent(u.id)}`, { voice: { of, voice: v?.voice ?? null, ...(v?.how ? { how: v.how } : {}) } }, false, 'PUT');
    setBusy(false);
    if (r.universe) onSaved();
    else { setPressed(undefined); setError(r.error ?? 'It was not saved'); }
  };
  return (
    <Card aria-label={`The voices of ${u.name}`} data-voices={n} className={className}>
      <div className="flex items-center justify-between gap-4 px-4 py-2.5">
        <div className="flex min-w-0 flex-col gap-0.5">
          <span className="text-[14px] font-medium text-ink">Voices</span>
          <span className="text-[13px] leading-normal text-sub">{n ? `${n} of ${people.length} chosen, for every new film` : 'Choose them once, for every new film'}</span>
        </div>
        <Btn aria-expanded={open} aria-controls={id} aria-label={open ? 'Close the voices' : 'Choose the voices'} onClick={() => setOpen(!open)} className="flex-none max-[760px]:h-11 max-[760px]:px-4">{open ? 'Close' : 'Choose'}</Btn>
      </div>
      <div id={id}>
        <Reveal open={open}>
          <ul role="list" className="m-0 list-none p-0">{people.map((p) => <Row key={p.of} {...p} v={voices[p.of]} words={words(p.of)} list={list} busy={busy} save={save} />)}</ul>
          <p className="m-0 border-t border-line px-4 py-3 text-[12.5px] leading-normal text-sub">For the lines you record yourself. A film keeps what is chosen in it, and what is recorded there stays as it is.</p>
        </Reveal>
      </div>
      {list.boxless === 'broken' && Object.values(voices).some((v) => v.voice !== 'own') && <p role="alert" className="m-0 px-4 pb-3 text-[13px] leading-normal text-warn">The other voices on your Mac have to be put right first. Ask Alma.</p>}
      {error && <p role="alert" className="m-0 px-4 pb-3 text-[13px] leading-normal text-bad [overflow-wrap:anywhere]">{error}</p>}
    </Card>
  );
}
