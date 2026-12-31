'use client';
// The brand of the picked universe, under its head (Universes.tsx): its logo, its address, its colours, the outro of its films and its note, each only
// where there is one. Shown and not changed here: the user tells Alma, and universe.py brand writes it.
import Link from 'next/link';
import { useState } from 'react';
import { momentAddress } from '@/components/library/shelfWalk';
import { mediaUrl } from '@/components/media/Media';
import { Card } from '@/components/shell/atoms';
import { IconArrowUpRight, IconChevronRight } from '@/components/shell/icons';
import type { Universe } from '@/lib/universe';
import { cn } from '@/lib/utils';

const LINK = 'inline-flex min-h-11 min-w-0 items-center gap-1.5 text-ink no-underline hover:underline underline-offset-4';

/** On a middle grey, so that one with nothing behind it is seen whether it is dark or light. */
function Logo({ src, name }: { src: string; name: string }) {
  const [gone, setGone] = useState<string>();
  if (gone === src) return null;
  // eslint-disable-next-line @next/next/no-img-element -- the media route already serves a sized picture
  return <img data-brand-logo="" src={src} alt={`The logo of ${name}`} onError={() => setGone(src)} className="block h-12 w-auto max-w-[45%] flex-none rounded-lg bg-[#85858c] object-contain" />;
}

export function Brand({ u, className }: { u: Universe; className?: string }) {
  const { web, colours, logo, outro, note } = u.brand;
  if (!web && !colours && !logo && !outro && !note) {
    return <Card dashed data-brand="none" className={cn('px-4 py-3.5 text-[13px] leading-normal text-sub', className)}>No brand yet. Tell Alma the web address and the colours, and attach the logo.</Card>;
  }
  return (
    <Card aria-label={`The brand of ${u.name}`} data-brand={u.id} className={cn('flex flex-col gap-3 px-4 py-3.5', className)}>
      {(logo || web) && (
        <div className="flex min-w-0 flex-wrap items-center gap-x-3 gap-y-1">
          {logo && <Logo src={`${mediaUrl(logo.path, { w: 320 })}&v=${logo.v}`} name={u.name} />}
          {web && (
            <a href={/^https?:\/\//i.test(web) ? web : `https://${web}`} target="_blank" rel="noreferrer" className={cn(LINK, 'max-w-full text-[15px] font-medium')}>
              <span className="min-w-0 [overflow-wrap:anywhere]">{web.replace(/^https?:\/\//i, '').replace(/\/$/, '')}</span><IconArrowUpRight size={14} className="flex-none text-sub" />
            </a>
          )}
        </div>
      )}
      {colours && (
        <ul role="list" aria-label="Colours" className="m-0 flex list-none flex-wrap gap-x-4 gap-y-2 p-0">
          {colours.map((c) => (
            <li key={`${c.name}${c.hex}`} title={c.hex} className="flex min-w-0 items-center gap-2 text-[13px] leading-snug text-ink-2">
              <span aria-hidden="true" className="size-4 flex-none rounded-full border border-edge-strong" style={{ background: c.hex }} /><span className="min-w-0 [overflow-wrap:anywhere]">{c.name}</span>
            </li>
          ))}
        </ul>
      )}
      {note && <p className="m-0 max-w-[640px] text-[13px] leading-normal text-ink-2 [overflow-wrap:anywhere]">{note}</p>}
      {outro && (
        <Link href={momentAddress(outro.id)} data-brand-outro={outro.id} className={cn(LINK, '-my-2.5 w-fit max-w-full text-[13px]')}>
          <span className="min-w-0 [overflow-wrap:anywhere]"><span className="text-sub">Outro: </span>{outro.name}</span><IconChevronRight size={14} className="flex-none text-sub" />
        </Link>
      )}
      <p className="m-0 text-[12.5px] leading-normal text-sub">To change any of this, tell Alma.</p>
    </Card>
  );
}
