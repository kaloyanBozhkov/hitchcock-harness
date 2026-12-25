'use client';
// The people steps' page (boards 4 and 6): one card per person, the same cards for every people step on the
// flow (Faces, Clothing, Sheet, Voices, Character elements), with that step's part to the fore: its picture, and its
// line in bold in the card's list. The people are the Cast view's (castKinds castByKind): a person's
// looks sit inside their card, side by side, never as characters of their own; the marks are the Cast view's; the count
// is the stage's on the board's stages line. A face is shown whole, in a box of the portrait's own shape; a group
// picture whole on black. A press opens the person.
import Link from 'next/link';
import { useEffect, useState } from 'react';
import type { CharacterRef, FilmState } from '@/server/types';
import type { Flow } from '@/components/lib/flow';
import type { FlowKey } from '@/components/lib/derive';
import { clothingDone, faceDone, needs, needsNewElement, speaks, voiceDone, type Part } from '@/components/lib/derive';
import { castKey, worst, type CastByKind, type CastLook, type CastMark, type CastMember, type CastTile } from '@/components/lib/castKinds';
import { CastGlyph, MARK_WORD as CAST_WORD } from '@/components/cast/parts';
import { fmtDate, repoPath } from '@/components/lib/format';
import { Media, mediaUrl } from '@/components/media/Media';
import { PlayButton, PlayLine } from '@/components/media/Sound';
import { IconCheck } from '@/components/shell/icons';
import { cn } from '@/lib/utils';
import { wordsOnly } from '@/lib/notPath';
import { refData } from '@/components/lib/refPick';
import type { InlineRef } from '@/lib/refs';

export type CastPart = 'faces' | 'clothing' | 'sheet' | 'voices' | 'elements';
export const CAST_PARTS: CastPart[] = ['faces', 'clothing', 'sheet', 'voices', 'elements'];
export const PART_NAME: Record<CastPart, string> = { faces: 'Faces', clothing: 'Clothing', sheet: 'Sheet', voices: 'Voices', elements: 'Character elements' };

type Mark = 'done' | 'draft' | 'none' | 'todo';
export interface CastLine { key: CastPart; label: string; mark: Mark }

/** A character's five parts, each done, not yet, or not needed (a group has no face of its own, no lines no voice). */
export function castLines(c: CharacterRef): CastLine[] {
  const talks = speaks(c);
  return [
    { key: 'faces', label: 'Face', mark: !needs(c, 'face') ? 'none' : faceDone(c) ? 'done' : 'todo' },
    { key: 'clothing', label: 'Clothing', mark: !needs(c, 'clothing') ? 'none' : clothingDone(c) || (c.extra && c.sheet?.approved) ? 'done' : 'todo' },
    { key: 'sheet', label: 'Sheet', mark: !needs(c, 'sheet') ? 'none' : c.sheet?.approved ? 'done' : 'todo' },
    { key: 'voices', label: 'Voice', mark: !talks ? 'none' : voiceDone(c) ? 'done' : 'todo' },
    { key: 'elements', label: 'Video element', mark: !needs(c, 'element') ? 'none' : c.element?.state === 'final' ? 'done' : c.element?.state === 'draft' ? 'draft' : 'todo' },
  ];
}

/** A character as a reference for the message's words: its id and name, and its picked face. */
export function characterRefOf(s: FilmState, c: CharacterRef): InlineRef {
  const f = facePath(c);
  const face = f ? repoPath(s.film.folder, s.film.repo, f) : undefined;
  return { kind: 'character', label: `${c.id} · ${c.name}`, character: c.id, title: c.name, ...(face ? { file: face } : {}) };
}

/** The picked face's file: the candidate the pick names, else the pick file itself (a character from the library). */
export function facePath(c: CharacterRef): string | undefined {
  const id = c.face?.pick?.candidateId;
  return (id ? c.face?.rounds.flatMap((r) => r.candidates).find((k) => k.id === id)?.path : undefined) ?? c.picks?.face;
}
export function wardrobePath(c: CharacterRef): string | undefined {
  const id = c.wardrobe?.pick?.candidateId;
  // the pick carries only the look's name, and a later round reuses the names: the newest round's look of that name
  return (id ? [...(c.wardrobe?.rounds ?? [])].reverse().flatMap((r) => r.candidates).find((k) => k.id === id)?.path : undefined) ?? c.picks?.wardrobe;
}
/** The picked voice option, with its words. */
export function pickedVoice(c: CharacterRef) {
  const id = c.voice?.pick?.candidateId;
  return id ? c.voice?.rounds.flatMap((r) => r.candidates).find((k) => k.id === id) : undefined;
}

