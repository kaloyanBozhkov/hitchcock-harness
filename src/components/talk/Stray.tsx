'use client';
// Sound of a talk that is not on the Mac any more (it was deleted there), and is on this phone only: to be heard, put into a new talk, or removed.
import { useRouter } from 'next/navigation';
import { useState } from 'react';
import { ListenButton } from '@/components/media/Sound';
import { clock, plural, Tap } from '@/components/record/parts';
import { Card } from '@/components/shell/atoms';
import { Refused } from './Part';
import type { Sending } from './sending';
import { intoNewTalk, removeSound } from './useTalk';

export function Stray({ slug, sending }: { slug: string; sending: readonly Sending[] }) {
  const router = useRouter();
  const [moving, setMoving] = useState(false);
  const [error, setError] = useState<string>();
  const gone = sending.flatMap((s) => (s.trouble === 'gone' && s.ended ? [{ take: s.take, ...s.ended }] : []));
  if (!gone.length) return null;
  const move = async () => {
    setMoving(true);
    setError(undefined);
    const to = await intoNewTalk(slug);
    setMoving(false);
    if ('slug' in to) router.push(`/talk/${to.slug}`); else setError(to.error);
  };
  return (
    <Card aria-label="Sound without a talk">
      <div className="flex flex-col gap-3 px-4 py-3">
        <p role="status" className="m-0 text-[15px] leading-normal text-ink-2">{plural(gone.length, 'recording')} on this phone {gone.length > 1 ? 'belong' : 'belongs'} to a talk that is not on your Mac any more.</p>
        <Tap primary disabled={moving} className="h-12 w-full justify-center text-[16px]" onClick={() => void move()}>Put {gone.length > 1 ? 'them' : 'it'} into a new talk</Tap>
        {error && <p role="alert" className="m-0 text-[13px] leading-normal text-bad">{error}</p>}
      </div>
      <ul role="list" className="m-0 list-none border-t border-line p-0">
        {gone.map(({ take, seconds, url }) => (
          <li key={take} className="flex flex-col gap-2 border-b border-line px-4 py-3 last:border-b-0">
            <div><ListenButton path={url} seconds={seconds} label={`the recording of ${clock(seconds)}`} disabled={moving} /></div>
            {!moving && <Refused name={`the recording of ${clock(seconds)}`} onRemove={() => removeSound(slug, take)} />}
          </li>
        ))}
      </ul>
    </Card>
  );
}
