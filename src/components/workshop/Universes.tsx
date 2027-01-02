'use client';
// The owner's universes on the Workshop's page (src/lib/universe.ts): the row that picks one, the head of the picked one, and the form that makes or
// changes one. Written by POST and PUT /api/universes, which the studio's universe.py answers; what the form sends is only what was changed.
import Link from 'next/link';
import { useEffect, useId, useRef, useState } from 'react';
import type { WorkshopList, WorkshopRow } from '@/server/workshop/view';
import { useFilms } from '@/components/data/films';
import { Btn, Card, CardHead, Dot } from '@/components/shell/atoms';
import { IconCheck, IconPlus } from '@/components/shell/icons';
import { andWords, UNIVERSE_NAME_MAX, universeOf, universesWith, type Universe } from '@/lib/universe';
import { cn } from '@/lib/utils';
import { Brand } from './Brand';
import { bringIntoView, Choice, FIELD, modelFileUrl, press, WaitRing } from './common';
import { Voices } from './Voices';

/** Whether a model is the owner's to decide on: a version, or a price. */
export const waitsForOwner = (m: WorkshopRow): boolean => m.waits || !!m.paid;

const CHIP = 'h-11 flex-none gap-2 whitespace-nowrap rounded-full px-4 text-[14px] max-[760px]:h-11';

/** All, each universe, and New universe, in one line that scrolls sideways where it is too long. Without a universe yet: what one is for. */
export function UniverseRow({ list, picked, onPick, onNew, making }: { list: WorkshopList; picked?: Universe; onPick: (id: string) => void; onNew: () => void; making: boolean }) {
  const row = useRef<HTMLDivElement>(null);
  const at = picked?.id ?? '';
  // the picked one is in view, also when the page opens on one far to the right
  useEffect(() => {
    const line = row.current;
    const chip = line?.querySelector<HTMLElement>('[aria-pressed="true"]');
    if (!line || !chip) return;
    const from = chip.offsetLeft - line.offsetLeft;
    if (from < line.scrollLeft || from + chip.offsetWidth > line.scrollLeft + line.clientWidth) line.scrollLeft = from - 48;
  }, [at]);
  if (!list.universes.length && !list.brokenUniverses.length) {
    return (
      <div data-universes="none" className="flex flex-wrap items-center gap-x-4 gap-y-3 rounded-[9px] border border-dashed border-edge-strong px-4 py-3.5">
        <p className="m-0 min-w-0 flex-[1_1_300px] text-[13px] leading-normal text-sub">Do you make videos for more than one page? Give each its own characters and style.</p>
        <Btn disabled={making} onClick={onNew} className="max-[760px]:h-11 max-[760px]:px-4"><IconPlus size={13} />New universe</Btn>
      </div>
    );
  }
  const waits = (u: Universe) => list.models.some((m) => u.characters.includes(m.id) && waitsForOwner(m));
  return (
    <div ref={row} data-universes={list.universes.length} role="group" aria-label="Universe"
      className="no-scrollbar -my-1 flex items-center gap-2 overflow-x-auto py-1 min-[761px]:flex-wrap max-[760px]:-mx-4 max-[760px]:px-4">
      <Choice on={!at} onClick={() => onPick('')} className={CHIP}>All</Choice>
      {list.universes.map((u) => (
        <Choice key={u.id} on={at === u.id} data-universe={u.id} onClick={() => onPick(u.id)} className={CHIP}>
          {u.name}{waits(u) && <><WaitRing /><span className="sr-only">, waits for you</span></>}
        </Choice>
      ))}
      <button type="button" disabled={making} onClick={onNew} className="inline-flex h-11 flex-none cursor-pointer items-center gap-1.5 whitespace-nowrap rounded-full border border-dashed border-edge-strong px-4 text-[14px] font-medium text-sub hover:text-ink disabled:cursor-not-allowed disabled:opacity-50"><IconPlus size={13} />New universe</button>
    </div>
  );
}

const styleName = (list: WorkshopList, id: string): string => list.styles.find((s) => s.id === id)?.name ?? id;

