// The cast by kind: speaking characters, non-speaking ones
// (silent people and groups of extras) and objects (the props), one entry per person or object, a character's changed
// looks (C01a, C01b: "one character in two forms keeps its number with a letter") under ONE person, and the stages line
// (Faces, Clothing, Sheets, Voices, Elements, Props) under the three boxes. Pure: read from the film's state and its
// flow, so the board's boxes, the Cast tab and a person's or an object's page count the same things the same way, and
// the stages count exactly what each step page lists (lib/flow.ts parts: a look is counted inside the stages it belongs
// to, as those steps already list it). Nothing here is invented: a look's scenes come from the scene files that name
// its ID (SceneRef.names), an object's place from a location folder of the same name, an object's earlier pictures from
// its rounds; what the files do not record is left out.
import type { CharacterRef, FilmState, LocationRef, PropRef } from '@/server/types';
import type { Flow } from './flow';
import { clothingDone, faceDone, locationSettled, speaks, voiceDone, type FlowKey, type Part, type PartState } from './derive';
import { waitItemsOf, type WaitItem } from '@/components/flow/waitList';
import { fmtDate } from '@/components/lib/format';
import { wordsOnly } from '@/lib/notPath';
import { WORKSHOP_VOICES } from '@/lib/workshop';

/** The board's marks: done, yours to look at, being made, not yet; and not needed (a dash). */
export type CastMark = 'done' | 'now' | 'run' | 'todo' | 'none';
export type CastKind = 'speaking' | 'silent' | 'object';
export const KINDS: CastKind[] = ['speaking', 'silent', 'object'];
export const KIND_TITLE: Record<CastKind, string> = { speaking: 'Speaking characters', silent: 'Non-speaking characters', object: 'Objects' };

/** One small picture on a row, with its label and mark. `path` is relative to the film folder. */
export interface CastTile {
  key: 'face' | 'clothing' | 'sheet' | 'voice' | 'element' | 'picture' | 'inside' | 'look';
  label: string;
  mark: CastMark;
  path?: string;
  media: 'image' | 'video' | 'audio' | 'none';
  /** How many there are when more than one: "2" (looks), "1+1" (one made, one to make). */
  badge?: string;
  /** Its own words on a person's page when the usual ones would claim what no file records ("Approved" for a group
   *  picture nobody said yes to): "Made", "In the group picture", "Brought from the library". */
  words?: string;
}

export type LookState = 'picked' | 'waiting' | 'making' | 'todo';
export interface CastLook {
  id: string;                 // "C01a"
  name: string;               // "Night 1": the look's own words, the person's name taken off
  scenes: string[];           // the scenes whose files name the look's ID, in film order
  tiles: CastTile[];
  state: LookState;
  /** Named in a scene file, with no folder of its own yet: a look to make. */
  toMake?: boolean;
  ref?: CharacterRef;
}

export interface CastMember {
  id: string;                 // "C01", "C06" (a group), "P05"
  name: string;
  kind: CastKind;
  group?: boolean;            // a group of extras
  reused?: boolean;
  reusedFrom?: string;        // the film it came from
  avatar?: string;            // the face, the group picture or the object's picture
  scenes: string[];
  tiles: CastTile[];
  looks: CastLook[];
  done: number;
  of: number;
  state: 'done' | 'now' | 'run' | 'todo' | 'unused';
  /** The things of "Waiting for you" about this person or object (its ID or a look's). */
  waiting: WaitItem[];
  /** Every ID that is this member: its own, its looks', the character records behind it. */
  ids: string[];
  ref?: CharacterRef;         // the person's own record (C01), else its first look's
  prop?: PropRef;
  /** An object with a place of the same name (the rowing boat, L04): the inside, with its views. */
  place?: { id: string; name: string; path?: string; views: number; settled: boolean };
  /** An object's pictures not picked (its rounds), for the fold of replaced pictures. */
  earlier?: string[];
  /** An object no scene file names any more: listed greyed, not counted. */
  notUsed?: boolean;
}