/** "picked 11 Nov", "from the library", "made with the sheet": the line on a person's face (a group has none). */
function faceCaption(c: CharacterRef): string {
  if (c.model) return c.model.id ? 'from the Workshop' : 'made for this film';
  if (c.reused) return 'from the library';
  const p = c.face?.pick;
  if (!p) {
    if (faceDone(c)) return !c.face?.rounds.length && !c.picks?.face && c.sheet?.path ? 'made with the sheet' : 'picked';
    const last = c.face?.rounds[c.face.rounds.length - 1];
    const landed = last?.candidates.filter((k) => k.path).length ?? 0;
    return last ? `round ${last.id.replace(/^r(\d+).*$/, '$1')} · ${landed} to pick from` : 'no faces yet';
  }
  const r = c.face?.rounds.find((x) => x.candidates.some((k) => k.id === p.candidateId));
  const day = p.date ?? r?.date;
  return `picked${day ? ` ${fmtDate(day)}` : ''}`;
}

export function MarkGlyph({ mark }: { mark: Mark }) {
  if (mark === 'done') return <IconCheck size={11} className="flex-none text-ok" />;
  if (mark === 'none') return <span aria-hidden="true" className="flex w-[11px] flex-none justify-center text-mute">–</span>;
  if (mark === 'draft') return <span aria-hidden="true" className="flex size-[11px] flex-none items-center justify-center"><span className="size-[6px] rounded-full bg-warn" /></span>;
  return <span aria-hidden="true" className="flex size-[11px] flex-none items-center justify-center"><span className="size-[7px] rounded-full border border-dashed border-mute" /></span>;
}

/** A still picture shown whole: its box takes the picture's own shape once it is known (4:5 until then). */
export function WholePicture({ path, alt, className, children, missingLabel = '' }: { path?: string; alt: string; className?: string; children?: React.ReactNode; /** the box's words while there is no picture */ missingLabel?: string }) {
  const [ratio, setRatio] = useState<{ path?: string; r: number }>();
  useEffect(() => {
    if (!path) return;
    let live = true;
    const img = new Image();
    img.onload = () => { if (live && img.naturalWidth && img.naturalHeight) setRatio({ path, r: img.naturalWidth / img.naturalHeight }); };
    img.src = mediaUrl(path, { w: 640 });
    return () => { live = false; };
  }, [path]);
  const r = ratio && ratio.path === path ? ratio.r : undefined;
  return (
    <span data-whole data-ratio={r ? r.toFixed(3) : undefined} className={cn('relative block w-full overflow-hidden bg-black transition-[aspect-ratio] duration-200', className)} style={{ aspectRatio: r ?? 0.8 }}>
      <Media path={path} w={640} fit="contain" alt={alt} missingLabel={missingLabel} className="absolute inset-0 size-full bg-black" />
      {children}
    </span>
  );
}

function Caption({ children, className }: { children: React.ReactNode; className?: string }) {
  // cut with an ellipsis on a narrow card: the whole words on hover (QC round two)
  return <span title={typeof children === 'string' ? children : undefined} className={cn(className, "absolute bottom-1.5 left-1.5 z-[1] max-w-[calc(100%-12px)] truncate rounded-[4px] bg-black/75 px-1.5 py-0.5 text-[11px] text-ink-3")}>{children}</span>;
}

/** The people the step pages show: the speaking ones, then the non-speaking ones (silent people, then the groups),
 *  one card per person with their looks inside, exactly the Cast view's members (castKinds castByKind). */
const peopleOf = (cast: CastByKind): CastMember[] => [...cast.groups.speaking.members, ...cast.groups.silent.members];

