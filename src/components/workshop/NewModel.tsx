'use client';
// The New model form, opened on the Workshop's list: how it starts (by hand, generated, or from a file), who the character is,
// its name, style and height, reference pictures. "Make it" runs model.py new and bench (POST /api/workshop) and Alma sends
// the Modeler; a generated one pays nothing here: its price comes to the model's page for the owner's yes (PaidJobs.tsx).
// What cannot be made yet is said here and not offered: a prop (#121).
import { useRouter } from 'next/navigation';
import { useId, useState } from 'react';
import type { Chip } from '@/server/types';
import type { GenerateStart, WorkshopList } from '@/server/workshop/view';
import { AttachButton, AttachedChips, AttachStatus, pasteFiles, useAttach, useFileDrop } from '@/components/shell/attach';
import { dropPending, newPendingId, uploadChipId, type Attached } from '@/components/lib/uploads';
import { Btn, Card, CardHead, Dot } from '@/components/shell/atoms';
import { euros, FROM_MAX, HEIGHT_MAX, HEIGHT_MIN, heightHint, heightWarning, isModelFile, isPicture, MODEL_FILES, NAME_MAX, startHeight, WORDS_MAX, type Start } from '@/lib/workshop';
import { cn } from '@/lib/utils';
import { press } from './common';

const box = 'w-full rounded-lg border bg-well text-ink outline-none transition-colors duration-150 placeholder:text-mute focus:border-edge-strong';

/** One of a few choices, as a pressed chip. */
function Choice({ on, disabled, title, onClick, children }: { on: boolean; disabled?: boolean; title?: string; onClick?: () => void; children: React.ReactNode }) {
  return (
    <button type="button" aria-pressed={on} disabled={disabled} title={title} onClick={onClick}
      className={cn('inline-flex h-8 cursor-pointer items-center rounded-lg border px-3 text-[13px] font-medium disabled:cursor-not-allowed disabled:border-dashed disabled:text-mute max-[760px]:h-10', on ? 'border-sub bg-raised text-ink' : 'border-edge text-sub hover:text-ink')}>
      {children}
    </button>
  );
}

/** What a generated try costs: from a picture when one is attached, else from the words. */
const tryPrice = (g: GenerateStart, picture: boolean) => (picture ? g.image ?? g.text : g.text ?? g.image);

/** One start in plain words, under the three choices. */
function StartWords({ start, g }: { start: Start; g: GenerateStart }) {
  if (start === 'build') return <>Alma’s Modeler builds it from simple shapes and flat colours. It looks clean and plain, and any part of it can be changed later.</>;
  if (start === 'refine') return <>From a model you have, one file: {MODEL_FILES.join(', ')}. It must stand on two legs with its arms straight out to the sides, and have its pictures (textures) packed in the file: an .fbx or a .blend can keep them outside, a .glb has them in it. The app works on a copy, and your file stays as it is.</>;
  return (
    <>
      A service makes the whole figure, with painted colours, in a few minutes: {[g.text && `about ${euros(g.text.eur)} from your words`, g.image && `about ${euros(g.image.eur)} from a picture`].filter(Boolean).join(', ')}. <b className="font-medium text-ink-3">Nothing is paid yet:</b> the exact price waits on the model’s page for your yes.
      Not every try passes the checks, and each new try is paid again.{g.image && ' A picture must show the whole character from the front, arms straight out to the sides, on a plain background.'}
    </>
  );
}

