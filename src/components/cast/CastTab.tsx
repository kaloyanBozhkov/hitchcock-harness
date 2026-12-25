'use client';
// The Cast tab: beside "Waiting for you" under the
// board, the way a step's tab is; it replaces the Characters page. Three groups (Speaking characters, Non-speaking
// characters, Objects), one row per person or object: its face or picture, its name and where it is used, five small
// tiles (face, clothing, sheet, voice, element) carrying the board's marks, and where it stands. A character's looks sit
// under that one person, in film order. A finished row folds to one line, a finished group to one line of faces (its header opens
// and folds it again, sliding); a row with work left stays open. What waits for the user is amber, and "Pick on its card" opens the one card on the
// person's page (the same card as in "Waiting for you"; the options are never tapped on a row). Rows slide open and
// shut. On the phone the rows are one line each, the open one with its tiles and looks under it.
import Link from 'next/link';
import { useEffect, useRef, useState } from 'react';
import type { FilmState } from '@/server/types';
import { asksId, KINDS, lookOfWait, scenesWords, standWords, type CastByKind, type CastGroup, type CastKind, type CastLook, type CastMember } from '@/components/lib/castKinds';
import { IconChevronDown, IconChevronRight } from '@/components/shell/icons';
import { Reveal } from '@/components/shell/Reveal';
import { cn } from '@/lib/utils';
import { refData } from '@/components/lib/refPick';
import { characterRefOf } from '@/components/characters/Cards';
import { filmVideo } from '@/lib/video';
import { FromWorkshop } from './FromWorkshop';
import { Avatar, CastGlyph, SceneChip, Tag, TileView, type ToRepo } from './parts';

const NOTE: Partial<Record<CastKind, string>> = {
  silent: 'Silent people and groups of extras: no voice, and an image element in place of a video element.',
  object: 'Props: a picture each, inside and outside if it has both, and an element where one is made.',
};
/** The same on a Blender film, whose people are 3D characters and need no element. */
const NOTE_BLENDER: typeof NOTE = {
  silent: 'Silent people and groups of extras: a 3D character each, and no voice.',
  object: 'Props of the story. A 3D character can’t hold or use one yet.',
};

/** The line under a member's name: where it is used, where it came from, what it is. */
export function memberLine(m: CastMember): string {
  const where = m.scenes.length ? scenesWords(m.scenes) : '';
  if (m.kind === 'object') return m.notUsed ? 'Not used: no scene file names it any more' : where ? `In ${where}` : 'Object';
  if (m.looks.length && m.kind === 'speaking') return `${m.group ? 'Group' : 'Face'}, voice and ${m.looks.length} looks${where ? ` · in ${where}` : ''}`;
  const from = m.ref?.model?.id ? ' · from the Workshop' : m.reusedFrom ? ` · from ${m.reusedFrom}` : m.reused ? ' · from the library' : '';
  if (m.kind === 'speaking') return `${where ? `Speaks in ${where}` : 'Speaking'}${from}`;
  // a group says it is one (on the phone its tag is hidden): "Group of extras · in S1, S2, S3"
  return `${m.group ? 'Group of extras' : 'Silent'}${where ? ` · in ${where}` : ''}${from}`;
}

/** The amber line of a row with something waiting: the question, as "Waiting for you" words it. */
const waitLine = (m: CastMember) => (m.waiting.length ? `${m.waiting[0].title}${m.waiting.length > 1 ? ` and ${m.waiting.length - 1} more` : ''}` : '');

const LOOK_WORD: Record<CastLook['state'], string> = { picked: 'Picked', waiting: 'Waiting for your pick', making: 'Being made', todo: 'To make' };