export interface CastGroup { kind: CastKind; title: string; members: CastMember[]; done: number; of: number; waiting: number }
export interface CastStage { key: FlowKey | 'props'; label: string; done: number; of: number; mark: CastMark }
export interface CastByKind {
  groups: Record<CastKind, CastGroup>;
  stages: CastStage[];
  /** Anyone or anything listed yet (the cast is listed at the script lock). */
  listed: boolean;
  /** Every member, in the tab's order. */
  all: CastMember[];
}

const RANK: Record<CastMark, number> = { now: 4, run: 3, todo: 2, done: 1, none: 0 };
/** The marks of several things as one: anything waiting for you first, then being made, then not yet. */
export const worst = (marks: CastMark[]): CastMark => marks.reduce<CastMark>((a, b) => (RANK[b] > RANK[a] ? b : a), 'none');
const fromPart = (p?: PartState): CastMark | undefined => (p === 'done' ? 'done' : p === 'ready' ? 'now' : p === 'running' || p === 'queued' ? 'run' : p === 'waiting' ? 'todo' : undefined);
const isMark = (m: CastMark) => m !== 'none';

/** "C01b" → C01 and its look b; a group "C06a-C06a" → C06 and look a; "C04-C04" → C04; "C06-C07" stays itself. */
export function castKey(c: Pick<CharacterRef, 'id' | 'extra'>): { base: string; look?: string } {
  const one = /^(C\d+)([a-z])$/.exec(c.id);
  if (one) return { base: one[1], look: one[2] };
  const g = /^(C\d+)([a-z]?)(?:-\1\2)+$/.exec(c.id);
  if (g) return { base: g[1], look: g[2] || undefined };
  return { base: c.id };
}

/** "S1, S2, S3"; four or more in a row read "S1 to S5". */
export function scenesWords(ids: string[]): string {
  if (ids.length < 4) return ids.join(', ');
  return `${ids[0]} to ${ids[ids.length - 1]}`;
}

/** The picked face's file (the candidate the pick names, else the pick file); the clothing's. Same as Cards.tsx. */
function facePathOf(c?: CharacterRef): string | undefined {
  if (!c) return undefined;
  const id = c.face?.pick?.candidateId;
  return (id ? c.face?.rounds.flatMap((r) => r.candidates).find((k) => k.id === id)?.path : undefined) ?? c.picks?.face;
}
/** The picked voice's recording, to hear a character that has no element line (a Blender film's). */
const pickedVoiceFile = (c: CharacterRef): string | undefined => c.voice?.rounds.flatMap((r) => r.candidates).find((k) => k.id === c.voice?.pick?.candidateId)?.path;
/** "the lamp boy (no lines)" → "the lamp boy": the script's note on a silent person is not part of the name. */
export const plainName = (name: string): string => name.replace(/\s*\((?:no lines|silent|non-speaking)\)\s*$/i, '').trim() || name;
function wardrobePathOf(c?: CharacterRef): string | undefined {
  if (!c) return undefined;
  const id = c.wardrobe?.pick?.candidateId;
  return (id ? [...(c.wardrobe?.rounds ?? [])].reverse().flatMap((r) => r.candidates).find((k) => k.id === id)?.path : undefined) ?? c.picks?.wardrobe;
}

/** A look's own words: "Maren Night1" under Maren → "Night 1"; "Guests Night2" → "Night 2". A look the script's ID
 *  table names as its person ("C01a Maren, wet": the name Maren, the role wet) takes its role, else its folder's
 *  words after the person's (cast/C01a-maren-wet/ → "Wet"). */
function lookName(look: CharacterRef, person: string): string {
  const strip = (s: string) => s.replace(new RegExp(`^${person.replace(/[.*+?^${}()|[\]\\]/g, '\\$&')}[\\s,·:-]*`, 'i'), '').trim();
  const slug = /^C\d+[a-z]?(?:-C\d+[a-z]?)*-(.+)$/.exec(look.folder?.split('/').pop() ?? '')?.[1]?.replace(/-/g, ' ');
  const own = strip(look.name) || (look.role ? strip(look.role) : '') || (slug ? strip(slug) : '') || look.name;
  return own.replace(/^([a-z]+)(\d+)$/i, '$1 $2').replace(/^./, (x) => x.toUpperCase());
}
/** A group's name from its looks' names: "Guests Night1" and "Guests Night2" → "Guests". */
function commonName(names: string[]): string {
  if (names.length === 1) return names[0].replace(/\s+(night|day|look)\s*\d+$/i, '').trim() || names[0];
  const words = names.map((n) => n.split(/\s+/));
  const out: string[] = [];
  for (let i = 0; i < words[0].length; i++) { const w = words[0][i]; if (words.every((x) => x[i]?.toLowerCase() === w.toLowerCase())) out.push(w); else break; }
  return out.join(' ') || names[0];
}

