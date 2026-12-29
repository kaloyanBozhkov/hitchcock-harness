'use client';
// One part of a talk: listen, record it again, leave it out; its other recordings; and one that is not with the Mac yet.
import { useState } from 'react';
import { LANGUAGES, type Coming, type TalkPart } from '@/lib/talk';
import { ListenButton } from '@/components/media/Sound';
import { clock, Tap } from '@/components/record/parts';
import { cn } from '@/lib/utils';
import { big, farOf, givenUp, partWords, STAY } from './say';
import type { Sending } from './sending';
import { TalkText } from './TalkText';
import type { TalkStore } from './useTalk';

const ROW = 'flex flex-col gap-2 border-b border-line px-4 py-3 last:border-b-0';
const SMALL = 'm-0 text-[13px] leading-normal [overflow-wrap:anywhere]';

function Head({ name, seconds, more, dim }: { name: string; /** 0: not known yet. */ seconds: number; more?: string; dim?: boolean }) {
  return <h3 className={cn('m-0 text-[15px] font-medium leading-snug', dim ? 'text-sub' : 'text-ink')}>{name}{seconds > 0 && <> · <span className="tabular-nums">{clock(seconds)}</span></>}{more && ` · ${more}`}</h3>;
}

/** Try again, or let it go: that is asked once more, since nothing brings it back to this page. */
export function Refused({ name, onAgain, onRemove }: { /** Of what, for a screen reader. */ name: string; onAgain?: () => void; onRemove: () => void }) {
  const [sure, setSure] = useState(false);
  return (
    <div className="flex flex-col gap-2">
      {sure && <p role="status" className={cn(SMALL, 'text-ink-2')}>Remove this recording? You can’t get it back here.</p>}
      {/* where a finger just was, a second tap keeps it */}
      <div className="flex flex-wrap justify-between gap-2">
        {!sure && onAgain && <Tap className="px-4" aria-label={`Try again: ${name}`} onClick={onAgain}>Try again</Tap>}
        <Tap key="ask" ghost={!sure} className={cn('px-4', sure && 'w-full justify-center')} aria-label={`${sure ? 'Keep it' : 'Remove it'}: ${name}`} onClick={() => setSure(!sure)}>{sure ? 'Keep it' : 'Remove it'}</Tap>
      </div>
      {sure && <Tap className="w-full justify-center px-4 text-bad" aria-label={`Yes, remove it: ${name}`} onClick={onRemove}>Yes, remove it</Tap>}
    </div>
  );
}

/** Where a recording of this page stands on its way to the Mac. */
function Way({ sending: s, name, store, onGone }: { sending: Sending; name: string; store: TalkStore; onGone?: () => void }) {
  if (s.trouble !== 'refused' && s.trouble !== 'gone') return <p role="status" className={cn(SMALL, s.trouble ? 'text-warn' : 'text-sub')}>{!s.trouble ? `Saving…${farOf(s)}` : `Not on your Mac yet. ${s.loose ? STAY : 'It’s kept on this phone.'}`}</p>;
  // removed now, it would be gone with the piece that has all the words
  if (!givenUp(s)) return <p role="status" className={cn(SMALL, 'text-warn')}>Your Mac can’t use it yet. The rest of it may still come: keep this page open.</p>;
  return (
    <>
      <p role="alert" className={cn(SMALL, 'text-bad')}>{s.why ?? 'Your Mac did not take it.'}{s.file ? '' : s.loose ? ' It stays here until you close the page.' : ' It stays on this phone.'}</p>
      {/* a file is still where it was picked, and as it is it won't do */}
      <Refused name={name} onAgain={s.file ? undefined : () => store.tryAgain(s.take)} onRemove={() => { store.remove(s.take); onGone?.(); }} />
    </>
  );
}

/** A recording that has ended, before the talk has it. */
export function NewPart({ sending, again, store, onGone }: { sending: Sending; /** The number of the part that it is once more. */ again?: number; store: TalkStore; /** The owner removed it, and its buttons with it. */ onGone: () => void }) {
  const { ended } = sending;
  if (!ended) return null;
  const name = again ? `${big(partWords(again))}, recorded again` : sending.file ? 'Added recording' : 'New part';
  return (
    <li className={ROW}>
      <Head name={name} seconds={ended.seconds} />
      <div><ListenButton path={ended.url} seconds={ended.seconds} label={name} /></div>
      <Way sending={sending} name={`${name}, ${clock(ended.seconds)}`} store={store} onGone={onGone} />
    </li>
  );
}

/** Some of it is on the Mac, and this page is not the one that records it. */
export function ComingPart({ coming, onKeep }: { coming: Coming; onKeep: (c: Coming) => void }) {
  return (
    <li className={ROW}>
      <h3 className="m-0 text-[15px] font-medium leading-snug">{big(partWords(coming.n))} has no end yet</h3>
      <p className={cn(SMALL, 'text-sub')}>This page was closed in the middle of it, or it is being recorded in another tab. What your Mac has of it is safe.</p>
      <Tap className="self-start px-4" aria-label={`Keep what is there of ${partWords(coming.n)}`} onClick={() => onKeep(coming)}>Keep what is there</Tap>
    </li>
  );
}

export function Part({ part: p, sending, store, onRecord }: { part: TalkPart; /** The rest of it is still on its way. */ sending?: Sending; store: TalkStore; onRecord: (part: string) => void }) {
  const name = partWords(p.n);
  const language = p.language === 'en' ? undefined : LANGUAGES.find(([l]) => l === p.language)?.[1];
  return (
    <li data-part={p.part} data-out={p.out} className={ROW}>
      <div className="flex flex-wrap items-center justify-between gap-x-3">
        <Head name={big(name)} seconds={p.seconds} more={[language, p.out && 'left out'].filter(Boolean).join(' · ')} dim={p.out} />
        {!p.out && <Tap ghost className="-mx-3" aria-label={`Leave ${name} out`} onClick={() => void store.act('out', { part: p.part, out: true })}>Leave out</Tap>}
      </div>
      {p.cut && !sending && <p className={cn(SMALL, 'text-sub')}>It stopped early. What came up to then is here.</p>}
      <div className="flex flex-wrap gap-2">
        <ListenButton path={p.sound} seconds={p.seconds} label={name} />
        {p.out
          ? <Tap aria-label={`Take ${name} back in`} onClick={() => void store.act('out', { part: p.part, out: false })}>Take it back in</Tap>
          : <Tap aria-label={`Record ${name} again`} onClick={() => onRecord(p.part)}>Record again</Tap>}
      </div>
      {sending && <Way sending={sending} name={name} store={store} />}
      <TalkText part={p} name={name} onAgain={() => void store.act('again', { part: p.part })}
        onMend={(body) => store.act('mend', body)} all={store.view?.parts} />
      {p.others?.map((o) => (
        <div key={o.id} className="flex flex-col gap-2 border-l-2 border-edge-strong pl-3">
          <p className={cn(SMALL, 'text-sub')}>Another recording of this part, {clock(o.seconds)}</p>
          <div className="flex flex-wrap gap-2">
            <ListenButton path={o.sound} seconds={o.seconds} label={`the other recording of ${name}, ${clock(o.seconds)}`} />
            <Tap aria-label={`Use the other recording of ${name}, ${clock(o.seconds)}`} onClick={() => store.use(p.part, o.id)}>Use this one</Tap>
          </div>
        </div>
      ))}
    </li>
  );
}
