'use client';
// One person opened: where they stand ("8 of 10
// done", the stage they are at, in one line), what they share across the film (face and voice), then their looks in
// film order, each with the scenes it is used from, its clothing, its sheet, its element and its state. A pick about
// them is the SAME card as in "Waiting for you", shown in place (inside the look it is about) and tagged "Also in
// Waiting for you": answering it here answers it there, one tap picks, it is never asked twice. One object opened:
// its picture and its place, the inside and the outside side by side, its replaced pictures in a fold.
import Link from 'next/link';
import { useState } from 'react';
import type { CharacterRef, FilmState } from '@/server/types';
import type { CastLook, CastMember, CastTile } from '@/components/lib/castKinds';
import { needs } from '@/components/lib/derive';
import { asksId, lookOfWait, scenesWords, standWords, voiceDoneLine } from '@/components/lib/castKinds';
import type { WaitItem } from '@/components/flow/waitList';
import { fmtDate, repoPath } from '@/components/lib/format';
import { propBrief } from '@/components/lib/derive';
import { Media } from '@/components/media/Media';
import { PlayButton } from '@/components/media/Sound';
import { AskCard } from '@/components/feed/Feed';
import { GoCard, PickCard } from '@/components/flow/GatePage';
import { IconChevronDown, IconChevronRight } from '@/components/shell/icons';
import { Reveal } from '@/components/shell/Reveal';
import { useIsPhone } from '@/components/shell/useIsPhone';
import { cn } from '@/lib/utils';
import { pickedVoice } from '@/components/characters/Cards';
import { Avatar, CastGlyph, SceneChip, Tag, type ToRepo } from './parts';

type Chip = (id: string, label: string) => void;
type Prefill = (t: string, id: string, label: string) => void;

const ALSO = <span data-also className="inline-flex h-[22px] flex-none items-center whitespace-nowrap rounded-full border border-warn/50 px-2 text-[11.5px] text-warn">Also in Waiting for you</span>;

/** The card in place: exactly the card "Waiting for you" draws for it, with the tag. */
export function InPlace({ s, it, base, onChip, onPrefill, from }: { s: FilmState; it: WaitItem; base: string; onChip: Chip; onPrefill: Prefill; from: string }) {
  const toRepo = (rel: string) => repoPath(s.film.folder, s.film.repo, rel);
  if (it.card) return <AskCard film={s.film.slug} card={it.card} toRepo={toRepo} from={from} where={ALSO} />;
  const g = it.gate;
  if (!g) return null;
  return (
    <div className="flex min-w-0 flex-col gap-1.5">
      <div className="flex justify-end">{ALSO}</div>
      {g.kind === 'go' ? <GoCard p={g} base={base} onChip={onChip} /> : <PickCard p={g} onChip={onChip} onPrefill={onPrefill} from={from} voices={it.voiceIds} />}
    </div>
  );
}

/** The segmented bar of where a member stands: one segment per part, green done, amber waiting. */
function Bar({ m }: { m: CastMember }) {
  const waiting = m.state === 'now' ? 1 : 0;
  return (
    <span aria-hidden="true" className="flex w-[138px] gap-[3px] max-[760px]:w-full">
      {Array.from({ length: m.of }, (_, i) => (
        <span key={i} className={cn('h-[3px] flex-1 rounded-full transition-colors duration-300', i < m.done ? 'bg-ok' : i < m.done + waiting ? 'bg-warn' : 'bg-edge')} />
      ))}
    </span>
  );
}

const TILE_WORD: Record<string, string> = { clothing: 'Clothing', sheet: 'Sheet', look: 'Group picture' };
/** A tile's name in full, from its own label: "Image element" for a silent one's or a group's, "Video element" for a
 *  speaking one's (the Next line said "the video element" for people who never get one). */
export const tileName = (t: CastTile): string =>
  t.key === 'element' ? (t.label === 'Image el.' ? 'Image element' : 'Video element') : t.key === 'sheet' && t.label === 'Group picture' ? 'Group picture' : TILE_WORD[t.key] ?? t.label;