export function castByKind(s: FilmState, flow: Pick<Flow, 'nodes' | 'asks' | 'gate' | 'story' | 'release'> & Partial<Flow>): CastByKind {
  const N = flow.nodes;
  const partOf = (k: FlowKey, id: string): Part | undefined => N[k]?.parts.find((p) => p.id === id);
  const items = waitItemsOf(flow as Flow);
  const sceneIds = s.scenes.map((x) => x.id);
  const namedIn = (ids: string[]) => s.scenes.filter((sc) => sc.names?.some((n) => ids.includes(n))).map((sc) => sc.id);
  const delivered = s.film.status === 'delivered';
  /** A card of "Waiting for you" asks about this ID (a character's, a look's, a prop's): waitAbout. */
  const waitsOn = (id: string) => items.some((it) => waitAbout(it, id));

  // a delivered film's character with no files at all needed none (derive.ts castOf): left out
  const chars = s.characters.filter((c) => !delivered || c.extra || c.model || c.face?.rounds.length || c.sheet?.path || c.voice?.rounds.length || c.voice?.elementLine || (c.element && c.element.state !== 'none'));
  const byBase = new Map<string, { base?: CharacterRef; looks: { letter: string; c: CharacterRef }[]; also?: string }>();
  for (const c of chars) {
    const k = castKey(c);
    const e = byBase.get(k.base) ?? { looks: [] };
    if (k.look) e.looks.push({ letter: k.look, c }); else { if (e.base) e.also = e.base.id; e.base = c; }
    byBase.set(k.base, e);
  }

  const people: CastMember[] = [];
  for (const [baseId, e] of byBase) {
    const lettered = [...e.looks].sort((a, b) => a.letter.localeCompare(b.letter));
    const ref = e.base ?? lettered[0]?.c;
    if (!ref) continue;
    // a 3D character is one figure in every scene: no look of it has a picture or an element to make, and a group shown with
    // one is one figure too
    const looksIn = ref.model ? [] : lettered;
    const group = !!ref.extra && !ref.model;
    const talks = speaks(ref);
    const name = plainName(e.base?.name ?? commonName(lettered.map((l) => l.c.name)));

    // a look named in a scene file with no folder yet: a look to make (Edda's oilskin on)
    const namedLooks = [...new Set(s.scenes.flatMap((sc) => sc.names ?? []).filter((n) => new RegExp(`^${baseId}[a-z]$`).test(n)))];
    const toMake = ref.model ? [] : namedLooks.filter((id) => !looksIn.some((l) => l.c.id === id || castKey(l.c).look === id.slice(-1)));

    // amber ("yours to look at") only when a card in "Waiting for you" asks about it; else a thing made and not yet
    // answered anywhere reads as being made (the Students group went amber with nothing to answer)
    const asked = (m: CastMark | undefined, id: string): CastMark | undefined => (m === 'now' && !waitsOn(id) ? 'run' : m);
    const faceMark: CastMark = group ? 'none' : asked(fromPart(partOf('faces', ref.id)?.state), ref.id) ?? (faceDone(ref) ? 'done' : 'todo');
    const voiceMark: CastMark = !talks ? 'none' : asked(fromPart(partOf('voices', ref.id)?.state), ref.id) ?? (voiceDone(ref) ? 'done' : 'todo');
    // a picture no step lists (a group's picture, which no Sheet step asks a yes for): done once it is there, unless a
    // card asks about it
    const pictureMark = (c: CharacterRef): CastMark => (c.sheet?.approved ? 'done' : c.sheet?.path ? (waitsOn(c.id) ? 'now' : 'done') : 'todo');
    const clothMark = (c: CharacterRef): CastMark => asked(fromPart(partOf('clothing', c.id)?.state), c.id) ?? (clothingDone(c) || (c.extra && pictureMark(c) === 'done') ? 'done' : 'todo');
    const sheetMark = (c: CharacterRef): CastMark => asked(fromPart(partOf('sheet', c.id)?.state), c.id) ?? pictureMark(c);
    // a speaking one's video element (the Character elements step's own row); a silent one or a group: its image element
    const videoMark = (c: CharacterRef): CastMark => asked(fromPart(partOf('elements', c.id)?.state), c.id) ?? (c.element?.state === 'final' ? 'done' : c.element?.state === 'draft' ? asked('now', c.id)! : 'todo');
    // the image element is the sheet registered as an element: the Character elements step counts a silent one or a
    // group done (derive.ts elementPart); here it is done when recorded, when its sheet or picture is done, or when the
    // film is delivered (elements.json often holds no id for them: three delivered films read
    // "Non-speaking 0 of N")
    const imageMark = (c: CharacterRef): CastMark => (c.imageElement || delivered || sheetMark(c) === 'done' ? 'done' : 'todo');
    const imagePath = (c: CharacterRef) => (imageMark(c) === 'done' ? c.sheet?.path : undefined);
    // done by the rule with no id in elements.json: said so in plain words, never "registered"
    const imageWords = (c: CharacterRef) => (imageMark(c) === 'done' && !c.imageElement ? `Made from the ${c.extra ? 'group picture' : 'sheet'} · not recorded in the elements list` : undefined);
    // a part ticked done shows a picture: the face made inside the sheet (a silent one with no face round), the
    // clothing brought with a sheet from the library
    const faceShown = (c?: CharacterRef) => facePathOf(c) ?? (c && faceDone(c) ? c.picks?.face ?? c.sheet?.path : undefined);
    const clothShown = (c: CharacterRef) => wardrobePathOf(c) ?? (clothMark(c) === 'done' ? c.sheet?.path : undefined);
    const clothWords = (c: CharacterRef) => (clothMark(c) !== 'done' || c.wardrobe?.pick ? undefined : c.reused ? 'Brought from the library, with the sheet' : c.extra ? 'In the group picture' : undefined);
    const sheetWords = (c: CharacterRef) => (sheetMark(c) === 'done' && !c.sheet?.approved && !partOf('sheet', c.id) ? (c.extra ? 'Made · no yes asked for a group picture' : 'Made') : undefined);

    // a group's look is filed as "C06a-C06a" and named "C06a" in the scene files
    const lookIds = (l: { letter: string; c: CharacterRef }) => [...new Set([l.c.id, `${baseId}${l.letter}`])];
    const looks: CastLook[] = looksIn.map(({ letter, c }) => {
      const own = c.element && c.element.state !== 'none';
      const el: CastTile = own
        ? { key: 'element', label: 'Video el.', mark: c.element!.state === 'final' ? 'done' : asked('now', c.id)!, path: c.element!.path, media: 'video' }
        : { key: 'element', label: 'Image el.', mark: imageMark(c), path: imagePath(c), media: imagePath(c) ? 'image' : 'none', words: imageWords(c) };
      const tiles: CastTile[] = group
        ? [{ key: 'sheet', label: 'Group picture', mark: sheetMark(c), path: c.sheet?.path, media: c.sheet?.path ? 'image' : 'none', words: sheetWords(c) }, el]
        : [
          { key: 'clothing', label: 'Clothing', mark: clothMark(c), path: clothShown(c), media: clothShown(c) ? 'image' : 'none', words: clothWords(c) },
          { key: 'sheet', label: 'Sheet', mark: sheetMark(c), path: c.sheet?.path, media: c.sheet?.path ? 'image' : 'none', words: sheetWords(c) },
          el,
        ];
      const m = worst(tiles.map((t) => t.mark));
      return { id: c.id, name: lookName(c, name), scenes: namedIn(lookIds({ letter, c })), tiles, ref: c,
        state: m === 'done' || m === 'none' ? 'picked' : m === 'now' ? 'waiting' : m === 'run' ? 'making' : 'todo' };
    });
    // a look to make gets the element its person's other looks have (a look shares its person's video element, so a
    // speaking person's looks carry image elements); with no look made, a speaking one without a record of their own
    // gets a video element
    const lookEl = looks.find((l) => l.tiles.some((t) => t.key === 'element'))?.tiles.find((t) => t.key === 'element')?.label ?? (talks && !e.base ? 'Video el.' : 'Image el.');
    for (const id of toMake) {
      const tiles: CastTile[] = group
        ? [{ key: 'sheet', label: 'Group picture', mark: 'todo', media: 'none' }, { key: 'element', label: 'Image el.', mark: 'todo', media: 'none' }]
        : [{ key: 'clothing', label: 'Clothing', mark: 'todo', media: 'none' }, { key: 'sheet', label: 'Sheet', mark: 'todo', media: 'none' }, { key: 'element', label: lookEl, mark: 'todo', media: 'none' }];
      looks.push({ id, name: `Look ${id.slice(-1)}`, scenes: namedIn([id]), tiles, state: 'todo', toMake: true });
    }
    // in film order: by the first scene each look is named in, else by its letter
    const at = (l: CastLook) => { const i = sceneIds.indexOf(l.scenes[0]); return i < 0 ? 999 : i; };
    looks.sort((a, b) => at(a) - at(b) || a.id.localeCompare(b.id));

    // the row's tiles: one per kind of thing, the looks' counted together
    const many = looks.length > 0;
    const lookTiles = (key: CastTile['key']) => looks.map((l) => l.tiles.find((t) => t.key === key)).filter((t): t is CastTile => !!t);
    const agg = (key: CastTile['key'], label: string, own: CastTile): CastTile => {
      if (!many) return own;
      const ts = lookTiles(key);
      const made = ts.filter((t) => t.mark === 'done').length;
      const first = ts.find((t) => t.path);
      return { key, label, mark: worst(ts.map((t) => t.mark)), path: first?.path ?? own.path, media: first ? first.media : own.media,
        badge: ts.length > 1 ? (made && made < ts.length ? `${made}+${ts.length - made}` : String(ts.length)) : undefined };
    };
    let tiles: CastTile[];
    const face = group ? undefined : ref.model?.picture ?? faceShown(ref) ?? looksIn.map((l) => faceShown(l.c)).find(Boolean);
    const ownElement: CastTile = talks
      ? { key: 'element', label: 'Video el.', mark: videoMark(ref), path: ref.element?.path, media: ref.element?.path ? 'video' : 'none' }
      : { key: 'element', label: 'Image el.', mark: imageMark(ref), path: imagePath(ref), media: imagePath(ref) ? 'image' : 'none', words: imageWords(ref) };
    if (ref.model) {
      // a Blender film's: the 3D character is its face, its clothing and what the scenes show; beside it, its voice
      tiles = [
        { key: 'face', label: '3D character', mark: 'done', path: ref.model.picture, media: ref.model.picture ? 'image' : 'none' },
        { key: 'voice', label: talks ? 'Voice' : 'No voice', mark: voiceMark, path: talks ? ref.voice?.elementLine?.path ?? pickedVoiceFile(ref) : undefined, media: talks ? 'audio' : 'none' },
      ];
    } else if (group && many) {
      // a group in looks: its group picture per look, and its image elements
      tiles = [
        ...looks.map((l): CastTile => { const t = l.tiles[0]; return { ...t, key: 'look', label: l.name }; }),
        agg('element', 'Image el.', ownElement),
      ];
    } else {
      // a speaking person with looks: their own video element (the looks' elements are counted on the looks); a look's
      // own video element shows here only when the person has none
      const el = many && talks && e.base
        ? (ownElement.mark !== 'todo' || !lookTiles('element').some((t) => t.media === 'video') ? ownElement : agg('element', 'Video el.', ownElement))
        : agg('element', talks ? 'Video el.' : 'Image el.', ownElement);
      tiles = [
        { key: 'face', label: group ? 'No face' : 'Face', mark: faceMark, path: group ? undefined : face, media: group ? 'none' : 'image' },
        agg('clothing', 'Clothing', { key: 'clothing', label: 'Clothing', mark: clothMark(ref), path: clothShown(ref), media: clothShown(ref) ? 'image' : 'none', words: clothWords(ref) }),
        agg('sheet', 'Sheet', { key: 'sheet', label: 'Sheet', mark: sheetMark(ref), path: ref.sheet?.path, media: ref.sheet?.path ? 'image' : 'none', words: sheetWords(ref) }),
        { key: 'voice', label: talks ? 'Voice' : 'No voice', mark: voiceMark, path: talks ? ref.voice?.elementLine?.path ?? (ref.voice?.own ? pickedVoiceFile(ref) : undefined) : undefined, media: talks ? 'audio' : 'none' },
        el,
      ];
    }
    // what is counted: the person's own parts (face, voice, a video element of their own), each look's parts; a
    // person without looks, their five (four when silent, three for a group)
    const counted: CastMark[] = many
      ? [faceMark, voiceMark, ...(talks && e.base ? [ownElement.mark] : []), ...looks.flatMap((l) => l.tiles.map((t) => t.mark))]
      : tiles.map((t) => t.mark);
    const marks = counted.filter(isMark);
    const done = marks.filter((m) => m === 'done').length;
    const ids = [baseId, ...(e.base ? [e.base.id] : []), ...(e.also ? [e.also] : []), ...lettered.flatMap(lookIds), ...namedLooks];
    const mine = (id: string) => ids.includes(id) || new RegExp(`^${baseId}[a-z]?$`).test(id);
    const waiting = items.filter((it) => (it.card?.ids ?? []).some(mine) || (it.gate?.id ? mine(it.gate.id) : false) || (it.voiceIds ?? []).some(mine));
    const all = worst(marks);
    people.push({
      id: e.base?.id ?? baseId, name, kind: talks ? 'speaking' : 'silent', group: group || undefined,
      reused: ref.reused || undefined, reusedFrom: ref.reusedFrom?.title,
      avatar: group ? ref.sheet?.path ?? looks.find((l) => l.ref?.sheet?.path)?.ref?.sheet?.path : face,
      scenes: namedIn(ids), tiles, looks, done, of: marks.length, waiting, ids: [...new Set(ids)], ref,
      state: done === marks.length ? 'done' : waiting.length ? 'now' : all === 'run' || all === 'now' ? 'run' : 'todo',
    });
  }

  // the objects: every prop once (a prop sits under each location whose scenes use it)
  const props = new Map<string, PropRef>();
  for (const l of s.locations) for (const p of l.props ?? []) if (!props.has(p.id)) props.set(p.id, p);
  const slugOf = (folder?: string) => folder?.split('/').filter(Boolean).find((x) => /^[PL]\d+-/.test(x))?.replace(/^[PL]\d+-/, '');
  const known = s.scenes.length > 0 && s.scenes.every((sc) => sc.names);
  const objects: CastMember[] = [...props.values()].sort((a, b) => a.id.localeCompare(b.id, undefined, { numeric: true })).map((p) => {
    const slug = slugOf(p.path) ?? p.name.toLowerCase().replace(/^the\s+/, '').replace(/\W+/g, '-');
    const loc: LocationRef | undefined = s.locations.find((l) => slugOf(l.folder) === slug);
    const waiting = items.filter((it) => (it.card?.ids ?? []).includes(p.id) || it.gate?.id === p.id);
    const landed = (p.rounds ?? []).some((r) => r.candidates.some((c) => c.path));
    const pic: CastMark = p.path ? 'done' : waiting.length ? 'now' : landed ? 'run' : 'todo';
    const tiles: CastTile[] = [{ key: 'picture', label: 'Picture', mark: pic, path: p.path, media: p.path ? 'image' : 'none' }];
    const place = loc ? { id: loc.id, name: loc.name, path: loc.master?.path ?? loc.views?.[0]?.path, views: loc.views?.length ?? 0, settled: locationSettled(loc) } : undefined;
    if (place) tiles.push({ key: 'inside', label: 'Inside', mark: place.settled ? 'done' : 'todo', path: place.path, media: place.path ? 'image' : 'none' });
    const scenes = namedIn([p.id]);
    const notUsed = known && !scenes.length;
    const done = tiles.filter((t) => t.mark === 'done').length;
    // the pictures not picked: only when the pick is known (a picture pick.png copies none of is no earlier one)
    const earlier = p.pick ? (p.rounds ?? []).flatMap((r) => r.candidates.filter((c) => c.path && c.id !== p.pick).map((c) => c.path!)) : [];
    return {
      id: p.id, name: p.name, kind: 'object' as const, avatar: p.path, scenes, tiles, looks: [], done, of: tiles.length, waiting, ids: [p.id], prop: p,
      ...(place ? { place } : {}), ...(earlier.length ? { earlier } : {}), ...(notUsed ? { notUsed: true } : {}),
      state: notUsed ? 'unused' as const : done === tiles.length ? 'done' as const : waiting.length ? 'now' as const : pic === 'run' ? 'run' as const : 'todo' as const,
    };
  });

  const order = (a: CastMember, b: CastMember) => a.id.localeCompare(b.id, undefined, { numeric: true });
  const groupOf = (kind: CastKind, members: CastMember[]): CastGroup => {
    const counted = members.filter((m) => !m.notUsed);
    return { kind, title: KIND_TITLE[kind], members, done: counted.filter((m) => m.state === 'done').length, of: counted.length, waiting: counted.reduce((n, m) => n + m.waiting.length, 0) };
  };
  const speaking = people.filter((m) => m.kind === 'speaking').sort(order);
  // the silent people first, then the groups of extras
  const silent = people.filter((m) => m.kind === 'silent').sort((a, b) => Number(!!a.group) - Number(!!b.group) || order(a, b));
  const groups: Record<CastKind, CastGroup> = { speaking: groupOf('speaking', speaking), silent: groupOf('silent', silent), object: groupOf('object', objects) };

  // the stages: exactly what each step lists and counts (Character elements: the new video elements only)
  // a look named in the scene files with no folder yet (Tobias's look b) is a clothing and a sheet still to make: the
  // steps cannot list what has no folder, but the stages count it, so they never read done beside a row that is not
  // (a group's look to make is a group picture, which neither step lists: not counted)
  const toMakeLooks = people.filter((m) => !m.group).flatMap((m) => m.looks.filter((l) => l.toMake));
  // a person in looks wears the looks' clothing and sheets: the person's own wardrobe round or sheet (the base the looks
  // came from) is not counted beside them, as their row and their page count only the looks' (else
  // Maren read "Clothing 11 of 11" beside 8 clothing tiles); it stays in "Every round"
  const inLooks = new Set(people.filter((m) => m.looks.length && m.ref && !castKey(m.ref).look).map((m) => m.id));
  // a 3D character is one card at each step: a look of it, or the group's other folder, is not counted beside it
  const doubled = new Set(people.filter((m) => m.ref?.model).flatMap((m) => m.ids.filter((id) => id !== m.id)));
  const stageOf = (k: FlowKey, label: string): CastStage => {
    const n = N[k];
    const own = n.parts.filter((p) => !doubled.has(p.id));
    const parts = k === 'elements' && own.some((p) => p.newElement) ? own.filter((p) => p.newElement)
      : k === 'clothing' || k === 'sheet' ? own.filter((p) => !inLooks.has(p.id)) : own;
    const more = k === 'clothing' || k === 'sheet' ? toMakeLooks.length : 0;
    const mark: CastMark = n.state === 'done' || n.state === 'locked' ? (more ? 'todo' : 'done') : n.state === 'pick' ? 'now' : n.state === 'running' ? 'run' : 'todo';
    return { key: k, label, done: parts.filter((p) => p.state === 'done').length, of: parts.length + more, mark: parts.length + more ? mark : 'todo' };
  };
  const used = objects.filter((o) => !o.notUsed);
  const propsDone = used.filter((o) => o.tiles[0].mark === 'done').length;
  const stages: CastStage[] = [
    stageOf('faces', 'Faces'), stageOf('clothing', 'Clothing'), stageOf('sheet', 'Sheets'), stageOf('voices', 'Voices'), stageOf('elements', 'Elements'),
    { key: 'props', label: 'Props', done: propsDone, of: used.length, mark: !used.length ? 'todo' : propsDone === used.length ? 'done' : used.some((o) => o.state === 'now') ? 'now' : 'todo' },
  ];
  const all = [...speaking, ...silent, ...objects];
  return { groups, stages, listed: all.length > 0, all };
}