/** Its films, each a link; a draft that another film carried on is that film's. */
function UniverseFilms({ list, u }: { list: WorkshopList; u: Universe }) {
  const films = useFilms().films.filter((f) => !f.supersededBy && universeOf(f.project, list.universes)?.id === u.id);
  if (!films.length) return null;
  return (
    <nav data-universe-films={films.length} aria-label={`Films of ${u.name}`} className="no-scrollbar -my-1 flex items-center gap-2 overflow-x-auto py-1 min-[761px]:flex-wrap max-[760px]:-mx-4 max-[760px]:px-4">
      <span className="lbl flex-none">{films.length === 1 ? 'Film' : 'Films'}</span>
      {films.map((f) => <Link key={f.slug} href={`/films/${f.slug}`} title={f.title} className="inline-flex h-8 max-w-[280px] flex-none items-center rounded-lg border border-edge px-3 text-[13px] font-medium text-ink no-underline transition-colors hover:bg-raised max-[760px]:h-11"><span className="truncate">{f.title}</span></Link>)}
    </nav>
  );
}

/** The picked one, above its characters: its name, how many it has, its usual style, its films, its brand, its voices. */
export function UniverseHead({ list, u, n, onChange, changing, onSaved }: { list: WorkshopList; u: Universe; n: number; onChange: () => void; changing: boolean; onSaved: () => void }) {
  return (
    <div data-universe-head={u.id} className="flex flex-col gap-3">
      <div className="flex items-center justify-between gap-4">
        <div className="flex min-w-0 flex-col gap-0.5">
          <h2 className="m-0 text-[17px] font-semibold tracking-[-0.01em] [overflow-wrap:anywhere]">{u.name}</h2>
          <p className="m-0 text-[13px] leading-normal text-sub">{n === 0 ? 'no characters yet' : n === 1 ? '1 character' : `${n} characters`} · {u.style ? `usual style ${styleName(list, u.style)}` : 'no usual style yet'}</p>
        </div>
        <Btn disabled={changing} onClick={onChange} className="flex-none max-[760px]:h-11 max-[760px]:px-4">Change</Btn>
      </div>
      <UniverseFilms list={list} u={u} />
      <Brand u={u} />
      <Voices key={u.id} list={list} u={u} onSaved={onSaved} />
    </div>
  );
}

/** One character in the form: the whole row is the switch. */
function Member({ m, list, on, also, disabled, onFlip }: { m: WorkshopRow; list: WorkshopList; on: boolean; also: string[]; disabled: boolean; onFlip: () => void }) {
  return (
    <button type="button" role="switch" aria-checked={on} data-member={m.id} disabled={disabled} onClick={onFlip}
      className={cn('flex min-h-[60px] w-full min-w-0 cursor-pointer items-center gap-3 rounded-lg border px-2.5 py-2 text-left transition-colors disabled:cursor-not-allowed', on ? 'border-sub bg-raised' : 'border-edge bg-panel hover:border-edge-strong')}>
      <span className="relative box-border size-11 flex-none overflow-hidden rounded-md border border-line bg-tile">
        {/* eslint-disable-next-line @next/next/no-img-element */}
        {m.picture && <img src={modelFileUrl(m.id, m.picture, 160)} alt="" loading="lazy" className="absolute inset-0 size-full object-cover" />}
      </span>
      <span className="flex min-w-0 flex-1 flex-col gap-0.5">
        <span className="text-[14px] font-medium leading-snug text-ink [overflow-wrap:anywhere]">{m.name}</span>
        <span className="text-[12.5px] leading-snug text-sub [overflow-wrap:anywhere]">{styleName(list, m.style)}{also.length > 0 && ` · also in ${andWords(also)}`}</span>
      </span>
      <span aria-hidden="true" className={cn('flex size-6 flex-none items-center justify-center rounded-full border', on ? 'border-ink bg-ink text-bg' : 'border-edge-strong')}>{on && <IconCheck size={13} />}</span>
    </button>
  );
}

/** New universe, and Change (`u`: the one as it was when this opened). `onDone`: made or saved, by its id. `onEdited`: whether it holds what is not
 *  saved yet. `asked`: how often something was pressed that would have put it away with that in it: it stays, and says how to go on. */