/** Whether the step counts this person, as its pill on the stages line does: Faces, Clothing and Sheets every person
 *  but the groups (a group's picture stands for its clothing and its sheet), Voices the speaking ones not brought from
 *  the library, Character elements the new video elements only . */
export function countedIn(m: CastMember, part: CastPart): boolean {
  if (part === 'faces' || part === 'clothing' || part === 'sheet') return !m.group;
  if (part === 'voices') return m.kind === 'speaking' && !m.reused;
  return m.kind === 'speaking' && (!m.ref || needsNewElement(m.ref));
}

/** The tile of a person's row each step is about. */
const STEP_TILE: Record<CastPart, CastTile['key']> = { faces: 'face', clothing: 'clothing', sheet: 'sheet', voices: 'voice', elements: 'element' };
const LINE_LABEL: Partial<Record<CastTile['key'], string>> = { face: 'Face', clothing: 'Clothing', sheet: 'Sheet', voice: 'Voice' };

/** A person's lines under their name, with the Cast view's marks: Face, Clothing, Sheet, Voice and the element (a
 *  person's own; a look's parts show on the look, in the card's picture). */
function linesOf(m: CastMember): { key: CastTile['key']; label: string; mark: CastMark }[] {
  const out: { key: CastTile['key']; label: string; mark: CastMark }[] = [];
  for (const k of m.ref?.model ? ['face', 'voice'] as CastTile['key'][] : ['face', 'clothing', 'sheet', 'voice', 'element'] as CastTile['key'][]) {
    const t = m.tiles.find((x) => x.key === k);
    if (!t && k === 'sheet' && m.group) {
      const ls = m.tiles.filter((x) => x.key === 'look');
      if (ls.length) out.push({ key: 'sheet', label: ls.length > 1 ? 'Group pictures' : 'Group picture', mark: worst(ls.map((x) => x.mark)) });
      continue;
    }
    if (!t) { if (k === 'face' || k === 'voice') out.push({ key: k, label: LINE_LABEL[k]!, mark: 'none' }); continue; }
    const label = k === 'element' ? (t.label === 'Image el.' ? 'Image element' : 'Video element') : (k === 'sheet' && t.label === 'Group picture') || (k === 'face' && m.ref?.model) ? t.label : LINE_LABEL[k]!;
    out.push({ key: k, label, mark: t.mark });
  }
  return out;
}

/** A tile's mark in a card's caption: "approved", "made · waiting for your yes", "being made", "not made yet". */
function markCaption(t: CastTile | undefined, done: string, todo: string): string {
  if (!t) return todo;
  if (t.words && t.mark === 'done') return t.words.charAt(0).toLowerCase() + t.words.slice(1);
  return t.mark === 'done' ? done : t.mark === 'now' ? (t.key === 'sheet' ? 'made · waiting for your yes' : 'waiting for your pick') : t.mark === 'run' ? 'being made' : t.mark === 'none' ? 'not needed' : todo;
}

/** A person's looks side by side inside their card: each look's picture for the step (its clothing, its sheet, its own
 *  video element), its name and its mark. A look never carries the person's face, voice or shared element. */
function LookStrip({ m, k, toRepo }: { m: CastMember; k: CastTile['key']; toRepo: (rel?: string) => string | undefined }) {
  const looks = m.looks.map((l) => ({ l, t: l.tiles.find((t) => t.key === k) })).filter((x): x is { l: CastLook; t: CastTile } => !!x.t);
  const wide = k === 'sheet' || k === 'element';
  return (
    <span data-look-strip className={cn('grid gap-1.5 bg-black p-1.5', wide ? 'grid-cols-[repeat(auto-fill,minmax(92px,1fr))]' : 'grid-cols-[repeat(auto-fill,minmax(54px,1fr))]')}>
      {looks.map(({ l, t }) => (
        <span key={l.id} data-look-tile={l.id} data-mark={t.mark} title={`${l.name}: ${CAST_WORD[t.mark]}`} className="flex min-w-0 flex-col gap-1">
          <span className={cn('relative block w-full overflow-hidden rounded-[5px] border transition-colors duration-200', wide ? 'aspect-[16/9]' : 'aspect-[4/5]', t.mark === 'now' ? 'border-warn/60' : 'border-edge')}>
            {t.path && t.media !== 'none' && t.media !== 'audio'
              ? <Media path={toRepo(t.path)} w={320} t={0.5} fit={wide ? 'contain' : 'cover'} alt={`${m.name}, ${l.name}`} missingLabel="" className="absolute inset-0 size-full bg-black" />
              : <span aria-hidden="true" className="absolute inset-0 rounded-[5px] border border-dashed border-edge-strong" />}
          </span>
          <span className={cn('flex min-w-0 items-center gap-1 text-[11px]', t.mark === 'now' ? 'text-warn' : 'text-ink-3')}><CastGlyph m={t.mark} className="scale-90" /><span className="truncate">{l.name}</span></span>
        </span>
      ))}
    </span>
  );
}