function LookRow({ l, toRepo, href: page, own }: { l: CastLook; toRepo: ToRepo; href: string; own: boolean }) {
  const wait = l.state === 'waiting';
  // "Pick on its card" lands on the look's own block of cards when it holds one, else on the person's
  const href = `${page}#${asksId(own ? l.id : undefined)}`;
  return (
    <div data-look={l.id} className="grid grid-cols-[minmax(0,1fr)_auto_168px] items-center gap-4 py-2.5 max-[760px]:grid-cols-[minmax(0,1fr)_auto] max-[760px]:gap-2 max-[760px]:rounded-lg max-[760px]:border max-[760px]:px-3 max-[760px]:py-2.5"
      style={{ borderColor: wait ? 'rgba(245,158,11,.45)' : undefined }}>
      <span className="flex min-w-0 flex-col gap-1.5 max-[760px]:flex-row max-[760px]:flex-wrap max-[760px]:items-center">
        <span className="text-[13px] font-medium text-ink">{l.name}</span>
        {l.scenes.length > 0 && <span className="flex flex-wrap gap-1">{l.scenes.map((x) => <SceneChip key={x} id={x} />)}</span>}
      </span>
      {/* on the phone a picked look is one line; the others show their tiles */}
      <span className={cn('flex items-start gap-3 max-[760px]:col-span-2 max-[760px]:row-start-2', l.state === 'picked' && 'max-[760px]:hidden')}>
        {l.tiles.map((t) => <TileView key={t.key} t={t} toRepo={toRepo} hot={t.mark === 'now'} />)}
      </span>
      <span className="flex flex-col items-end gap-1.5 text-right text-[12.5px] max-[760px]:col-start-2 max-[760px]:row-start-1">
        <span className={cn('inline-flex items-center gap-1.5', wait ? 'text-warn' : l.state === 'picked' ? 'text-ink-3' : 'text-sub')}>
          <CastGlyph m={l.state === 'picked' ? 'done' : wait ? 'now' : l.state === 'making' ? 'run' : 'todo'} />{LOOK_WORD[l.state]}
        </span>
        {wait && (
          <Link href={href} data-pick-on-card
            className="inline-flex h-7 items-center gap-1 rounded-md border border-warn/50 bg-warn/10 px-2.5 text-[12.5px] font-medium text-warn no-underline transition-colors duration-200 hover:bg-warn/20 max-[760px]:hidden">
            Pick on its card<IconChevronRight size={12} />
          </Link>
        )}
      </span>
      {wait && (
        <Link href={href} className="col-span-2 inline-flex h-11 items-center justify-center gap-1 rounded-lg border border-warn/50 bg-warn/10 text-[13px] font-medium text-warn no-underline min-[761px]:hidden">
          Pick on its card<IconChevronRight size={12} />
        </Link>
      )}
    </div>
  );
}

function MemberRow({ s, m, toRepo, base, onChip, first }: { s: FilmState; m: CastMember; toRepo: ToRepo; base: string; onChip?: (id: string, label: string) => void; first: boolean }) {
  const hasLooks = m.looks.length > 0;
  const work = m.state !== 'done' && m.state !== 'unused';
  const [open, setOpen] = useState(hasLooks && work);
  const href = `${base}/character/${encodeURIComponent(m.id)}`;
  const wait = m.state === 'now';
  const line = waitLine(m);
  const stand = standWords(m);
  // a person's reference for Alma's message box (Option-click), as the cards had it
  const ref = m.ref ? refData(characterRefOf(s, m.ref)) : {};
  const looksWord = m.group ? 'Its looks' : 'Looks';
  return (
    <div data-cast-member={m.id} data-state={m.state} {...ref}
      className={cn('relative min-w-0 transition-colors duration-200', !first && 'border-t border-line', wait && 'bg-warn/[0.04]', m.notUsed && 'opacity-55')}>
      {wait && <span aria-hidden="true" className="absolute inset-y-0 left-0 w-[2px] bg-warn" />}
      <div className="grid grid-cols-[40px_minmax(0,1fr)_auto_112px] items-center gap-x-3.5 px-3.5 py-3 max-[760px]:grid-cols-[32px_minmax(0,1fr)_auto] max-[760px]:gap-x-3 max-[760px]:py-2.5">
        <Avatar m={m} toRepo={toRepo} size={40} />
        <Link href={href} onClick={() => onChip?.(`char:${m.id}`, `${m.id} · ${m.name}`)} className="flex min-w-0 flex-col gap-1 text-ink no-underline">
          <span className="flex min-w-0 items-center gap-2">
            <span className="truncate text-[14px] font-medium">{m.name}</span>
            {m.reused && <Tag className="max-[760px]:hidden">From the library</Tag>}
            {m.group && <Tag className="max-[760px]:hidden">{m.looks.length ? 'Group' : 'Group of extras'}</Tag>}
            {hasLooks && <Tag className="max-[760px]:hidden">{m.looks.length} looks</Tag>}
          </span>
          <span className="truncate text-[12.5px] text-sub">{memberLine(m)}</span>
          {line && <span className="truncate text-[12.5px] text-warn">{line}</span>}
        </Link>
        <span className={cn('flex items-start gap-3', !open && 'max-[760px]:hidden', 'max-[760px]:col-span-3 max-[760px]:row-start-2 max-[760px]:flex-wrap max-[760px]:pt-2.5')}>
          {m.tiles.map((t, i) => <TileView key={`${t.key}${i}`} t={t} toRepo={toRepo} hot={t.mark === 'now'} />)}
        </span>
        <span className="flex items-center justify-end gap-2 text-[12.5px] max-[760px]:col-start-3 max-[760px]:row-start-1">
          <span className={cn('inline-flex items-center gap-1.5 whitespace-nowrap', wait ? 'text-warn' : m.state === 'done' ? 'text-ink-3' : 'text-sub')}>
            {m.state === 'done' && <CastGlyph m="done" />}{wait && <CastGlyph m="now" className="min-[761px]:hidden" />}
            <span className="max-[760px]:hidden">{stand}</span><span className="min-[761px]:hidden">{m.state === 'done' ? 'Done' : m.notUsed ? 'Not used' : `${m.done} of ${m.of}`}</span>
          </span>
          {hasLooks ? (
            <button type="button" onClick={() => setOpen((x) => !x)} aria-expanded={open} aria-label={open ? `Fold ${m.name}'s looks` : `Open ${m.name}'s looks`}
              className="flex size-7 flex-none cursor-pointer items-center justify-center rounded-md text-sub transition-colors duration-150 hover:bg-raised hover:text-ink max-[760px]:size-11">
              <IconChevronDown size={13} className={cn('transition-transform duration-200', open && 'rotate-180')} />
            </button>
          ) : (
            <Link href={href} aria-label={`Open ${m.name}`} className="flex size-7 flex-none items-center justify-center rounded-md text-sub no-underline transition-colors duration-150 hover:bg-raised hover:text-ink max-[760px]:hidden">
              <IconChevronRight size={13} />
            </Link>
          )}
        </span>
      </div>
      {hasLooks && (
        <Reveal open={open}>
          <div className="ml-[68px] mr-3.5 mb-3 border-l border-line pl-4 max-[760px]:ml-3.5 max-[760px]:border-l-0 max-[760px]:pl-0">
            <span className="block pb-1 text-[11px] uppercase tracking-[0.08em] text-mute">{looksWord}, in film order</span>
            <div className="flex flex-col max-[760px]:gap-2">
              {m.looks.map((l, i) => <div key={l.id} className={cn(i > 0 && 'min-[761px]:border-t min-[761px]:border-line/60')}><LookRow l={l} toRepo={toRepo} href={href} own={m.waiting.some((it) => lookOfWait(m, it) === l)} /></div>)}
            </div>
          </div>
        </Reveal>
      )}
    </div>
  );
}