/** A look's (or the person's own) three made things side by side: clothing, sheet, element, with their words. */
function MadeColumns({ tiles, toRepo, words }: { tiles: CastTile[]; toRepo: ToRepo; words: (t: CastTile) => string }) {
  return (
    <div className="grid grid-cols-3 gap-3 max-[760px]:grid-cols-2">
      {tiles.map((t) => (
        <div key={t.key} className="flex min-w-0 flex-col gap-1.5">
          <span className="flex items-center gap-1.5 text-[12.5px] font-medium text-ink"><CastGlyph m={t.mark} />{tileName(t)}</span>
          {t.path && t.media !== 'none' && t.media !== 'audio'
            ? <Media path={toRepo(t.path)} w={640} t={0.5} play={t.media === 'video'} fit="cover" alt={t.label} className="aspect-[16/7.4] w-full rounded-[8px] border border-edge bg-black" />
            : <span className={cn('box-border flex aspect-[16/7.4] w-full items-center justify-center rounded-[8px] border border-dashed px-4 text-center text-[12px] text-mute', t.mark === 'now' ? 'border-warn/40' : 'border-edge-strong')}>{t.mark === 'none' ? 'Not needed' : 'Not made yet'}</span>}
          <span className={cn('text-[12px] leading-snug', t.mark === 'now' ? 'text-warn' : 'text-sub')}>{words(t)}</span>
        </div>
      ))}
    </div>
  );
}

const tileWords = (t: CastTile): string => {
  if (t.words) return t.words;
  if (t.mark === 'now') return t.key === 'sheet' ? 'Made · waiting for your yes' : 'Waiting for you';
  if (t.mark === 'run') return 'Being made';
  if (t.mark === 'todo') return t.key === 'element' ? 'To make, after the sheet' : 'To make';
  if (t.mark === 'none') return 'Not needed';
  if (t.key === 'element') return t.label === 'Image el.' ? 'Registered as an image element' : 'Made';
  return t.key === 'sheet' ? 'Approved' : 'Your pick';
};

const LOOK_WORD: Record<CastLook['state'], string> = { picked: 'Picked', waiting: 'Waiting for your pick', making: 'Being made', todo: 'To make' };

