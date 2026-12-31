'use client';
// "Let my assistant approve for me", at the foot of the Workshop's list: the owner's switch for an assistant of theirs
// outside this app (server/workshop/assistant.ts), with its name. Off until they turn it on; its name is asked for
// first, and is written on every approval it makes.
import { useEffect, useId, useRef, useState } from 'react';
import type { WorkshopList } from '@/server/workshop/view';
import { Card, Switch } from '@/components/shell/atoms';
import { ASSISTANT_MAY, ASSISTANT_NAME_MAX, type Assistant } from '@/lib/workshop';
import { cn } from '@/lib/utils';
import { bringIntoView, press } from './common';

export function AssistantSwitch({ list, again, className }: { list: WorkshopList; again: () => void; className?: string }) {
  const id = useId();
  const box = useRef<HTMLInputElement>(null);
  // what the switch answered, until the next read has it too
  const [newer, setNewer] = useState<{ over: WorkshopList; now: Assistant }>();
  const now = newer?.over === list ? newer.now : list.assistant;
  const [typed, setTyped] = useState<string>();
  const name = typed ?? now.name;
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string>();
  // sent here by its address (/workshop#assistant): the card is drawn after the list is read, too late for the browser
  useEffect(() => { if (window.location.hash === '#assistant') bringIntoView(document.getElementById('assistant'), false, true); }, []);
  async function flip() {
    if (!now.on && !name.trim()) { setError('Say first what your assistant is called.'); box.current?.focus(); return; }
    setBusy(true);
    setError(undefined);
    const r = await press<Partial<Assistant>>('/api/workshop', now.on ? { on: false } : { on: true, name }, false, 'PUT');
    setBusy(false);
    if (r.error) setError(r.error);
    else if (r.name !== undefined) { setNewer({ over: list, now: { on: r.on === true, name: r.name } }); setTyped(undefined); }
    again();
  }
  return (
    <Card id="assistant" data-assistant={now.on ? 'on' : 'off'} className={cn('flex flex-col gap-2.5 px-4 py-3', className)}>
      <div className="flex min-w-0 items-center justify-between gap-4">
        <label htmlFor={`${id}-switch`} className="min-w-0 cursor-pointer text-[13.5px] font-medium">Let my assistant approve for me</label>
        <Switch id={`${id}-switch`} on={now.on} disabled={busy} aria-describedby={`${id}-may`} onClick={() => void flip()} />
      </div>
      <p id={`${id}-may`} className="m-0 max-w-[760px] text-[12.5px] leading-normal text-sub">{ASSISTANT_MAY}</p>
      {now.on ? (
        <p role="status" className="m-0 text-[13px] leading-normal [overflow-wrap:anywhere]">On: {now.name} may approve for you. You can take back each approval on the model’s page.</p>
      ) : (
        <div className="flex max-w-[360px] flex-col gap-1.5">
          <label htmlFor={`${id}-name`} className="text-[12.5px] text-sub">What your assistant is called</label>
          <input ref={box} id={`${id}-name`} value={name} maxLength={ASSISTANT_NAME_MAX} disabled={busy} autoComplete="off" placeholder="Robin" onChange={(e) => { setTyped(e.target.value); setError(undefined); }}
            className="h-9 w-full rounded-lg border border-edge bg-well px-3 text-[14px] text-ink outline-none placeholder:text-mute focus:border-edge-strong max-[760px]:text-[16px]" />
        </div>
      )}
      {error && <p role="alert" className="m-0 text-[12.5px] leading-normal text-bad">{error}</p>}
    </Card>
  );
}