function GroupView({ s, g, toRepo, base, onChip, focus }: { s: FilmState; g: CastGroup; toRepo: ToRepo; base: string; onChip?: (id: string, label: string) => void; focus: boolean }) {
  const allDone = g.members.length > 0 && g.done === g.of;
  // a finished group folds to one line of faces; the group pressed on the board opens
  const [open, setOpen] = useState(!allDone || focus);
  const box = useRef<HTMLElement>(null);
  useEffect(() => {
    if (!focus) return;
    setOpen(true);
    box.current?.scrollIntoView({ behavior: window.matchMedia('(prefers-reduced-motion: reduce)').matches ? 'auto' : 'smooth', block: 'start' });
  }, [focus]);
  if (!g.members.length) return null;
  const note = (filmVideo(s).backend === 'blender' ? NOTE_BLENDER : NOTE)[g.kind];
  const waitM = g.members.find((m) => m.state === 'now');
  const unused = g.members.filter((m) => m.notUsed).length;
  const head = `${g.done} of ${g.of} done${unused ? ` · ${unused} not used` : ''}`;
  const glyph = waitM ? 'now' : allDone ? 'done' : g.members.some((m) => m.state === 'run') ? 'run' : 'todo';
  // One header that opens and folds the group, both ways. Folded, it is one line of faces, the group's name and its
  // count; open, the name as a heading over the rows. The name is never squeezed (the phone, 390 px): the faces give way
  // first (3 at most there, cut by the space left), and the count is short there ("8/8") as the stages say it.
  return (
    <section ref={box} data-cast-group={g.kind} aria-label={g.title} className="flex min-w-0 scroll-mt-4 flex-col">
      <h2 className="m-0 text-[length:inherit] font-[inherit]">
        <button type="button" onClick={() => setOpen((x) => !x)} aria-expanded={open} data-group-toggle data-group-folded={open ? undefined : ''}
          aria-label={`${open ? 'Fold' : 'Open'} ${g.title}, ${head}`}
          className={cn('flex w-full min-w-0 cursor-pointer items-center gap-3 rounded-[10px] border text-left transition-[background-color,border-color,padding,min-height] duration-200 ease-out',
            open ? 'min-h-8 border-transparent bg-transparent px-0.5 hover:bg-raised/40' : 'min-h-12 border-edge bg-panel px-3.5 hover:bg-raised')}>
          <span aria-hidden className={cn('grid min-w-0 transition-[grid-template-columns,opacity,margin] duration-200 ease-out', open ? '-mr-3 grid-cols-[0fr] opacity-0' : 'grid-cols-[1fr] opacity-100')}>
            <span data-group-faces className="flex min-w-0 items-center gap-1.5 overflow-hidden">
              {g.members.slice(0, 6).map((m, i) => <span key={m.id} className={cn('flex flex-none', i >= 3 && 'max-[760px]:hidden')}><Avatar m={m} toRepo={toRepo} size={22} /></span>)}
            </span>
          </span>
          <span data-group-title className={cn('flex-none whitespace-nowrap tracking-[-0.01em] text-ink transition-[font-size] duration-200', open ? 'text-[15px] font-semibold' : 'text-[13.5px] font-medium')}>{g.title}</span>
          <span className={cn('ml-auto inline-flex min-w-0 items-center gap-1.5 text-[12.5px]', waitM ? 'text-warn' : 'text-sub')}>
            <CastGlyph m={glyph} />
            <span className="truncate max-[760px]:hidden">{head}{open && waitM ? ` · ${waitM.name} waits for you` : ''}</span>
            <span className="whitespace-nowrap min-[761px]:hidden">{g.done}/{g.of}</span>
          </span>
          <IconChevronDown size={13} className={cn('flex-none text-sub transition-transform duration-200', open && 'rotate-180')} />
        </button>
      </h2>
      <Reveal open={open}>
        <div className="flex flex-col gap-2.5 pt-1">
          {note && <span className="px-0.5 text-[12.5px] text-sub max-[760px]:hidden">{note}</span>}
          <div className="flex flex-col overflow-hidden rounded-[10px] border border-edge bg-panel">
            {g.members.map((m, i) => <MemberRow key={m.id} s={s} m={m} toRepo={toRepo} base={base} onChip={onChip} first={i === 0} />)}
          </div>
        </div>
      </Reveal>
    </section>
  );
}