/** The card's picture for the part in front, from the person's row in the Cast view (castKinds): the same paths and
 *  marks, so a step page never says "not made yet" where the Cast view says done. */
function Picture({ s, m, part, line }: { s: FilmState; m: CastMember; part: CastPart; line?: string }) {
  const toRepo = (rel?: string) => (rel ? repoPath(s.film.folder, s.film.repo, rel) : undefined);
  const c = m.ref;
  const tile = (k: CastTile['key']) => m.tiles.find((t) => t.key === k);
  const groupPicture = (caption: string) => (
    <span data-group-picture className="relative block aspect-[4/5] w-full bg-black">
      <Media path={toRepo(m.avatar)} w={640} fit="contain" alt={`${m.name}, a group picture`} missingLabel={m.avatar ? undefined : 'not made yet'} className="absolute inset-0 size-full bg-black" />
      <Caption>{caption}</Caption>
    </span>
  );
  // a 3D character is the face, the clothing and what the scenes show: its picture, and what this step has to do with it
  if (c?.model && part !== 'voices') {
    return (
      <WholePicture path={toRepo(c.model.picture)} alt={`${m.name}, the 3D character`}>
        <Caption>{part === 'faces' ? faceCaption(c) : part === 'clothing' ? 'on the 3D character' : part === 'sheet' ? 'no sheet needed' : 'no video element needed'}</Caption>
      </WholePicture>
    );
  }
  if (part === 'faces') {
    if (m.group) return groupPicture('a group picture · no face of its own');
    const f = tile('face');
    return <WholePicture path={toRepo(f?.path)} alt={`${m.name}, face`}><Caption>{c ? faceCaption(c) : 'no faces yet'}</Caption></WholePicture>;
  }
  if (part === 'clothing') {
    if (m.group) return groupPicture('dressed in the group picture');
    if (m.looks.length) return <LookStrip m={m} k="clothing" toRepo={toRepo} />;
    const t = tile('clothing');
    const p = t?.path ?? tile('face')?.path;
    return (
      <WholePicture path={toRepo(p)} alt={`${m.name}, clothing`} missingLabel={p ? '' : 'not made yet'}>
        {p && <Caption>{markCaption(t, c?.wardrobe?.pick ? `picked${c.wardrobe.pick.date ? ` ${fmtDate(c.wardrobe.pick.date)}` : ''}` : 'done', c && faceDone(c) ? 'not picked yet' : 'after the face')}</Caption>}
      </WholePicture>
    );
  }
  if (part === 'sheet') {
    if (m.looks.length) return <LookStrip m={m} k="sheet" toRepo={toRepo} />;
    const t = tile('sheet');
    return (
      <span className="relative block aspect-[16/9] w-full bg-black">
        <Media path={toRepo(t?.path)} w={640} fit="contain" alt={`${m.name} ${m.group ? 'group picture' : 'sheet'}`} missingLabel={t?.path ? undefined : 'no sheet yet'} className="absolute inset-0 size-full bg-black" />
        {/* with no picture the box's own words say it ("no sheet yet"): no caption over them */}
        {(t?.path || (t && t.mark !== 'todo')) && <Caption>{markCaption(t, 'approved', 'not made yet')}</Caption>}
      </span>
    );
  }
  if (part === 'elements') {
    const el = tile('element');
    // a person filed only as looks (no record of their own) has a video element per look: those, side by side
    if (c && castKey(c).look && m.looks.some((l) => l.tiles.some((t) => t.key === 'element' && t.label === 'Video el.'))) return <LookStrip m={m} k="element" toRepo={toRepo} />;
    // one line per character saying what it has; only a video element shows a player
    if (m.kind !== 'speaking') return <span key={line} data-element-line className="line-in flex aspect-[16/9] w-full items-center px-3 text-[12px] text-sub">{line ?? (m.group ? 'Image element only · a group of extras, no video element needed' : 'Image element only · no lines, no video element needed')}</span>;
    return (
      <span className="relative block aspect-[16/9] w-full bg-black">
        <Media path={toRepo(el?.path)} w={640} t={0.5} play fit="contain" alt={`${m.name} video element`} missingLabel={el?.path ? undefined : line ? '' : 'not made yet'} className="absolute inset-0 size-full bg-black" />
        {line && <Caption key={line} className="line-in">{line}</Caption>}
      </span>
    );
  }
  // voices: the picked voice, to play, with its words
  if (m.kind !== 'speaking' || !c) return <span className="flex h-[88px] items-center px-3 text-[12px] text-sub">No lines</span>;
  const v = pickedVoice(c);
  // the line the video element speaks, else the picked option (as the character's page plays it)
  const file = c.voice?.elementLine?.path ?? v?.path;
  const secs = c.voice?.elementLine?.path ? c.voice.elementLine.seconds : v?.seconds;
  return (
    <span className="flex h-[88px] flex-col justify-center gap-1.5 px-3">
      {file ? (
        <span className="flex items-center gap-2">
          <PlayButton path={toRepo(file)!} label={`${m.name}'s voice`} className="size-7" />
          <PlayLine path={toRepo(file)!} idle seconds={secs} className="min-w-0 flex-1" />
        </span>
      ) : <span className="text-[12px] text-sub">{c.voice?.own ? 'no line recorded yet' : c.voice?.rounds.length ? 'not picked yet' : 'no voices made yet'}</span>}
      <span className="line-clamp-2 text-[12px] leading-snug text-ink-3">{c.voice?.own ? 'own recording' : wordsOnly(v?.note) && v!.note !== c.voice?.rounds.find((r) => r.candidates.includes(v!))?.id ? v!.note : c.reused && c.voice?.pick?.candidateId === 'preview' ? `brought from ${c.reusedFrom?.title ?? 'the library'}` : v ? `option ${v.id}` : c.voice?.pick ? `option ${c.voice.pick.candidateId.replace(/^option-/, '')}` : c.voice?.elementLine ? (c.reused ? 'brought with the character' : 'the element line') : ''}</span>
    </span>
  );
}

