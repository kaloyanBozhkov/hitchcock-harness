'use client';
// "Cast from the Workshop" at the head of a Blender film's Cast tab (the Characters page), and on no other film: the
// characters made in the Workshop, those that can be cast first, each other one with why it can't; then who in this film
// it is, what the press does, and once it is done what comes next. Of a film in a universe, that one's characters stand there
// and all others behind one closed line, with the same button. What can be cast, and the casting itself, is the
// server's word (server/workshop/cast.ts); the press works like the Workshop's own buttons.
import Link from 'next/link';
import { useEffect, useRef, useState } from 'react';
import type { FilmState } from '@/server/types';
import type { Castables, CastAsk, CastDone, CastModel, CastPerson } from '@/server/workshop/cast';
import { almaFetch } from '@/components/data/almaOutbox';
import { bringIntoView, LostLine, modelFileUrl, Question, useFresh } from '@/components/workshop/common';
import { PlayButton } from '@/components/media/Sound';
import { Btn } from '@/components/shell/atoms';
import { IconCheck, IconChevronDown } from '@/components/shell/icons';
import { Reveal } from '@/components/shell/Reveal';
import { cn } from '@/lib/utils';
import { castOffer, inFilm } from './offer';
import { CastGlyph } from './parts';

/** 1 m, 0.6 m, 1.55 m */
const metres = (m: number): string => `${Math.round(m * 100) / 100} m`;
/** Someone the film does not have yet: a choice of its own and never an id, since Alma may give that id to somebody meanwhile. */
const NEW = 'new';
const PART: Record<string, string> = { proportions: 'proportions', rig: 'bones', face: 'face' };
/** "Its proportions follow an older version of this film's style" */
const olderWords = (o: NonNullable<CastModel['older']>): string => `${o.parts.length ? `Its ${o.parts.map((p) => PART[p] ?? p).join(' and ')} ${o.parts.length === 1 && o.parts[0] === 'face' ? 'follows' : 'follow'}` : 'It follows'} ${o.newer ? 'a newer' : 'an older'} version of this film’s style`;
/** Puts the keyboard on something that came in the place of what was pressed. */
const here = (el: HTMLElement | null) => { bringIntoView(el, true); };
/** Whether the film says elsewhere (its brief) that this person has no lines. */
const silentIn = (s: FilmState, cid: string): boolean => !!s.characters.find((c) => c.id === cid)?.silent;
const sameName = (a: string, b: string): boolean => a.trim().toLowerCase() === b.trim().toLowerCase();
/** The person a character is most likely for: one with its name, else the first who has no 3D character yet; else someone new. */
const firstGuess = (m: CastModel, people: CastPerson[]): string | undefined => (people.find((p) => !p.now && sameName(p.name, m.name)) ?? people.find((p) => !p.now))?.cid;

/** One choice of who it is, as a pressed chip. */
function Who({ on, disabled, onClick, children }: { on: boolean; disabled: boolean; onClick: () => void; children: React.ReactNode }) {
  return (
    <button type="button" role="radio" aria-checked={on} disabled={disabled} onClick={onClick}
      className={cn('inline-flex min-h-8 cursor-pointer items-center gap-1.5 rounded-lg border px-3 py-1 text-left text-[13px] font-medium transition-colors duration-150 disabled:cursor-not-allowed max-[760px]:min-h-11', on ? 'border-ink bg-raised text-ink' : 'border-edge text-sub hover:text-ink')}>
      {children}
    </button>
  );
}