/** A group box's line on the board: "4 of 4 done", "1 of 2 done · the class: not started", "2 of 3 done · Maren
 *  waits for you" (a member is amber only while a card in "Waiting for you" asks about it). */
export function groupLine(g: CastGroup): string {
  if (!g.members.length) return '';
  const head = `${g.done} of ${g.of} done`;
  const wait = g.members.find((m) => m.state === 'now');
  if (wait) return `${head} · ${wait.name} waits for you`;
  const run = g.members.find((m) => m.state === 'run');
  if (run) return `${head} · ${run.name} being made`;
  const todo = g.members.find((m) => m.state === 'todo');
  if (todo) return `${head} · ${todo.name}: ${todo.done ? `${todo.done} of ${todo.of}` : 'not started'}`;
  return head;
}

/** A group's mark on the board: anything waiting first, then being made, then not yet; done when every one is. */
export function groupMark(g: CastGroup): CastMark {
  if (!g.members.length) return 'todo';
  const ms = g.members.filter((m) => !m.notUsed).map((m) => m.state);
  if (ms.includes('now')) return 'now';
  if (ms.includes('run')) return 'run';
  return ms.every((x) => x === 'done') ? 'done' : 'todo';
}

/** Where the member stands in words: "Done", "8 of 10 done", "Not used". */
export const standWords = (m: CastMember): string => (m.notUsed ? 'Not used' : m.done === m.of ? 'Done' : `${m.done} of ${m.of} done`);