/** The step's count, the same as its pill on the stages line ("Sheets 8 of 8" opens "8 of 8 done"), and the people it
 *  shows but does not count: "8 of 8 done, 2 group pictures". */
export function stepWords(cast: CastByKind, part: CastPart): string {
  const st = cast.stages.find((x) => x.key === part);
  const people = peopleOf(cast);
  const many = (n: number, one: string, more: string) => `${n} ${n === 1 ? one : more}`;
  const head = st ? `${st.done} of ${st.of} ${part === 'sheet' || part === 'elements' ? 'done' : 'picked'}` : '';
  const groups = people.filter((m) => m.group).length;
  const quiet = people.filter((m) => m.kind === 'silent').length;
  const lib = people.filter((m) => m.kind === 'speaking' && !m.ref?.model && !countedIn(m, part)).length;
  const none = part === 'elements' ? people.filter((m) => m.kind === 'speaking' && m.ref?.model).length : 0;
  const more = part === 'faces' ? (groups ? many(groups, 'group shown by its group picture', 'groups shown by their group pictures') : '')
    : part === 'clothing' ? (groups ? many(groups, 'group dressed in its group picture', 'groups dressed in their group pictures') : '')
    : part === 'sheet' ? (groups ? many(groups, 'group picture', 'group pictures') : '')
    : part === 'voices' ? [quiet ? `${quiet} ${quiet === 1 ? 'has' : 'have'} no lines` : '', lib ? `${lib} from the library` : ''].filter(Boolean).join(', ')
    : [lib ? `${lib} from the library` : '', none ? `${none} ${none === 1 ? 'needs' : 'need'} none` : ''].filter(Boolean).join(', ');
  return [head, more].filter(Boolean).join(', ');
}