/** What the press will do, in the order it matters. */
function Effects({ m, universe, who, name, takes, silent }: { m: CastModel; /** the film's, when this character is behind its closed line */ universe?: string; who?: CastPerson; name: string; /** the takes this person is in */ takes: number; silent: boolean }) {
  const lines: React.ReactNode[] = [
    who?.now && <><b className="font-medium text-warn">{who.name} has a 3D character already</b>{who.now.name ? `, ${who.now.name}${who.now.v ? ` v${who.now.v}` : ''}` : ''}. {m.name} takes its place. The earlier one is kept in the film’s folder.{takes > 0 && ` ${takes === 1 ? `The take with ${who.name} stays as it is, and shows` : `The ${takes} takes with ${who.name} stay as they are, and show`} the earlier one: make a scene again if it should match.`}</>,
    m.outside && universe && <>{m.name} is not in {universe}. Casting it here does not put it there.</>,
    m.older && <><b className="font-medium text-warn">{olderWords(m.older)}</b>, so it may look a little different beside the others.</>,
    silent ? undefined : who?.voice === 'own' ? <>{who.name} keeps the voice this film chose.</> : 'name' in m.voice ? <>Its voice, {m.voice.name}, comes along.{who?.voice && who.now?.id !== m.id && ` ${who.name}’s lines recorded so far are in the earlier voice, and are recorded again in the new one.`}</> : who?.voice ? <>{m.voice.why} {who.name} keeps the voice they have now.</> : <>{m.voice.why} This film then makes voices for {name} to choose from, in its Voices step.</>,
    <>The film gets a copy of its own. The character in the Workshop stays as it is, and later changes there do not change this film.</>,
  ];
  return <ul className="m-0 flex list-none flex-col gap-1.5 p-0 text-[12.5px] leading-normal text-sub">{lines.filter(Boolean).map((l, i) => <li key={i} className="grid grid-cols-[10px_minmax(0,1fr)] gap-1.5"><span aria-hidden="true">·</span><span>{l}</span></li>)}</ul>;
}

function Row({ m, as, open, busy, onOpen, children }: { m: CastModel; /** who it is in this film already */ as: string[]; open: boolean; busy: boolean; onOpen: () => void; children?: React.ReactNode }) {
  const facts = [m.style, m.v && `v${m.v}`, m.height && `${metres(m.height)} tall`, as.length && `in this film as ${as.join(' and ')}`].filter(Boolean).join(' · ');
  return (
    <li data-castable={m.id} data-cannot={m.cannot ? '' : undefined} className="border-t border-line px-3.5 py-3 first:border-t-0">
      <div className="grid grid-cols-[56px_minmax(0,1fr)_auto] items-center gap-x-3.5 gap-y-2 max-[760px]:grid-cols-[48px_minmax(0,1fr)]">
        <span className={cn('relative block aspect-square w-full overflow-hidden rounded-[8px] border border-edge bg-tile', m.cannot && 'opacity-50')}>
          {/* eslint-disable-next-line @next/next/no-img-element -- the Workshop's own file route */}
          {m.picture && <img src={modelFileUrl(m.id, m.picture, 160, m.files)} alt={`${m.name}, from the front`} loading="lazy" className="absolute inset-0 size-full object-cover" />}
        </span>
        <span className="flex min-w-0 flex-col gap-0.5">
          <span className="text-[14px] font-medium leading-snug [overflow-wrap:anywhere]">{m.name}</span>
          <span className="text-[12.5px] leading-snug text-sub">{facts}</span>
          {m.cannot ? <span data-why="" className="text-[12.5px] leading-snug text-ink-3">{m.cannot}</span> : (
            <span className="flex min-w-0 items-center gap-1.5 text-[12.5px] leading-snug text-sub">
              {'name' in m.voice ? <>{m.voice.play && <PlayButton path={m.voice.play} label={`${m.name}’s voice, ${m.voice.name}`} className="size-6 max-[760px]:size-11" />}<span className="min-w-0 [overflow-wrap:anywhere]">Voice: {m.voice.name}{m.voice.words ? `, ${m.voice.words}` : ''}</span></> : m.voice.there ? 'Its voice can’t be used' : 'No voice yet'}
            </span>
          )}
        </span>
        <span className="flex flex-none justify-end max-[760px]:col-span-2 max-[760px]:justify-stretch">
          {m.cannot ? m.mend && <Link href={`/workshop/${m.id}`} className="inline-flex h-8 items-center rounded-lg border border-edge px-3 text-[13px] font-medium text-ink-3 no-underline transition-colors hover:bg-raised hover:text-ink max-[760px]:h-11 max-[760px]:flex-1 max-[760px]:justify-center">Open in the Workshop</Link>
            : !open && <Btn data-ask={`cast-${m.id}`} aria-label={`Cast ${m.name}`} disabled={busy} onClick={onOpen} className="max-[760px]:h-11 max-[760px]:flex-1 max-[760px]:justify-center">Cast</Btn>}
        </span>
      </div>
      {children}
    </li>
  );
}