function LookCard({ l, toRepo, asks }: { l: CastLook; toRepo: ToRepo; asks: React.ReactNode[] }) {
  const wait = l.state === 'waiting' || asks.length > 0;
  // on the phone a picked look folds to its one line, with its small picture; a tap opens it (sliding)
  const phone = useIsPhone();
  const fold = l.state === 'picked' && !asks.length;
  const [open, setOpen] = useState(false);
  const [touched, setTouched] = useState(false);
  const pic = l.tiles.find((t) => t.key === 'sheet' && t.path) ?? l.tiles.find((t) => t.path && t.media === 'image');
  const toggle = fold && phone ? () => { setTouched(true); setOpen((x) => !x); } : undefined;
  return (
    <article data-look-card={l.id} className={cn('flex min-w-0 flex-col overflow-hidden rounded-[10px] border bg-panel transition-colors duration-200', wait ? 'border-warn/50' : 'border-edge')}>
      <div role={toggle ? 'button' : undefined} tabIndex={toggle ? 0 : undefined} aria-expanded={toggle ? open : undefined}
        aria-label={toggle ? `${open ? 'Fold' : 'Open'} ${l.name}` : undefined} data-look-toggle={fold || undefined}
        onClick={toggle} onKeyDown={toggle ? (e) => { if (e.key === 'Enter' || e.key === ' ') { e.preventDefault(); toggle(); } } : undefined}
        className={cn('flex min-w-0 items-start justify-between gap-3 px-4 pb-1 pt-3.5', fold && 'max-[760px]:min-h-11 max-[760px]:cursor-pointer max-[760px]:items-center max-[760px]:pb-3.5')}>
        {fold && (pic?.path
          ? <Media path={toRepo(pic.path)} w={160} alt={`${l.name}, ${pic.label.toLowerCase()}`} missingLabel="" className="aspect-square w-10 flex-none rounded-[6px] border border-edge min-[761px]:hidden" />
          : <span aria-hidden="true" className="box-border aspect-square w-10 flex-none rounded-[6px] border border-dashed border-edge-strong min-[761px]:hidden" />)}
        <span className="flex min-w-0 flex-1 flex-col gap-1.5">
          <span className="text-[14px] font-medium text-ink">{l.name}{l.toMake && <span className="font-normal text-sub"> · named in the scenes, not made yet</span>}</span>
          {l.scenes.length > 0 && <span className="flex flex-wrap gap-1">{l.scenes.map((x) => <SceneChip key={x} id={x} />)}</span>}
        </span>
        <span className={cn('inline-flex flex-none items-center gap-1.5 pt-0.5 text-[12.5px]', wait ? 'text-warn' : l.state === 'picked' ? 'text-ink-3' : 'text-sub')}>
          <CastGlyph m={wait ? 'now' : l.state === 'picked' ? 'done' : l.state === 'making' ? 'run' : 'todo'} />{wait ? 'Waiting for your pick' : LOOK_WORD[l.state]}
          {fold && <IconChevronDown size={13} aria-hidden="true" className={cn('text-sub transition-transform duration-200 min-[761px]:hidden', open && 'rotate-180')} />}
        </span>
      </div>
      {asks.length > 0 && <div id={asksId(l.id)} className="flex scroll-mt-4 flex-col gap-2.5 border-b border-t border-warn/20 bg-warn/[0.03] px-4 py-3.5">{asks}</div>}
      {/* folded on the phone until it is tapped (hidden by the stylesheet before the first tap, so nothing moves while
          the page loads); from then on it slides open and shut */}
      <div className={cn(fold && !touched && 'max-[760px]:hidden')}>
        <Reveal open={!fold || !phone || open}>
          <div className="px-4 pb-4 pt-3">
            <MadeColumns tiles={l.tiles} toRepo={toRepo} words={tileWords} />
          </div>
        </Reveal>
      </div>
    </article>
  );
}

/** Whose: "her", "his", "their" is not recorded; the name is. */
const owner = (name: string) => (/s$/i.test(name) ? `${name}'` : `${name}'s`);

function facePicked(c?: CharacterRef): string {
  if (!c) return '';
  if (c.model) return c.model.id ? `From the Workshop${c.model.v ? ` · v${c.model.v}` : ''}` : 'Made for this film';
  if (c.reused) return c.reusedFrom ? `From the library · made for ${c.reusedFrom.title}` : 'From the library';
  // no face round and no face file: the face was made inside the sheet (a silent one made from the clothing)
  if (!c.face?.rounds.length && !c.picks?.face && c.sheet?.path) return 'Made with the sheet';
  const p = c.face?.pick;
  const rounds = c.face?.rounds.length ?? 0;
  return [p ? `Picked${p.date ? ` ${fmtDate(p.date)}` : ''}` : c.face?.rounds.length ? 'Not picked yet' : 'Picked', rounds > 1 ? `from ${rounds} rounds` : ''].filter(Boolean).join(' · ');
}