export function NewModel({ list, onClose }: { list: WorkshopList; onClose: () => void }) {
  const router = useRouter();
  const id = useId();
  const [start, setStart] = useState<Start>('build');
  const [from, setFrom] = useState('');
  const [name, setName] = useState('');
  const [idea, setIdea] = useState('');
  const [style, setStyle] = useState(list.styles[0]?.id ?? '');
  // until the owner types a height it is the style's own, and changes with it
  const [typed, setTyped] = useState<string>();
  const chosen = list.styles.find((s) => s.id === style);
  const heights = start === 'build' ? chosen?.heights : chosen?.received;
  const height = typed ?? startHeight(heights ?? chosen?.heights);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string>();
  const [pending] = useState(newPendingId);
  const [attached, setAttached] = useState<Attached[]>([]);
  const files = useAttach({ pending }, (f) => setAttached((a) => [...a, f]));
  const drop = useFileDrop(files.attach);
  const chips: Chip[] = attached.map((f) => ({ id: uploadChipId({ pending }, f.file), label: f.name ?? f.file, ref: f.path }));
  const h = Number(height.replace(',', '.'));
  const heightBad = !Number.isFinite(h) || h < HEIGHT_MIN || h > HEIGHT_MAX;
  const warning = heightBad ? undefined : heightWarning(h, heights, start);
  const price = tryPrice(list.generate, attached.some((f) => isPicture(f.file)));
  const models = attached.filter((f) => isModelFile(f.file)).length;
  const refine = start === 'refine';
  // neither a model a start can be made from nor a picture to look at
  const unusable = refine ? attached.filter((f) => !isModelFile(f.file) && !isPicture(f.file)).map((f) => f.name ?? f.file) : [];
  const missing = [refine && models !== 1 && (models ? 'one model file, not several' : 'the model file'), refine && !from.trim() && 'where the file is from', !idea.trim() && 'who it is', !name.trim() && 'a name', heightBad && `a height from ${HEIGHT_MIN} to ${HEIGHT_MAX} metres`, !style && 'a style'].filter(Boolean).join(', ');
  const ready = !missing && !busy && !files.uploading;

  async function make() {
    if (!ready) return;
    setBusy(true);
    setError(undefined);
    const r = await press('/api/workshop', { name, idea, style, height: h, start, ...(refine ? { from } : {}), ...(attached.length ? { pending, attachments: attached.map((f) => f.file) } : {}) }, true);
    if (!r.view) { setError(r.error ?? 'The model was not made'); setBusy(false); return; }
    // its page says so when Alma did not get the message, with the button that sends it again
    router.push(`/workshop/${r.view.id}`);
  }
  function removeAttached(c: Chip) {
    const f = attached.find((a) => uploadChipId({ pending }, a.file) === c.id);
    if (!f) return;
    setAttached((a) => a.filter((x) => x !== f));
    dropPending(pending, f.file);
  }

  return (
    <Card aria-label="New model">
      <CardHead label="New model" right={start === 'generate' && price ? `about ${euros(price.eur)} a try` : 'costs nothing'} />
      <div className="flex flex-col gap-4 p-4">
        <div className="flex flex-col gap-1.5" role="group" aria-label="How it starts">
          <span className="lbl">How it starts</span>
          <div className="flex flex-wrap gap-1.5">
            <Choice on={start === 'build'} onClick={() => setStart('build')}>By hand · free</Choice>
            <Choice on={start === 'generate'} disabled={!!list.generate.why} onClick={() => setStart('generate')}>Generated{price ? ` · about ${euros(price.eur)} a try` : ''}</Choice>
            <Choice on={refine} onClick={() => setStart('refine')}>From a file · free</Choice>
          </div>
          <p data-start={start} className="m-0 max-w-[720px] text-[12.5px] leading-normal text-sub"><StartWords start={start} g={list.generate} /></p>
          {list.generate.why && <p data-no-generate="" className="m-0 max-w-[720px] text-[12.5px] leading-normal text-sub">A generated model cannot be made here now. {list.generate.why}</p>}
        </div>
        <div className="flex flex-col gap-1.5">
          <label htmlFor={`${id}-idea`} className="lbl">{refine ? 'Who is it, and what should change?' : 'Who is it?'}</label>
          <textarea id={`${id}-idea`} autoFocus value={idea} maxLength={WORDS_MAX} rows={4} {...drop.props}
            onChange={(e) => { setIdea(e.target.value); setError(undefined); }} onPaste={(e) => { pasteFiles(e, files.attach); }}
            placeholder={refine ? 'A grumpy baker. Give him a flat cap and a belt' : start === 'generate' ? 'A grumpy baker with a flat cap, a white shirt and dark trousers' : 'A grumpy baker with a flat cap, a big moustache and a round belly'}
            className={cn(box, 'scroll min-h-[96px] resize-y px-3.5 py-3 text-[14px] leading-[1.6] max-[760px]:text-[16px]', drop.over ? 'border-ink' : 'border-edge')} />
          <AttachStatus s={files} />
          <div className="flex items-start gap-2">
            <AttachedChips chips={chips} onRemove={removeAttached} className="flex-1 pt-[5px]" />
            {!chips.length && <span className="min-w-0 flex-1 py-[7px] text-[12px] leading-[18px] text-sub">{refine ? 'The model file: drop it on the text, or attach it here. Up to 50 MB.' : start === 'generate' ? 'To make it from a picture: paste, drop or attach one.' : 'Reference pictures: paste, drop or attach them.'}</span>}
            <AttachButton onFiles={files.attach} title={refine ? 'Attach the model file. You can also drop it on the text.' : 'Attach a picture. You can also paste one or drop it on the text.'} />
          </div>
          {models > 0 && !refine && <p role="status" className="m-0 text-[12.5px] leading-normal text-warn">You attached a model file. To start from it, choose “From a file” above.</p>}
        </div>
        {unusable.length > 0 && <p role="status" data-unusable="" className="-mt-2 m-0 text-[12.5px] leading-normal text-warn [overflow-wrap:anywhere]">{unusable.join(', ')} can’t be used: attach a {MODEL_FILES.slice(0, -1).join(', ')} or {MODEL_FILES.at(-1)}.</p>}
        {refine && (
          <div className="flex flex-col gap-1.5">
            <label htmlFor={`${id}-from`} className="lbl">Where is the file from?</label>
            <input id={`${id}-from`} value={from} maxLength={FROM_MAX} aria-describedby={`${id}-from-hint`} placeholder="I made it, or the address of the page you got it from" onChange={(e) => { setFrom(e.target.value); setError(undefined); }}
              className={cn(box, 'h-10 border-edge px-3 text-[14px] max-[760px]:text-[16px]')} />
            <span id={`${id}-from-hint`} className="text-[12px] leading-normal text-sub">A model from a website has a licence. Alma reads it: some ask for a credit in the film, and some do not allow a film you earn from.</span>
          </div>
        )}
        <div className="grid grid-cols-[minmax(0,1fr)_130px] gap-4 max-[760px]:grid-cols-1">
          <div className="flex flex-col gap-1.5">
            <label htmlFor={`${id}-name`} className="lbl">Name</label>
            <input id={`${id}-name`} value={name} maxLength={NAME_MAX} placeholder="Grumpy baker" onChange={(e) => { setName(e.target.value); setError(undefined); }}
              className={cn(box, 'h-10 border-edge px-3 text-[14px] max-[760px]:text-[16px]')} />
          </div>
          <div className="flex flex-col gap-1.5">
            <label htmlFor={`${id}-height`} className="lbl">Height, in metres</label>
            <input id={`${id}-height`} value={height} inputMode="decimal" aria-invalid={heightBad} aria-describedby={`${id}-height-hint`} onChange={(e) => setTyped(e.target.value.replace(/[^\d.,]/g, '').slice(0, 6))}
              className={cn(box, 'h-10 px-3 text-[14px] tabular-nums max-[760px]:text-[16px]', heightBad ? 'border-bad' : 'border-edge')} />
          </div>
          <span id={`${id}-height-hint`} className="-mt-2 flex flex-col gap-1 text-[12px] leading-normal text-sub min-[761px]:col-span-2">
            {heightHint(chosen?.name ?? '', heights, start)}
            {warning && <span role="status" data-height-warning="" className="text-warn">{warning}</span>}
          </span>
        </div>
        <div className="flex flex-wrap gap-x-8 gap-y-4">
          <div className="flex flex-col gap-1.5" role="group" aria-label="Style">
            <span className="lbl">Style</span>
            <div className="flex flex-wrap gap-1.5">{list.styles.map((s) => <Choice key={s.id} on={style === s.id} onClick={() => setStyle(s.id)}>{s.name}</Choice>)}</div>
          </div>
          <div className="flex flex-col gap-1.5" role="group" aria-label="What it is">
            <span className="lbl">What it is</span>
            <div className="flex flex-wrap gap-1.5">
              <Choice on>Character</Choice>
              <Choice on={false} disabled title="Props cannot be made here yet">Prop · not yet</Choice>
            </div>
          </div>
        </div>
        <p className="m-0 max-w-[640px] text-[12.5px] leading-normal text-sub">
          For now: characters on two legs with a mouth. Props can’t be made here yet.
        </p>
        <div className="flex flex-wrap items-center gap-x-3 gap-y-2">
          <Btn primary disabled={!ready} onClick={() => void make()}>{busy && <Dot state="running" />}{busy ? 'Making it…' : start === 'generate' ? 'Get its price' : 'Make it'}</Btn>
          <Btn ghost disabled={busy} onClick={onClose}>Cancel</Btn>
          <span className="min-w-0 flex-[1_1_280px] text-[12.5px] leading-normal text-sub">{start === 'generate' ? 'Alma asks the service for the price and puts it on the model’s page. You say yes or no there.' : refine ? 'Alma’s Modeler checks the file first. What you want changed it changes in the Blender open on your Mac, so save your own work there first.' : 'Alma’s Modeler builds it in the Blender open on your Mac, so save your own work there first.'}</span>
        </div>
        {!busy && (missing || files.uploading > 0) && <p role="status" data-missing-fields="" className="m-0 text-[12.5px] leading-normal text-sub">{missing ? `Still needed: ${missing}.` : 'Waiting for the attached files…'}</p>}
        {error && <p role="alert" className="m-0 text-[12.5px] leading-normal text-bad">{error}</p>}
      </div>
    </Card>
  );
}