/** What went wrong with a press, and the tool's own words on it. */
interface Failed { words: string; details?: string }
function Problem({ p }: { p: Failed }) {
  return (
    <div ref={here} tabIndex={-1} role="alert" data-cast-failed="" className="flex min-w-0 flex-col gap-1.5 text-[13px] leading-normal text-bad outline-none [overflow-wrap:anywhere]">
      <span>{p.words.replace(/([^.!?])$/, '$1.')}</span>
      {p.details && <details className="text-[12.5px] text-sub"><summary className="w-fit cursor-pointer">Details</summary><span className="font-mono text-[12px]">{p.details}</span></details>}
    </div>
  );
}
/** The two answers under a choice: on a phone as wide as the row, tall enough to touch, their words on more lines if need be. */
const BUTTONS = 'min-w-0 max-[760px]:flex-[1_1_100%] max-[760px]:[&>button]:h-auto max-[760px]:[&>button]:min-h-11 max-[760px]:[&>button]:min-w-0 max-[760px]:[&>button]:flex-1 max-[760px]:[&>button]:justify-center max-[760px]:[&>button]:whitespace-normal';

/** Who it is, what the press does, and the press. */
function Choose({ s, m, data, busy, error, ask, onCast, onNo }: { s: FilmState; m: CastModel; data: Castables; busy: boolean; error?: Failed; ask?: CastAsk; onCast: (who: { cid: string; added?: true }, name: string, over?: number, heightWas?: number) => void; onNo: () => void }) {
  const [pick, setPick] = useState(() => firstGuess(m, data.people) ?? NEW);
  const who = data.people.find((p) => p.cid === pick);
  const gone = pick !== NEW && !who;                     // the person chosen left the film meanwhile: choose again
  const name = who?.name ?? m.name;
  const already = who?.now?.id === m.id && who.now.v === m.v;
  // the takes of the scenes that name this person (or a look of theirs)
  const takes = who ? s.scenes.filter((x) => x.names?.some((n) => n.replace(/^(C\d+)[a-z]$/, '$1') === who.cid)).reduce((n, x) => n + x.takes.length, 0) : 0;
  const box = useRef<HTMLDivElement>(null);
  useEffect(() => { bringIntoView(box.current); box.current?.querySelector<HTMLElement>('[role="radio"][aria-checked="true"]')?.focus({ preventScroll: true }); }, []);
  const go = (heightWas?: number) => onCast(who ? { cid: who.cid } : { cid: data.free, added: true }, name, who?.now?.version, heightWas);
  // Escape is "Not now", but while Blender is at work (the height question has its own)
  const escape = (e: React.KeyboardEvent) => { if (e.key === 'Escape' && !busy) { e.stopPropagation(); onNo(); } };
  return (
    <div ref={box} data-choose={m.id} onKeyDown={escape} className="mt-3 flex flex-col gap-3 rounded-lg border border-line bg-well px-3.5 py-3">
      <div role="radiogroup" aria-label={`Who is ${m.name} in this film?`} className="flex flex-col gap-2">
        <span className="text-[13px] font-medium">Who is it in this film?</span>
        <span className="flex flex-wrap gap-2">
          {data.people.map((p) => <Who key={p.cid} on={p.cid === pick} disabled={busy || !!ask} onClick={() => setPick(p.cid)}>{p.name}{p.now && <span className="font-normal text-sub">has one already</span>}</Who>)}
          <Who on={pick === NEW} disabled={busy || !!ask} onClick={() => setPick(NEW)}>Someone new{data.people.length ? '' : `, ${m.name}`}</Who>
        </span>
      </div>
      {already ? <p className="m-0 text-[12.5px] leading-normal text-sub">{name} is this character already, in this version. There is nothing to do.</p> : <Effects m={m} universe={inFilm(data, m.id) ? undefined : data.universe?.name} who={who} name={name} takes={takes} silent={!!who && (!!who.silent || silentIn(s, who.cid))} />}
      {error && <Problem p={error} />}
      {busy ? (
        <p ref={here} tabIndex={-1} role="status" data-casting="" className="m-0 flex items-center gap-2 text-[13px] leading-normal outline-none"><CastGlyph m="run" />Casting {m.name}. Blender makes the film’s own copy, usually in a few seconds. You can leave this page.</p>
      ) : ask ? (
        <Question label={`Change the height of ${name}?`} back={`cast-${m.id}`} onNo={onNo} data-height="" className="text-[13px]">
          <span className="min-w-0 flex-[1_1_260px] leading-normal"><b className="font-medium">This film was planned with {name} at {metres(ask.was)}, and {m.name} is {metres(ask.is)} tall.</b> <span className="text-sub">Boards already drawn at the old height no longer fit: they are drawn again, which costs nothing.</span></span>
          <span className={cn('flex flex-none flex-wrap gap-2', BUTTONS)}><Btn ghost data-no="" onClick={onNo}>Not now</Btn><Btn primary onClick={() => go(ask.was)}>Use {metres(ask.is)} and cast</Btn></span>
        </Question>
      ) : (
        <span className={cn('flex flex-wrap justify-end gap-2', BUTTONS)}>
          <Btn ghost onClick={onNo}>Not now</Btn>
          <Btn primary data-cast-go="" disabled={already || gone} onClick={() => go()} aria-label={who?.now ? `Replace ${name}’s character with ${m.name}` : `Cast ${m.name}${who ? ` as ${name}` : ''}`}>{who?.now ? 'Replace' : 'Cast'}{m.older && ' all the same'}</Btn>
        </span>
      )}
    </div>
  );
}