export function UniverseForm({ list, u, asked, onEdited, onDone, onClose }: { list: WorkshopList; u?: Universe; asked: number; onEdited: (edited: boolean) => void; onDone: (id: string) => void; onClose: () => void }) {
  const id = useId();
  const [name, setName] = useState(u?.name ?? '');
  const [style, setStyle] = useState(u?.style ?? '');
  const [inside, setInside] = useState<ReadonlySet<string>>(() => new Set(u?.characters));
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string>();
  const flip = (m: string) => { setError(undefined); setInside((s) => new Set(s.has(m) ? [...s].filter((x) => x !== m) : [...s, m])); };
  const [more, less] = [[...inside].filter((m) => !u?.characters.includes(m)), (u?.characters ?? []).filter((m) => !inside.has(m))];
  const edited = name.trim() !== (u?.name ?? '') || style !== (u?.style ?? '') || !!more.length || !!less.length;
  useEffect(() => { onEdited(edited); return () => onEdited(false); }, [edited, onEdited]);
  const [askedAt] = useState(asked);
  const first = useRef<HTMLParagraphElement>(null);
  useEffect(() => { if (asked > askedAt) bringIntoView(first.current); }, [asked, askedAt]);

  async function save() {
    const changed = u && { ...(name.trim() !== u.name ? { name } : {}), ...(style !== (u.style ?? '') ? { style: style || null } : {}), ...(more.length ? { in: more } : {}), ...(less.length ? { out: less } : {}) };
    if (u && !edited) { onClose(); return; }
    setBusy(true);
    setError(undefined);
    const r = changed ? await press<{ universe?: Universe }>(`/api/universes/${encodeURIComponent(u.id)}`, changed, false, 'PUT') : await press<{ universe?: Universe }>('/api/universes', { name, ...(style ? { style } : {}), characters: more });
    setBusy(false);
    if (r.universe) onDone(r.universe.id);
    else setError(r.error ?? 'It was not saved');
  }

  const others = list.universes.filter((x) => x.id !== u?.id);
  return (
    <Card aria-label={u ? `Change ${u.name}` : 'New universe'} data-universe-form={u?.id ?? 'new'}>
      <CardHead label={u ? 'Change' : 'New universe'} />
      <div className="flex flex-col gap-5 p-4">
        <div className="flex max-w-[420px] flex-col gap-1.5">
          <label htmlFor={`${id}-name`} className="lbl">Name</label>
          <input id={`${id}-name`} value={name} autoFocus={!u} maxLength={UNIVERSE_NAME_MAX} autoComplete="off" placeholder="Sunny Bakery" onChange={(e) => { setName(e.target.value); setError(undefined); }}
            className={cn(FIELD, 'h-11 border-edge px-3 text-[14px] max-[760px]:text-[16px]')} />
        </div>
        <div className="flex flex-col gap-1.5" role="group" aria-label="Usual style">
          <span className="lbl">Usual style</span>
          <div className="flex flex-wrap gap-2">
            {[...list.styles, { id: '', name: 'Not yet' }].map((s) => <Choice key={s.id} on={style === s.id} onClick={() => { setStyle(s.id); setError(undefined); }} className="max-[760px]:h-11">{s.name}</Choice>)}
          </div>
        </div>
        <div className="flex flex-col gap-1.5" role="group" aria-label="Who is in it?">
          <span className="lbl">Who is in it?</span>
          {list.models.length ? (
            <div className="grid grid-cols-2 gap-2 max-[760px]:grid-cols-1">
              {list.models.map((m) => <Member key={m.id} m={m} list={list} on={inside.has(m.id)} also={universesWith(m.id, others).map((x) => x.name)} disabled={busy} onFlip={() => flip(m.id)} />)}
            </div>
          ) : <p className="m-0 text-[13px] leading-normal text-sub">There are no characters yet. You can put them in later.</p>}
        </div>
        <div className="flex flex-wrap items-center gap-2">
          <Btn primary disabled={busy || !name.trim()} onClick={() => void save()} className="max-[760px]:h-11 max-[760px]:px-5">{busy && <Dot state="running" />}{busy ? 'Saving…' : u ? 'Save' : 'Make it'}</Btn>
          <Btn ghost disabled={busy} onClick={onClose} className="max-[760px]:h-11 max-[760px]:px-4">Cancel</Btn>
        </div>
        {asked > askedAt && edited && !busy && <p ref={first} key={asked} role="alert" data-save-first="" className="m-0 text-[13px] font-medium leading-normal text-warn">Save or cancel first.</p>}
        {error && <p role="alert" className="m-0 text-[13px] leading-normal text-bad [overflow-wrap:anywhere]">{error}</p>}
      </div>
    </Card>
  );
}

/** Those whose file cannot be read, by their folders' names. */
export function BrokenUniverses({ list }: { list: WorkshopList }) {
  const ids = list.brokenUniverses.map((b) => b.id);
  if (!ids.length) return null;
  return (
    <Card dashed data-broken-universes={ids.join()} className="px-4 py-3.5 text-[13px] leading-normal text-sub [overflow-wrap:anywhere]">
      {ids.length === 1 ? 'One universe could not be read' : `${ids.length} universes could not be read`}: {ids.join(', ')}. Nothing is lost: ask Alma to look at {ids.length === 1 ? 'it' : 'them'}.
    </Card>
  );
}
