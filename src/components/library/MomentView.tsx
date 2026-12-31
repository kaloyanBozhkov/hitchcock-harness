'use client';
// One moment, open over the shelf: its clip with sound, what it says, when to use it and when not, and what can be changed. What only a builder
// needs stands folded at the end.
import { useLayoutEffect, useRef, useState } from 'react';
import type { Moment } from '@/server/library/moments';
import { useReleasingRef } from '@/components/media/Media';
import { hush, onSoundStart } from '@/components/media/Sound';
import { Tap } from '@/components/record/parts';
import { IconChevronLeft } from '@/components/shell/icons';
import { cn } from '@/lib/utils';
import { Beats, long, OnlyFor } from './Beats';
import { clipUrl } from './Loop';

const big = (s: string): string => s.replace(/^./, (c) => c.toUpperCase());

const NoClip = ({ broken }: { broken?: boolean }) => <p className="m-0 rounded-[10px] border border-dashed border-edge-strong px-4 py-6 text-[15px] leading-normal text-sub">{broken ? 'The clip can’t be played.' : 'There is no clip of it here yet.'}</p>;

function Clip({ m }: { m: Moment }) {
  const video = useRef<HTMLVideoElement>(null);
  const releasing = useReleasingRef(video);
  const [broken, setBroken] = useState(false);
  const [quiet, setQuiet] = useState(false);
  // inside the tap that opened it (Moments.tsx show), so that it may be heard; where not, it plays without, and a button says so
  useLayoutEffect(() => {
    const v = video.current;
    if (!v) return;
    const stop = () => v.pause();
    const off = onSoundStart(stop);
    v.muted = false;
    hush(stop);
    v.play().catch((e: unknown) => {
      if ((e as { name?: string }).name !== 'NotAllowedError' || !v.isConnected) return;
      v.muted = true;
      setQuiet(true);
      v.play().catch(() => undefined);
    });
    return off;
  }, []);
  const hear = () => {
    const v = video.current;
    if (!v) return;
    v.muted = false;
    v.currentTime = 0;
    hush(() => v.pause());
    void v.play().catch(() => undefined);
    setQuiet(false);
  };
  const clip = m.clip!;
  if (broken) return <NoClip broken />;
  return (
    // its size from the start, so that nothing jumps when the clip is known
    <div className="relative mx-auto aspect-[4/5] w-[min(100%,calc(62dvh*0.8))] overflow-hidden rounded-[10px] bg-black min-[761px]:w-full">
      <video ref={releasing} src={clipUrl(clip)} onError={() => setBroken(true)} poster={clipUrl(clip, 640)} loop playsInline controls preload="auto" aria-label={`The clip of ${m.name}`} className="block size-full object-contain" />
      {quiet && !clip.silent && <Tap onClick={hear} className="absolute left-2 top-2 border-white/30 bg-black/75 px-4 text-white hover:bg-black">Hear it</Tap>}
    </div>
  );
}

function CopyName({ name }: { name: string }) {
  const [state, setState] = useState<'copied' | 'failed'>();
  const copy = () => { Promise.resolve(navigator.clipboard?.writeText(name) ?? Promise.reject(new Error('no clipboard'))).then(() => setState('copied')).catch(() => setState('failed')); };
  return (
    <div className="flex flex-col gap-1.5">
      <Tap primary onClick={copy} className="h-12 w-full justify-center text-[16px]">{state === 'copied' ? 'Copied' : 'Copy name'}</Tap>
      <p role="status" className="m-0 text-center text-[13px] leading-normal text-sub">{state === 'copied' ? 'Now paste it in your chat with Alma, or wherever you plan the film.' : state === 'failed' ? <>It could not be copied. Its name is <span className="select-all text-ink">{name}</span>.</> : 'To say which one you mean, in your chat with Alma or wherever you plan the film.'}</p>
    </div>
  );
}

const Row = ({ label, children }: { label: string; children: React.ReactNode }) => (
  <section className="flex flex-col gap-1">
    <h3 className="m-0 text-[13px] font-medium text-sub">{label}</h3>
    <div className="text-[16px] leading-normal text-ink-2 [overflow-wrap:anywhere]">{children}</div>
  </section>
);
const List = ({ items }: { items: string[] }) => <ul className="m-0 flex list-disc flex-col gap-1.5 pl-5 marker:text-mute">{items.map((x, i) => <li key={i}>{x}</li>)}</ul>;