/** The line beside the chips: "8 of 8 done, 2 group pictures · press a card to open the character". */
export function castLine(cast: CastByKind, part: CastPart): string {
  if (!peopleOf(cast).length) return 'No characters in cast/ yet.';
  return `${stepWords(cast, part)} · press a card to open the character`;
}

const BOX_PART: [FlowKey, CastPart][] = [['faces', 'faces'], ['clothing', 'clothing'], ['sheet', 'sheet'], ['voices', 'voices'], ['elements', 'elements']];
/** The people steps' lines in the cards' own words once the step is done (the stages' counts); while it is not, the
 *  step keeps the flow's own words (a round, a pick). */
export function castBoxLines(cast: CastByKind, flow: Flow): Partial<Record<FlowKey, string>> {
  if (!peopleOf(cast).length) return {};
  const out: Partial<Record<FlowKey, string>> = {};
  for (const [k, part] of BOX_PART) {
    const n = flow.nodes[k];
    if (n.state !== 'done' || n.aims.length) continue;
    out[k] = stepWords(cast, part);
  }
  return out;
}

export function CharacterCards({ s, cast, part, base, onChip, parts }: { s: FilmState; cast: CastByKind; part: CastPart; base: string; onChip?: (id: string, label: string, ref?: string) => void; /** the step's rows, for their lines (Character elements) */ parts?: Part[] }) {
  const people = peopleOf(cast);
  if (!people.length) return <p className="m-0 text-[13px] text-sub">No characters in cast/ yet.</p>;
  // the people the step counts first, then the ones it shows and does not count (the groups, the silent ones at Voices)
  const shown = [...people.filter((m) => countedIn(m, part)), ...people.filter((m) => !countedIn(m, part))];
  const wide = part === 'sheet' || part === 'elements' || part === 'voices';
  return (
    <div data-cast-cards={part} className={cn('grid gap-2.5', wide ? 'grid-cols-[repeat(auto-fill,minmax(220px,1fr))]' : 'grid-cols-[repeat(auto-fill,minmax(132px,1fr))]')}>
      {shown.map((m) => {
        const counted = countedIn(m, part);
        const line = parts?.find((p) => p.id === m.id || m.ids.includes(p.id))?.line;
        return (
          <article key={m.id} data-cast-card={m.id} data-counted={counted ? '' : undefined} data-looks={m.looks.length || undefined}
            {...(m.ref ? refData(characterRefOf(s, { ...m.ref, name: m.name })) : {})}
            className="flex min-w-0 flex-col overflow-hidden rounded-[10px] border border-edge bg-panel duration-200 animate-in fade-in-0">
            <Picture s={s} m={m} part={part} line={line} />
            <Link href={`${base}/character/${encodeURIComponent(m.id)}?from=${part}`} onClick={() => onChip?.(`char:${m.id}`, `${m.id} · ${m.name}`)} aria-label={`Open ${m.name}`}
              className="flex min-w-0 flex-1 flex-col gap-1 border-t border-line px-2.5 pb-2.5 pt-2 text-ink no-underline transition-colors duration-150 hover:bg-raised/60">
              <span className="truncate text-[13px] font-medium">{m.name}{m.looks.length > 1 && <span className="font-normal text-sub"> · {m.looks.length} looks</span>}</span>
              <span className="flex flex-wrap gap-x-2.5 gap-y-0.5">
                {linesOf(m).map((l) => (
                  <span key={l.key} data-cast-line={l.key} data-mark={l.mark} title={`${l.label}: ${CAST_WORD[l.mark]}`}
                    className={cn('inline-flex items-center gap-1 whitespace-nowrap text-[11.5px]', l.key === STEP_TILE[part] ? 'font-medium text-ink' : l.mark === 'now' ? 'text-warn' : 'text-sub')}>
                    <CastGlyph m={l.mark} />{l.label}
                  </span>
                ))}
              </span>
            </Link>
          </article>
        );
      })}
    </div>
  );
}
