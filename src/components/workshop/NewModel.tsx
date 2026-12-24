'use client';
// The New model form, opened on the Workshop's list: who the character is, its name, style and height, reference pictures.
// "Make it" runs model.py new and bench (POST /api/workshop) and Alma sends the Modeler. What cannot be made yet is said
// here and not offered: a prop (#121), and a start from a generated model or an upload (#115).
import { useRouter } from 'next/navigation';
import { useId, useState } from 'react';
import type { Chip } from '@/server/types';
import type { WorkshopList } from '@/server/workshop/view';
import { AttachButton, AttachedChips, AttachStatus, pasteFiles, useAttach, useFileDrop } from '@/components/shell/attach';
import { dropPending, newPendingId, uploadChipId, type Attached } from '@/components/lib/uploads';
import { Btn, Card, CardHead, Dot } from '@/components/shell/atoms';
import { HEIGHT_MAX, HEIGHT_MIN, heightHint, heightWarning, NAME_MAX, startHeight, WORDS_MAX } from '@/lib/workshop';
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

export function NewModel({ list, onClose }: { list: WorkshopList; onClose: () => void }) {
  const router = useRouter();
  const id = useId();
  const [name, setName] = useState('');
  const [idea, setIdea] = useState('');
  const [style, setStyle] = useState(list.styles[0]?.id ?? '');
  // until the owner types a height it is the style's own, and changes with it
  const [typed, setTyped] = useState<string>();
  const chosen = list.styles.find((s) => s.id === style);
  const height = typed ?? startHeight(chosen?.heights);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string>();
  const [pending] = useState(newPendingId);
  const [attached, setAttached] = useState<Attached[]>([]);
  const files = useAttach({ pending }, (f) => setAttached((a) => [...a, f]));
  const drop = useFileDrop(files.attach);
  const chips: Chip[] = attached.map((f) => ({ id: uploadChipId({ pending }, f.file), label: f.name ?? f.file, ref: f.path }));
  const h = Number(height.replace(',', '.'));
  const heightBad = !Number.isFinite(h) || h < HEIGHT_MIN || h > HEIGHT_MAX;
  const warning = heightBad ? undefined : heightWarning(h, chosen?.heights);
  const missing = [!idea.trim() && 'who it is', !name.trim() && 'a name', heightBad && `a height from ${HEIGHT_MIN} to ${HEIGHT_MAX} metres`, !style && 'a style'].filter(Boolean).join(', ');
  const ready = !!name.trim() && !!idea.trim() && !!style && !heightBad && !busy && !files.uploading;

  async function make() {
    if (!ready) return;
    setBusy(true);
    setError(undefined);
    const r = await press('/api/workshop', { name, idea, style, height: h, ...(attached.length ? { pending, attachments: attached.map((f) => f.file) } : {}) }, true);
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
      <CardHead label="New model · made by hand in Blender" right="costs nothing" />
      <div className="flex flex-col gap-4 p-4">
        <div className="flex flex-col gap-1.5">
          <label htmlFor={`${id}-idea`} className="lbl">Who is it?</label>
          <textarea id={`${id}-idea`} autoFocus value={idea} maxLength={WORDS_MAX} rows={4} {...drop.props}
            onChange={(e) => { setIdea(e.target.value); setError(undefined); }} onPaste={(e) => { pasteFiles(e, files.attach); }}
            placeholder="A grumpy baker with a flat cap, a big moustache and a round belly"
            className={cn(box, 'scroll min-h-[96px] resize-y px-3.5 py-3 text-[14px] leading-[1.6] max-[760px]:text-[16px]', drop.over ? 'border-ink' : 'border-edge')} />
          <AttachStatus s={files} />
          <div className="flex items-start gap-2">
            <AttachedChips chips={chips} onRemove={removeAttached} className="flex-1 pt-[5px]" />
            {!chips.length && <span className="min-w-0 flex-1 text-[12px] leading-8 text-sub">Reference pictures: paste, drop or attach them.</span>}
            <AttachButton onFiles={files.attach} title="Attach a reference picture. You can also paste one or drop it on the text." />
          </div>
        </div>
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
            {heightHint(chosen?.name ?? '', chosen?.heights)}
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
          For now: characters on two legs with a mouth, built from shapes and flat colours. Props can’t be made here yet, and neither can a model that starts from a generated one or from a file of yours.
        </p>
        <div className="flex flex-wrap items-center gap-x-3 gap-y-2">
          <Btn primary disabled={!ready} onClick={() => void make()}>{busy && <Dot state="running" />}{busy ? 'Making it…' : 'Make it'}</Btn>
          <Btn ghost disabled={busy} onClick={onClose}>Cancel</Btn>
          <span className="min-w-0 flex-[1_1_280px] text-[12.5px] leading-normal text-sub">Alma’s Modeler builds it in the Blender open on your Mac, so save your own work there first.</span>
        </div>
        {!busy && (missing || files.uploading > 0) && <p role="status" data-missing-fields="" className="m-0 text-[12.5px] leading-normal text-sub">{missing ? `Still needed: ${missing}.` : 'Waiting for the attached files…'}</p>}
        {error && <p role="alert" className="m-0 text-[12.5px] leading-normal text-bad">{error}</p>}
      </div>
    </Card>
  );
}