/** The id of a block of cards on a person's page, for "Pick on its card": a look's own, else the person's (one id per
 *  block). */
export const asksId = (lookId?: string): string => (lookId ? `asks-${lookId}` : 'asks');

/** Whether a waiting item is about this ID: its card's ids, its pick or its voices name it. A look ("C01c", a group's
 *  "C06a-C06a" named "C06a" in the files) also when the card's ids hold its person and the card's own id or title names
 *  the look: Alma's card about a look's sheet keeps only the person's ID (derive.ts aboutSheet; else
 *  the look read "Being made" while Waiting for you asked for a yes). A person's ID does not take a card that
 *  names one of its looks. */
export function waitAbout(it: WaitItem, id: string): boolean {
  if (it.gate?.id === id || (it.voiceIds ?? []).includes(id)) return true;
  const c = it.card;
  if (!c) return false;
  const k = castKey({ id });
  const words = `${c.id ?? ''} ${c.title}`;
  if (!k.look) return c.ids.includes(id) && !(/^C\d+$/.test(id) && new RegExp(`\\b${id}[a-z]\\b`).test(words));
  const named = `${k.base}${k.look}`;
  return c.ids.includes(id) || c.ids.includes(named) || (c.ids.includes(k.base) && new RegExp(`\\b${named}\\b`).test(words));
}