interface Shown { m: Moment; all: Moment[]; /** Nothing plays by itself here. */ stills: boolean; onRefused: () => void; onShow: (id: string) => void }
function Body({ m, all, stills, onRefused, onShow }: Shown) {
  const named = (id: string | undefined) => all.find((x) => x.id === id);
  const other = (x: Moment) => <Tap key={x.id} onClick={() => onShow(x.id)} className="max-w-full px-4 text-left whitespace-normal">{x.name}</Tap>;
  // a way to tell something has its shots in place of a clip, and leads to their moments from there
  const way = m.beats.length > 0;
  const friends = m.goes_with.filter((id) => !m.beats.some((b) => b.moment === id)).map(named).filter((x) => x !== undefined);
  return (
    <div className={cn('grid gap-6 px-4 pb-10 min-[761px]:gap-8 min-[761px]:px-6', m.clip || !way ? 'min-[761px]:grid-cols-[320px_1fr]' : 'min-[761px]:max-w-[640px]')}>
      {(m.clip || !way) && (
        <div className="flex flex-col gap-4">
          {m.clip ? <Clip key={m.id} m={m} /> : <NoClip />}
          {m.clip?.silent && <p className="m-0 text-[13px] text-sub">This clip has no sound.</p>}
        </div>
      )}
      <div className="flex min-w-0 flex-col gap-6">
        <div className="flex flex-col gap-2">
          <h2 id="moment-name" className="m-0 text-[22px] font-semibold leading-tight tracking-[-0.01em] [overflow-wrap:anywhere]">{m.name}</h2>
          <p className="m-0 text-[17px] leading-normal text-ink-2 [overflow-wrap:anywhere]">{m.means}</p>
          <OnlyFor m={m} />
        </div>
        {way && <Beats key={m.id} m={m} all={all} stills={stills} onRefused={onRefused} onShow={onShow} />}
        <CopyName key={m.id} name={m.name} />
        <Row label="When">{m.when}</Row>
        {m.not && <Row label="When not">{m.not}</Row>}
        {m.knobs.length > 0 && <Row label="What can be changed"><List items={m.knobs.map((k) => big(k.does))} /></Row>}
        {m.seconds && <Row label="How long">{long(m.seconds)}</Row>}
        {m.sound && <Row label="What you hear">{big(m.sound)}</Row>}
        {m.needs.length > 0 && <Row label="What it needs">{big(m.needs.join(', '))}</Row>}
        {friends.length > 0 && <Row label="Goes well with"><div className="mt-1 flex flex-wrap gap-2">{friends.map(other)}</div></Row>}
        {m.kind === 'effect' && !m.use && <p className="m-0 text-[13px] leading-normal text-sub">Made for one film so far. For another one it has to be built first.</p>}
        <details className="text-[13px] leading-normal text-sub">
          <summary className="flex min-h-11 cursor-pointer select-none items-center">For whoever builds it</summary>
          <div className="flex flex-col gap-3 pb-2">
            <p className="m-0">Its short name: <code className="select-all text-ink-3">{m.id}</code>{m.own && ', from your own library'}</p>
            {m.build && <p className="m-0 [overflow-wrap:anywhere]">{m.build}</p>}
            {m.use && <pre className="scroll m-0 overflow-x-auto rounded-lg border border-edge bg-well p-3 text-[12px] leading-relaxed text-ink-3">{m.use}</pre>}
            {m.knobs.length > 0 && <dl className="m-0 grid grid-cols-[auto_1fr] gap-x-3 gap-y-1">{m.knobs.map((k) => <div key={k.name} className="contents"><dt><code className="text-ink-3">{k.name}</code></dt><dd className="m-0 [overflow-wrap:anywhere]">{k.does}</dd></div>)}</dl>}
          </div>
        </details>
      </div>
    </div>
  );
}

export function MomentView({ m, onClose, onShow, ...rest }: Omit<Shown, 'm'> & { m?: Moment; onClose: () => void }) {
  const dialog = useRef<HTMLDialogElement>(null);
  // how far down each one was when another was opened from it: back in it, one is at the shot one had tapped
  const left = useRef(new Map<string, number>());
  const id = m?.id;
  useLayoutEffect(() => {
    const d = dialog.current;
    if (!d) return;
    if (id && !d.open) d.showModal();
    if (!id && d.open) d.close();
    if (!id) { left.current.clear(); return; }
    d.scrollTop = left.current.get(id) ?? 0;
    left.current.delete(id);
  }, [id]);
  const onward = (next: string) => { if (id) left.current.set(id, dialog.current?.scrollTop ?? 0); onShow(next); };
  return (
    <dialog ref={dialog} aria-labelledby="moment-name" onCancel={(e) => { e.preventDefault(); onClose(); }} onClick={(e) => { if (e.target === e.currentTarget) onClose(); }}
      className="m-0 h-dvh max-h-none w-full max-w-none overflow-y-auto overscroll-contain border-0 bg-bg p-0 text-ink backdrop:bg-black/70 min-[761px]:m-auto min-[761px]:h-auto min-[761px]:max-h-[90dvh] min-[761px]:max-w-[880px] min-[761px]:rounded-[14px] min-[761px]:border min-[761px]:border-edge">
      {m && (
        <>
          <div className="sticky top-0 z-10 flex items-center bg-bg px-2 pb-1 pt-[max(4px,env(safe-area-inset-top))]">
            <button type="button" onClick={onClose} className="flex min-h-11 cursor-pointer items-center gap-1 border-0 bg-transparent px-2 text-[15px] text-ink-3 hover:text-ink"><IconChevronLeft size={18} />All moments</button>
          </div>
          <Body m={m} onShow={onward} {...rest} />
        </>
      )}
    </dialog>
  );
}
