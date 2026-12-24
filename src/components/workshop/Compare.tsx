'use client';
// The large view: one version, or two of the owner's choosing, filling the screen side by side (one above the other on a
// phone), turned as one like the ones on the page. Closer brings the head and the face to twice the size. Each keeps its
// name and its checks over it. Escape, or Close, goes back to where it was opened.
import { useEffect, useRef, useState } from 'react';
import type { WorkshopVersion, WorkshopView } from '@/server/workshop/view';
import { Btn } from '@/components/shell/atoms';
import { verdict } from '@/lib/workshop';
import { cn } from '@/lib/utils';
import { modelFileUrl, turntableOf, VerdictLine } from './common';
import { TurnBar, Turntable, type Turn } from './turn';

export function Compare({ view, t, first, onClose }: { view: WorkshopView; t: Turn; first: number[]; onClose: () => void }) {
  const can = view.versions.filter(turntableOf);
  const [picked, setPicked] = useState(first);
  const [closer, setCloser] = useState(false);
  const box = useRef<HTMLDivElement>(null);
  // the keyboard comes in with the view, stays in it, and goes back to what opened it
  useEffect(() => {
    const opener = document.activeElement;
    box.current?.focus();
    return () => { if (opener instanceof HTMLElement && opener.isConnected) opener.focus({ preventScroll: true }); };
  }, []);
  const keys = (e: React.KeyboardEvent) => {
    if (e.key === 'Escape') { e.stopPropagation(); onClose(); return; }
    if (e.key !== 'Tab') return;
    const all = [...(box.current?.querySelectorAll<HTMLElement>('button, input') ?? [])];
    const end = e.shiftKey ? all[0] : all.at(-1);
    if (document.activeElement === end || (e.shiftKey && document.activeElement === box.current)) { e.preventDefault(); (e.shiftKey ? all.at(-1) : all[0])?.focus(); }
  };
  // a third one takes the place of the one picked first; the last one left stays
  const toggle = (v: number) => setPicked((l) => (l.includes(v) ? (l.length > 1 ? l.filter((x) => x !== v) : l) : [...l.slice(-1), v]));
  const shown = can.filter((v) => picked.includes(v.v));
  const two = shown.length > 1;
  return (
    <div ref={box} role="dialog" aria-modal="true" aria-label={`${view.name}, large`} data-compare={shown.map((v) => v.v).join()} tabIndex={-1} onKeyDown={keys}
      className="fixed inset-0 z-50 flex flex-col gap-3 bg-bg px-6 pb-5 pt-4 outline-none duration-200 animate-in fade-in motion-reduce:animate-none max-[760px]:gap-2 max-[760px]:px-3 max-[760px]:pb-[max(12px,env(safe-area-inset-bottom))] max-[760px]:pt-3">
      <div className="flex flex-none items-center gap-3">
        {can.length > 1 ? (
          <div role="group" aria-label="Which versions, two at most" className="scroll flex min-w-0 flex-1 items-center gap-1.5 overflow-x-auto">
            <span className="flex-none text-[12.5px] text-sub max-[760px]:hidden">Compare</span>
            {can.map((v) => (
              <button key={v.v} type="button" aria-pressed={picked.includes(v.v)} onClick={() => toggle(v.v)}
                className={cn('h-8 flex-none cursor-pointer rounded-lg border px-3 text-[13px] font-medium', picked.includes(v.v) ? 'border-sub bg-raised text-ink' : 'border-edge text-sub hover:text-ink')}>v{v.v}{v.current ? ' · approved' : ''}</button>
            ))}
          </div>
        ) : <span className="min-w-0 flex-1 truncate text-[14px] font-medium">{view.name} · v{can[0]?.v}</span>}
        <Btn aria-pressed={closer} onClick={() => setCloser((x) => !x)} className={closer ? 'bg-raised' : undefined}>{closer ? 'Whole figure' : 'Closer'}</Btn>
        <Btn onClick={onClose}>Close</Btn>
      </div>
      <div className={cn('grid min-h-0 flex-1 place-items-center gap-4 max-[760px]:gap-2', two ? 'grid-cols-2 max-[760px]:grid-cols-1 max-[760px]:grid-rows-2' : 'grid-cols-1')}>
        {shown.map((v) => <Large key={v.v} id={view.id} v={v} t={t} closer={closer} />)}
      </div>
      <div className="flex flex-none justify-center"><div className="w-full max-w-[620px]"><TurnBar t={t} many={two} /></div></div>
    </div>
  );
}

function Large({ id, v, t, closer }: { id: string; v: WorkshopVersion; t: Turn; closer: boolean }) {
  const clip = turntableOf(v);
  if (!clip) return null;
  return (
    // the square is as large as its cell lets it be, by its width or its height
    <figure className="m-0 flex size-full min-h-0 min-w-0 flex-col items-center gap-1.5">
      <figcaption className="flex max-w-full flex-none items-baseline gap-3 text-[13px]"><span className="flex-none text-[15px] font-semibold">v{v.v}</span><VerdictLine v={verdict(v.gates)} className="text-[12.5px]" /></figcaption>
      <div className="grid min-h-0 w-full flex-1 place-items-center [container-type:size]">
        <Turntable src={modelFileUrl(id, clip.src, undefined, v.files)} poster={clip.poster && modelFileUrl(id, clip.poster, undefined, v.files)} label={`v${v.v}, the turntable, large`} t={t} closer={closer} className="size-[min(100cqw,100cqh)]" />
      </div>
    </figure>
  );
}