/** "3 speaking, 4 non-speaking, 4 objects (1 not used) · 10 of 11 done · 1 waits for you": the tab's line beside the chips. */
export function castTabLine(cast: CastByKind): string {
  const g = cast.groups;
  if (!cast.listed) return 'The cast is listed when the script is locked: every row starts at 0.';
  const counted = cast.all.filter((m) => !m.notUsed);
  const done = counted.filter((m) => m.state === 'done').length;
  const unused = cast.all.length - counted.length;
  const waits = counted.reduce((n, m) => n + m.waiting.length, 0);
  // the objects counted as the Objects box counts them: the used ones, the unused named apart ("4 objects (1 not used)")
  const objs = g.object.members.filter((m) => !m.notUsed).length;
  return [
    `${g.speaking.members.length} speaking, ${g.silent.members.length} non-speaking, ${objs} ${objs === 1 ? 'object' : 'objects'}${unused ? ` (${unused} not used)` : ''}`,
    `${done} of ${counted.length} done`,
    waits ? `${waits} ${waits === 1 ? 'waits' : 'wait'} for you` : '',
  ].filter(Boolean).join(' · ');
}

export function CastTab({ s, cast, base, toRepo, focus, onChip }: { s: FilmState; cast: CastByKind; base: string; toRepo: ToRepo; focus?: CastKind; onChip?: (id: string, label: string) => void }) {
  // a Blender film's characters come from the Workshop, before its script is locked too
  const workshop = filmVideo(s).backend === 'blender' ? <FromWorkshop s={s} base={base} /> : null;
  if (!cast.listed) {
    const empty = (
      <div data-cast-empty className="flex flex-col gap-1.5 rounded-[10px] border border-dashed border-edge-strong px-4 py-4">
        <span className="text-[14px] font-medium">No cast yet</span>
        <span className="text-[12.5px] leading-normal text-sub">Once the script is locked, Alma lists the cast here by kind (speaking, non-speaking, objects), and every row starts at 0.</span>
      </div>
    );
    return workshop ? <div className="flex min-w-0 flex-col gap-6">{workshop}{empty}</div> : empty;
  }
  return (
    <div data-cast-tab className="flex min-w-0 flex-col gap-6">
      {workshop}
      {KINDS.map((k) => <GroupView key={k} s={s} g={cast.groups[k]} toRepo={toRepo} base={base} onChip={onChip} focus={focus === k} />)}
    </div>
  );
}