export function PersonView({ s, m, base, toRepo, onChip, onPrefill, rounds }: {
  s: FilmState; m: CastMember; base: string; toRepo: ToRepo; onChip: Chip; onPrefill: Prefill;
  /** The rounds and the picking as the character page always had them (CharacterView), in a fold. */
  rounds: React.ReactNode;
}) {
  const c = m.ref;
  const face = m.tiles.find((t) => t.key === 'face');
  const voice = m.tiles.find((t) => t.key === 'voice');
  const from = `${owner(m.name)} page`;
  const lookOf = (it: WaitItem) => lookOfWait(m, it);
  const loose = m.waiting.filter((it) => !lookOf(it));
  const card = (it: WaitItem) => <InPlace key={it.key} s={s} it={it} base={base} onChip={onChip} onPrefill={onPrefill} from={from} />;
  const kindWord = m.group ? 'Group of extras' : m.kind === 'speaking' ? 'Speaking character' : 'Non-speaking character';
  const where = m.scenes.length ? (m.kind === 'speaking' ? `speaks in ${scenesWords(m.scenes)}` : `in ${scenesWords(m.scenes)}`) : '';
  const firstWait = m.waiting[0];
  const nextTile = [...m.tiles, ...m.looks.flatMap((l) => l.tiles)].find((t) => t.mark === 'run' || t.mark === 'todo');
  const now = firstWait ? `Now: ${firstWait.title}` : m.state === 'done' ? 'Every part made' : nextTile ? `Next: the ${tileName(nextTile).toLowerCase()}` : '';
  const v = c ? pickedVoice(c) : undefined;
  const own: CastTile[] = m.looks.length ? [] : m.tiles.filter((t) => t.key === 'clothing' || t.key === 'sheet' || t.key === 'element');
  // a speaking person with looks: their own video element (the one the scenes are given, counted on the bar) is shown
  // beside the face and the voice, so every part counted is on the page
  const shared = m.looks.length && m.kind === 'speaking' ? m.tiles.find((t) => t.key === 'element') : undefined;
  return (
    <div data-person={m.id} className="flex min-w-0 flex-col gap-6">
      <div className="flex min-w-0 items-center gap-4 max-[760px]:flex-wrap">
        <Avatar m={m} toRepo={toRepo} size={72} />
        <div className="flex min-w-0 flex-1 flex-col gap-1">
          <h1 className="m-0 flex flex-wrap items-center gap-2 text-[22px] font-semibold tracking-[-0.02em]">{m.name}{m.reused && <Tag>From the library</Tag>}</h1>
          <span className="text-[13px] leading-normal text-sub">{[kindWord, c?.role && !/^silent$/i.test(c.role) ? c.role : '', where].filter(Boolean).join(' · ')}</span>
        </div>
        <div className="flex flex-none flex-col items-end gap-1.5 text-right max-[760px]:w-full max-[760px]:items-start max-[760px]:text-left">
          <span className={cn('inline-flex items-center gap-1.5 text-[13px]', m.state === 'now' ? 'text-warn' : m.state === 'done' ? 'text-ink-3' : 'text-sub')}>
            <CastGlyph m={m.state === 'done' ? 'done' : m.state === 'now' ? 'now' : m.state === 'run' ? 'run' : 'todo'} />{standWords(m)}
          </span>
          <Bar m={m} />
          {now && <span className="max-w-[300px] text-[12.5px] leading-snug text-sub max-[760px]:max-w-none">{now}</span>}
        </div>
      </div>

      {loose.length > 0 && <section id={asksId()} aria-label="Waiting for you here" className="flex scroll-mt-4 flex-col gap-2.5">{loose.map(card)}</section>}

      {!m.group && (
        <section aria-label="The same in every scene" className="flex min-w-0 flex-col gap-2.5">
          <h2 className="m-0 flex flex-wrap items-baseline gap-x-2 text-[14px] font-semibold">The same in every scene<span className="text-[12.5px] font-normal text-sub">{shared ? 'the face, the voice and the video element' : m.kind === 'speaking' ? `the ${c?.model ? '3D character' : 'face'} and the voice` : c?.model ? 'the 3D character' : 'the face'}</span></h2>
          <div className={cn('grid gap-3 max-[760px]:grid-cols-2 max-[760px]:gap-2', shared ? 'grid-cols-3' : 'grid-cols-2')}>
            {face && (
              <div className="flex min-w-0 items-center gap-3 rounded-[10px] border border-edge bg-panel p-3 max-[760px]:p-2.5">
                {face.path ? <Media path={toRepo(face.path)} w={320} alt={`${m.name}, face`} className="aspect-square w-16 flex-none rounded-[6px] border border-edge max-[760px]:w-11" />
                  : <span className="box-border aspect-square w-16 flex-none rounded-[6px] border border-dashed border-edge-strong max-[760px]:w-11" />}
                <span className="flex min-w-0 flex-col gap-0.5">
                  <span className="inline-flex items-center gap-1.5 text-[13px] font-medium"><CastGlyph m={face.mark} />{face.label}</span>
                  <span className="text-[12px] leading-snug text-sub">{facePicked(c)}</span>
                </span>
              </div>
            )}
            {voice && voice.mark !== 'none' && (
              <div className="flex min-w-0 items-center gap-3 rounded-[10px] border border-edge bg-panel p-3 max-[760px]:p-2.5">
                {voice.path ? <PlayButton path={toRepo(voice.path)!} label={`${owner(m.name)} voice`} className="size-16 flex-none rounded-[6px] max-[760px]:size-11" />
                  : <span className="box-border size-16 flex-none rounded-[6px] border border-dashed border-edge-strong max-[760px]:size-11" />}
                <span className="flex min-w-0 flex-col gap-0.5">
                  <span className="inline-flex items-center gap-1.5 text-[13px] font-medium"><CastGlyph m={voice.mark} />Voice</span>
                  <span className="line-clamp-2 text-[12px] leading-snug text-sub">{voice.mark === 'done' ? voiceDoneLine(c, v?.note) : voice.mark === 'now' ? 'Waiting for your pick' : c?.model ? 'Not made yet' : 'After the face'}</span>
                </span>
              </div>
            )}
            {shared && (
              <div data-shared-element className="flex min-w-0 items-center gap-3 rounded-[10px] border border-edge bg-panel p-3 max-[760px]:col-span-2 max-[760px]:p-2.5">
                {shared.path && shared.media !== 'none' && shared.media !== 'audio'
                  ? <Media path={toRepo(shared.path)} w={320} t={0.5} fit="cover" alt={`${owner(m.name)} ${tileName(shared).toLowerCase()}`} className="aspect-square w-16 flex-none rounded-[6px] border border-edge bg-black max-[760px]:w-11" />
                  : <span className="box-border aspect-square w-16 flex-none rounded-[6px] border border-dashed border-edge-strong max-[760px]:w-11" />}
                <span className="flex min-w-0 flex-col gap-0.5">
                  <span className="inline-flex items-center gap-1.5 text-[13px] font-medium"><CastGlyph m={shared.mark} />{tileName(shared)}</span>
                  <span className="text-[12px] leading-snug text-sub">{shared.mark === 'done' ? (c?.reused ? 'From the library' : 'Made · the scenes are given it') : tileWords(shared)}</span>
                </span>
              </div>
            )}
          </div>
        </section>
      )}

      {m.looks.length > 0 ? (
        <section aria-label="Looks, in film order" className="flex min-w-0 flex-col gap-2.5">
          <h2 className="m-0 flex flex-wrap items-baseline gap-x-2 text-[14px] font-semibold">{m.group ? 'Its looks' : 'Looks'}, in film order<span className="text-[12.5px] font-normal text-sub">{m.looks.length} looks · each with its own picture and the element its scenes are given</span></h2>
          {m.looks.map((l) => <LookCard key={l.id} l={l} toRepo={toRepo} asks={m.waiting.filter((it) => lookOf(it) === l).map(card)} />)}
        </section>
      ) : own.length > 0 && (
        <section aria-label="What is made" className="flex min-w-0 flex-col gap-2.5">
          <h2 className="m-0 flex items-baseline gap-2 text-[14px] font-semibold">{m.group ? 'The group' : 'One look'}<span className="text-[12.5px] font-normal text-sub">the same in every scene{m.scenes.length ? ` · ${scenesWords(m.scenes)}` : ''}</span></h2>
          <div className="rounded-[10px] border border-edge bg-panel p-4"><MadeColumns tiles={own} toRepo={toRepo} words={tileWords} /></div>
        </section>
      )}

      {!(c?.model && !needs(c, 'voice')) && <details className="group rounded-[10px] border border-edge">
        <summary className="flex h-11 cursor-pointer list-none items-center gap-2 px-4 text-[13px] [&::-webkit-details-marker]:hidden">
          <IconChevronRight size={13} className="text-sub transition-transform duration-200 group-open:rotate-90" />
          <span className="whitespace-nowrap font-medium">Every round</span><span className="truncate text-sub max-[760px]:hidden">the rounds and picks behind each part</span>
        </summary>
        <div className="border-t border-line px-4 py-4 duration-200 animate-in fade-in-0">{rounds}</div>
      </details>}
    </div>
  );
}