/** The look a waiting item is about (waitAbout names the look), else none: the item is the person's own. */
export function lookOfWait(m: Pick<CastMember, 'looks'>, it: WaitItem): CastLook | undefined {
  return m.looks.find((l) => waitAbout(it, l.id));
}

/** The member a character or prop ID belongs to: C01b → Maren, P05 → the rowing boat. */
export function memberOf(cast: CastByKind, id: string): CastMember | undefined {
  return cast.all.find((m) => m.id === id) ?? cast.all.find((m) => m.ids.includes(id));
}

/** A made voice's line on the person page: a voice brought with a library character says where it came from ("Brought
 *  from The Tide Line"); one designed here says when it was picked. The candidate's note follows only when it
 *  is words, never a file path. A person's own recordings are nothing that was picked or made. */
export function voiceDoneLine(c: CharacterRef | undefined, note?: string): string {
  if (c?.voice?.own) return 'Own recording';
  if (note && WORKSHOP_VOICES.includes(note)) return note;
  const head = c?.reused ? `Brought from ${c.reusedFrom?.title ?? 'the library'}`
    : c?.voice?.pick ? `Picked${c.voice.pick.date ? ` ${fmtDate(c.voice.pick.date)}` : ''}` : 'Picked';
  return [head, wordsOnly(note)].filter(Boolean).join(' · ');
}