/** What was done, and what comes next. */
function Done({ d, silent, base, onClose }: { d: CastDone; silent: boolean; base: string; onClose: () => void }) {
  const as = sameName(d.name, d.model) ? d.model : `${d.model} is ${d.name} now`;
  return (
    <div ref={here} tabIndex={-1} role="status" data-cast-done={d.cid} className="flex items-start gap-2.5 rounded-[10px] outline-none border border-ok/50 px-4 py-3 text-[13px] leading-normal duration-200 animate-in fade-in-0 motion-reduce:animate-none">
      <IconCheck size={14} className="mt-[3px] flex-none text-ok" />
      <span className="min-w-0 flex-1">
        <b className="font-medium">{sameName(d.name, d.model) ? `${as} is in the film` : as}, {metres(d.height)} tall{!silent && d.voice === 'came' && d.voiceName ? `, with its voice, ${d.voiceName}` : ''}.</b>{' '}
        <span className="text-sub">
          {silent ? 'Next come the scenes.' : d.voice === 'came' ? `Next, ${d.name}’s lines are recorded in that voice, once the script is ready.`
            : d.voice === 'kept' ? `${d.name} keeps the voice they had. Next come the scenes.`
              : <>Next, choose a voice for {d.name}: Alma makes a few to hear, in the <Link href={`${base}?open=voices`} className="text-ink underline underline-offset-2">Voices step</Link>.</>}
          {' '}{d.untold ? `Alma did not get the message about it (${d.untold}): tell her in the chat.` : 'Alma knows, and goes on from here.'}
        </span>
      </span>
      <Btn ghost onClick={onClose} className="-my-1">Close</Btn>
    </div>
  );
}