export function ObjectView({ s, m, base, toRepo, onChip, onPrefill }: { s: FilmState; m: CastMember; base: string; toRepo: ToRepo; onChip: Chip; onPrefill: Prefill }) {
  const p = m.prop!;
  const place = m.place;
  const what = propBrief(s.brief?.markdown, p.id);
  const pictures = (p.rounds ?? []).reduce((n, r) => n + r.candidates.filter((c) => c.path).length, 0);
  const pic = m.tiles[0];
  const from = `${owner(m.name)} page`;
  return (
    <div data-object={m.id} className="flex min-w-0 flex-col gap-6">
      <div className="flex min-w-0 items-center gap-4 max-[760px]:flex-wrap">
        {m.avatar ? <Media path={toRepo(m.avatar)} w={320} alt={m.name} className="aspect-[88/72] w-[88px] flex-none rounded-[8px] border border-edge" />
          : <span className="box-border aspect-[88/72] w-[88px] flex-none rounded-[8px] border border-dashed border-edge-strong" />}
        <div className="flex min-w-0 flex-1 flex-col gap-1">
          <h1 className="m-0 text-[22px] font-semibold tracking-[-0.02em]">{m.name}</h1>
          <span className="text-[13px] leading-normal text-sub">{['Object', m.notUsed ? 'not used: no scene file names it any more' : m.scenes.length ? `in ${scenesWords(m.scenes)}` : '', place ? 'seen from inside and from outside' : ''].filter(Boolean).join(' · ')}</span>
          {what && <span className="text-[12.5px] leading-normal text-ink-3">{what}</span>}
        </div>
        <span className={cn('inline-flex flex-none items-center gap-1.5 text-[13px]', m.state === 'now' ? 'text-warn' : m.state === 'done' ? 'text-ink-3' : 'text-sub')}>
          <CastGlyph m={m.state === 'done' ? 'done' : m.state === 'now' ? 'now' : m.notUsed ? 'none' : 'todo'} />{standWords(m)}
        </span>
      </div>

      {m.waiting.length > 0 && <section id="asks" className="flex scroll-mt-4 flex-col gap-2.5">{m.waiting.map((it) => <InPlace key={it.key} s={s} it={it} base={base} onChip={onChip} onPrefill={onPrefill} from={from} />)}</section>}

      <section aria-label="Its picture and its place" className="flex min-w-0 flex-col gap-2.5">
        <h2 className="m-0 text-[14px] font-semibold">{place ? 'Its picture and its place' : 'Its picture'}</h2>
        <div className={cn('grid gap-3', place ? 'grid-cols-2 max-[760px]:grid-cols-1' : 'grid-cols-2 max-[760px]:grid-cols-1')}>
          <div className="flex min-w-0 items-center gap-3 rounded-[10px] border border-edge bg-panel p-3">
            {p.path ? <Media path={toRepo(p.path)} w={320} alt={m.name} className="aspect-[3/2] w-24 flex-none rounded-[6px] border border-edge" /> : <span className="box-border aspect-[3/2] w-24 flex-none rounded-[6px] border border-dashed border-edge-strong" />}
            <span className="flex min-w-0 flex-col gap-0.5">
              <span className="inline-flex items-center gap-1.5 text-[13px] font-medium"><CastGlyph m={pic.mark} />Picture</span>
              <span className="text-[12px] leading-snug text-sub">{p.path ? (pictures > 1 ? `Picked from ${pictures} pictures` : 'Made') : pic.mark === 'now' ? 'Waiting for your pick' : 'Not made yet'}</span>
            </span>
          </div>
          {place && (
            <Link href={`${base}?open=loc&at=${encodeURIComponent(place.id)}`} data-object-place={place.id}
              className="flex min-w-0 items-center gap-3 rounded-[10px] border border-edge bg-panel p-3 text-ink no-underline transition-colors duration-200 hover:bg-raised">
              {place.path ? <Media path={toRepo(place.path)} w={320} alt={place.name} className="aspect-[3/2] w-24 flex-none rounded-[6px] border border-edge" /> : <span className="box-border aspect-[3/2] w-24 flex-none rounded-[6px] border border-dashed border-edge-strong" />}
              <span className="flex min-w-0 flex-1 flex-col gap-0.5">
                <span className="text-[13px] font-medium">Inside, as a place</span>
                <span className="text-[12px] leading-snug text-sub">{place.id} {place.name}{place.views ? ` · ${place.views} views` : ''}</span>
              </span>
              <span className="inline-flex flex-none items-center gap-1 text-[12.5px] text-ink-3">Open the place<IconChevronRight size={12} /></span>
            </Link>
          )}
        </div>
      </section>

      {place && (p.path || place.path) && (
        <section aria-label="Inside and outside, side by side" className="flex min-w-0 flex-col gap-2.5">
          <h2 className="m-0 flex flex-wrap items-baseline gap-x-2 text-[14px] font-semibold">Inside and outside, side by side<span className="text-[12.5px] font-normal text-sub">what can be seen from both sides must match</span></h2>
          <div className="grid grid-cols-2 gap-3 rounded-[10px] border border-edge bg-panel p-3 max-[760px]:grid-cols-1">
            {[{ k: 'Inside', path: place.path, words: `${place.id} ${place.name}` }, { k: 'Outside', path: p.path, words: `${p.id} · its picture` }].map((x) => (
              <div key={x.k} className="flex min-w-0 flex-col gap-1.5">
                <span className="relative block overflow-hidden rounded-[8px] border border-edge bg-black">
                  {x.path ? <Media path={toRepo(x.path)} w={960} alt={`${m.name}, ${x.k.toLowerCase()}`} className="aspect-[16/8.6] w-full" /> : <span className="block aspect-[16/8.6] w-full" />}
                  <span className="absolute left-2 top-2 rounded-[4px] bg-black/75 px-1.5 py-0.5 text-[11px] text-ink">{x.k}</span>
                </span>
                <span className="text-[12.5px] font-medium text-ink">From {x.k.toLowerCase()}</span>
                <span className="text-[12px] text-sub">{x.words}</span>
              </div>
            ))}
          </div>
        </section>
      )}

      {m.earlier && m.earlier.length > 0 && (
        <details className="group rounded-[10px] border border-edge">
          <summary className="flex h-11 cursor-pointer list-none items-center gap-2 px-4 text-[13px] [&::-webkit-details-marker]:hidden">
            <IconChevronDown size={13} className="-rotate-90 text-sub transition-transform duration-200 group-open:rotate-0" />
            <span className="font-medium">{m.earlier.length} earlier {m.earlier.length === 1 ? 'picture' : 'pictures'}</span><span className="text-sub">not picked</span>
          </summary>
          <div className="grid grid-cols-6 gap-2 border-t border-line p-3 duration-200 animate-in fade-in-0 max-[760px]:grid-cols-3">
            {m.earlier.map((e) => <Media key={e} path={toRepo(e)} w={320} alt="an earlier picture" className="aspect-[3/2] w-full rounded-[6px] border border-edge opacity-80" />)}
          </div>
        </details>
      )}
    </div>
  );
}