export function FromWorkshop({ s, base }: { s: FilmState; base: string }) {
  const { data, error, lost, again } = useFresh<Castables>(`/api/films/${encodeURIComponent(s.film.slug)}/castables`);
  const [open, setOpen] = useState(false);
  const [all, setAll] = useState(false);
  const [chosen, setChosen] = useState<string>();
  const [busy, setBusy] = useState(false);
  const [failed, setFailed] = useState<Failed>();
  const [ask, setAsk] = useState<CastAsk>();
  const [done, setDone] = useState<CastDone>();
  const latest = useRef(data);
  useEffect(() => { latest.current = data; }, [data]);
  const [before, setBefore] = useState<Castables>();
  const choose = (id?: string) => { setChosen(id); setFailed(undefined); setAsk(undefined); };
  // the choice closed: the keyboard goes back to the button that opened it
  const no = () => { const id = chosen; choose(); requestAnimationFrame(() => document.querySelector<HTMLElement>(`[data-ask="cast-${id}"]`)?.focus({ preventScroll: true })); };
  const cast = async (m: CastModel, who: { cid: string; added?: true }, name: string, over?: number, heightWas?: number) => {
    setBusy(true); setFailed(undefined); setAsk(undefined); setDone(undefined);
    try {
      const r = await almaFetch(s.film.slug, `/api/workshop/${encodeURIComponent(m.id)}/cast`, {
        method: 'POST', headers: { 'content-type': 'application/json' },
        body: JSON.stringify({ film: s.film.slug, ...who, name, v: m.v, files: m.files, ...(over ? { over } : {}), ...(m.older ? { madeIn: m.older.made } : {}), ...(heightWas ? { heightWas } : {}) }),
      });
      const j = (await r.json().catch(() => ({}))) as { done?: CastDone; ask?: CastAsk; error?: string; details?: string };
      if (j.ask) setAsk(j.ask);
      else if (j.done) { setDone(j.done); setChosen(undefined); setOpen(false); }
      else setFailed({ words: j.error ?? `It did not work (${r.status}). The film is as it was.`, details: j.details });
    } catch {
      setFailed({ words: 'The app’s server did not answer. Look at the characters below in a moment: the cast is done whole, or not at all.' });
    }
    setBusy(false);
    // the last answer was read while this cast was at work, and says so: it is not read again as somebody else's
    setBefore(latest.current);
    again();
  };
  const can = data?.models.filter((m) => !m.cannot) ?? [];
  const { ready, notReady, others, line: offered } = data ? castOffer(data) : { ready: [], notReady: [], others: [], line: '' };
  const universe = data?.universe?.name;
  const elsewhere = !busy && !lost && (data !== before ? data?.busy : undefined);
  // the character chosen may be out of the list by the time its refusal is read: then the words stand above it
  const loose = failed && !can.some((m) => m.id === chosen) ? { ...failed, words: failed.words.replace(/^Not cast\./, `${data?.models.find((m) => m.id === chosen)?.name ?? 'The character'} was not cast.`) } : undefined;
  const line = !data ? error ?? 'Looking into the Workshop…'
    : elsewhere ? `${elsewhere.name} is being cast into this film right now.`
      : data.blocked ?? offered;
  const rows = (ms: CastModel[]) => ms.map((m) => (
    <Row key={m.id} m={m} as={data?.people.filter((p) => p.now?.id === m.id).map((p) => p.name) ?? []} open={chosen === m.id} busy={busy || !!elsewhere || !!data?.blocked} onOpen={() => choose(m.id)}>
      {chosen === m.id && !m.cannot && data && <Choose s={s} m={m} data={data} busy={busy} error={failed} ask={ask} onNo={no} onCast={(...a) => void cast(m, ...a)} />}
    </Row>
  ));
  return (
    <section data-from-workshop="" aria-label="Cast from the Workshop" className="flex min-w-0 flex-col gap-2.5">
      {done && <Done d={done} silent={!!done.silent || silentIn(s, done.cid)} base={base} onClose={() => setDone(undefined)} />}
      {data?.note && <p role="status" data-cast-note="" className="m-0 rounded-[10px] border border-warn/50 px-4 py-3 text-[13px] leading-normal">{data.note}</p>}
      <LostLine lost={lost} />
      {loose && <div className="rounded-[10px] border border-bad/50 px-4 py-3"><Problem p={loose} /></div>}
      <div className="flex min-w-0 flex-col rounded-[10px] border border-edge bg-panel">
        <div className="flex flex-wrap items-center gap-x-4 gap-y-2.5 px-3.5 py-3">
          <span className="flex min-w-0 flex-[1_1_280px] flex-col gap-0.5">
            <span className="text-[14px] font-medium">3D characters from the Workshop</span>
            <span role="status" className={cn('flex items-center gap-1.5 text-[12.5px] leading-normal text-sub', (data?.blocked || (!data && error)) && 'text-warn')}>{elsewhere && <CastGlyph m="run" />}<span>{line}</span></span>
          </span>
          <Btn primary={!open && ready.length > 0 && (!data?.people.length || data.people.some((p) => !p.now))} aria-expanded={open} data-open-castables="" disabled={!data || (busy && open)} onClick={() => { setOpen((x) => !x); setAll(false); choose(); }} className="max-[760px]:h-11 max-[760px]:flex-[1_1_100%] max-[760px]:justify-center">
            {open ? 'Close' : 'Cast from the Workshop'}<IconChevronDown size={13} className={cn('transition-transform duration-200', open && 'rotate-180')} />
          </Btn>
        </div>
        <Reveal open={open}>
          <div className="border-t border-line">
            {ready.length > 0 && <ul aria-label="Characters that can be cast" className="m-0 flex list-none flex-col p-0">{rows(ready)}</ul>}
            {notReady.length > 0 && (
              <div data-cannot-list="" className={cn(ready.length > 0 && 'border-t border-line')}>
                <h3 className="m-0 px-3.5 pt-3 text-[12px] font-medium text-sub">Can’t be cast in this film</h3>
                <ul aria-label="Characters that can’t be cast in this film" className="m-0 flex list-none flex-col p-0">{rows(notReady)}</ul>
              </div>
            )}
            {others.length > 0 && (
              <div data-outside={others.length} className={cn(others.length < (data?.models.length ?? 0) && 'border-t border-line')}>
                <button type="button" aria-expanded={all} disabled={busy} onClick={() => { setAll((x) => !x); if (others.some((m) => m.id === chosen)) choose(); }}
                  className="flex min-h-11 w-full cursor-pointer items-center gap-1.5 border-0 bg-transparent px-3.5 py-2 text-left text-[13px] font-medium text-sub transition-colors hover:text-ink disabled:cursor-not-allowed">
                  <IconChevronDown size={13} className={cn('flex-none transition-transform duration-200', all ? 'rotate-0' : '-rotate-90')} /><span className="min-w-0 [overflow-wrap:anywhere]">Not in {universe} · {others.length}</span>
                </button>
                <Reveal open={all}><ul aria-label={`Characters that are not in ${universe}`} className="m-0 flex list-none flex-col border-t border-line p-0">{rows(others)}</ul></Reveal>
              </div>
            )}
            <p className="m-0 border-t border-line px-3.5 py-3 text-[12.5px] leading-normal text-sub">{data && !data.models.length ? 'Make one first: ' : 'Another character is made in '}<Link href="/workshop" className="text-ink underline underline-offset-2">{data && !data.models.length ? 'open the Workshop' : 'the Workshop'}</Link>{data && !data.models.length ? ', and approve a version you like.' : ', and shows here once you approve a version.'}</p>
          </div>
        </Reveal>
      </div>
    </section>
  );
}
