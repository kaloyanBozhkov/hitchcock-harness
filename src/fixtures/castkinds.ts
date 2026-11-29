// MOCK=boards: the states of the cast by kind, in the shapes a film records them: a look is a lettered ID with its
// own folder (C01a, C01b; a group's C06a-C06a), the scenes come from the IDs each scene file names (SceneRef.names),
// an object's place is the location folder of the same name. Pictures are the cast sample's drawings (cast.ts castMedia). Server-only; nothing is written.
//   sample-cast-start   just started: the script not locked, no cast yet
//   sample-cast-looks   mid-way: a person in three looks, one look's sheet waiting for your yes; a look named in the
//                       scenes and not made yet; a face from the library; a silent person; a group of extras in two
//                       looks; a group not started; objects, one with its place (inside and outside), one not used
//   sample-cast-done    all done: the same film with every part made
import type { CharacterRef, FilmRef, FilmState, LocationRef, Round } from '@/server/types';
import boardFilm from './boards/the-lighthouse.json';

const lighthouse = boardFilm as unknown as FilmState;
const repo = lighthouse.film.repo;
export const KIND_SLUGS = ['sample-cast-start', 'sample-cast-looks', 'sample-cast-done'] as const;
const ref = (slug: string, title: string, stage: FilmRef['stage']): FilmRef => ({ slug, title, folder: `${repo}/assets/films/${slug}`, repo, flow: 'video-driven', status: 'in-progress', stage, aspect: '9:16' });
const REFS: FilmRef[] = [
  ref('sample-cast-start', 'Sample · cast just started', 1),
  ref('sample-cast-looks', 'Sample · a cast in looks, mid-way', 3),
  ref('sample-cast-done', 'Sample · a cast all done', 3),
];

const faceRound = (cid: string, slug: string, n: number, pick?: number): Round => ({
  id: 'r1-faces', date: '2026-11-22', pick: pick ? `${slug}-r1-${pick}` : undefined,
  candidates: Array.from({ length: n }, (_, i) => ({ id: `${slug}-r1-${i + 1}`, path: `cast/${cid}-${slug}/r1-faces/${cid}-${slug}-r1-${i + 1}.png` })),
});
const voice = (cid: string, slug: string, note: string): CharacterRef['voice'] => ({
  rounds: [{ id: 'r1', candidates: [1, 2, 3].map((k) => ({ id: String(k), path: `voices/options/${cid}-${slug}-r1-${k}.mp3`, note: k === 2 ? note : 'r1', seconds: 9 })), pick: '2' }],
  pick: { candidateId: '2', date: '2026-11-23' }, elementLine: { path: `cast/${cid}-${slug}/voice/element-line-5s.mp3` },
});
/** A person's own record: face picked, voice picked, a video element; clothing and sheets live on the looks. */
const person = (cid: string, slug: string, name: string, el = true): CharacterRef => ({
  id: cid, name, folder: `cast/${cid}-${slug}`,
  face: { rounds: [faceRound(cid, slug, 4, 2)], pick: { candidateId: `${slug}-r1-2`, date: '2026-11-22' } },
  picks: { face: `cast/${cid}-${slug}/pick-face.png` }, voice: voice(cid, slug, 'Composed and amused'),
  element: el ? { path: `elements/${cid}/takes/take1/E-${cid}-take1-1080p.mp4`, state: 'final' } : { state: 'none' },
});
/** A look: its own folder with the face copied in, its clothing, its sheet (approved or waiting), its image element. */
const look = (cid: string, slug: string, name: string, approved: boolean, image = approved): CharacterRef => ({
  id: cid, name, folder: `cast/${cid}-${slug}`, picks: { face: `cast/${cid}-${slug}/pick-face.png`, wardrobe: `cast/${cid}-${slug}/pick-wardrobe.png` },
  face: { rounds: [], pick: { candidateId: 'copied' } }, wardrobe: { rounds: [], pick: { candidateId: 'W1', date: '2026-11-23' } },
  sheet: { path: `cast/${cid}-${slug}/pick.png`, approved }, imageElement: image || undefined, element: { state: 'none' },
});

function cast(done: boolean): CharacterRef[] {
  return [
    person('C01', 'maren', 'Maren'),
    look('C01a', 'maren-night1', 'Maren Night1', true),
    look('C01b', 'maren-night2', 'Maren Night2', true),
    look('C01c', 'maren-storm-coat', 'Maren Storm coat', done),
    person('C02', 'tobias', 'Tobias'),
    look('C02a', 'tobias-night1', 'Tobias Night1', true),
    ...(done ? [look('C02b', 'tobias-night2', 'Tobias Night2', true)] : []),
    // from the library, whole: no rounds, its five stages arrive done
    { id: 'C03', name: 'Edda', folder: 'cast/C03-edda', reused: true, reusedFrom: { title: 'The Tide Line', slug: 'the-tide-line' }, imageElement: true,
      picks: { face: 'cast/C03-edda/pick-face.png' }, sheet: { path: 'cast/C03-edda/pick.png', approved: true },
      voice: { rounds: [], elementLine: { path: 'cast/C03-edda/voice/element-line-5s.mp3' } }, element: { path: 'elements/C03/takes/take1/E-C03-take1-1080p.mp4', state: 'final' } },
    { id: 'C04', name: 'The lamp boy', folder: 'cast/C04-lamp-boy', silent: true, imageElement: true, role: 'silent',
      face: { rounds: [faceRound('C04', 'lamp-boy', 3, 1)], pick: { candidateId: 'lamp-boy-r1-1', date: '2026-11-22' } }, picks: { face: 'cast/C04-lamp-boy/pick-face.png', wardrobe: 'cast/C04-lamp-boy/pick-wardrobe.png' },
      wardrobe: { rounds: [], pick: { candidateId: 'W1' } }, sheet: { path: 'cast/C04-lamp-boy/pick.png', approved: true }, element: { state: 'none' } },
    // a group of extras in two looks (Maren's guests, both nights)
    { id: 'C06a-C06a', name: 'Guests Night1', folder: 'cast/C06a-C06a-guests-night1', extra: true, imageElement: true, sheet: { path: 'cast/C06a-C06a-guests-night1/pick.png', approved: true }, element: { state: 'none' } },
    { id: 'C06b-C06b', name: 'Guests Night2', folder: 'cast/C06b-C06b-guests-night2', extra: true, imageElement: true, sheet: { path: 'cast/C06b-C06b-guests-night2/pick.png', approved: true }, element: { state: 'none' } },
    // a group not started yet (the night school's class)
    done
      ? { id: 'C07-C07', name: 'The class', folder: 'cast/C07-C07-class', extra: true, imageElement: true, wardrobe: { rounds: [], pick: { candidateId: 'W1' } }, sheet: { path: 'cast/C07-C07-class/pick.png', approved: true }, element: { state: 'none' } }
      : { id: 'C07-C07', name: 'The class', folder: 'cast/C07-C07-class', extra: true, element: { state: 'none' } },
  ];
}

function locations(): LocationRef[] {
  const views = (lid: string, slug: string, n: number) => Array.from({ length: n }, (_, i) => ({ camera: `view ${i + 1}`, path: `locations/${lid}-${slug}/views/${lid}-view-${i + 1}.png` }));
  return [
    { id: 'L01', name: 'The lamp room', folder: 'locations/L01-lamp-room', master: { path: 'locations/L01-lamp-room/L01-lamp-room-pick.png', picked: true }, views: views('L01', 'lamp-room', 6),
      props: [
        { id: 'P01', name: 'The brass keys', path: 'props/P01-brass-keys/pick.png', pick: 'v2', rounds: [{ id: 'r1', candidates: [{ id: 'v1', path: 'props/P01-brass-keys/r1/P01-v1.png' }, { id: 'v2', path: 'props/P01-brass-keys/r1/P01-v2.png' }] }] },
        { id: 'P02', name: 'The tin mug of tea', path: 'props/P02-tea-mug/pick.png' },
      ] },
    { id: 'L02', name: 'The rowing boat', folder: 'locations/L02-rowing-boat', master: { path: 'locations/L02-rowing-boat/L02-rowing-boat-pick.png', picked: true }, views: views('L02', 'rowing-boat', 19),
      props: [{ id: 'P03', name: 'The rowing boat', path: 'props/P03-rowing-boat/pick.png', pick: 'v4',
        rounds: [{ id: 'r1', candidates: ['v1', 'v2', 'v3', 'v4'].map((v) => ({ id: v, path: `props/P03-rowing-boat/r1/P03-${v}.png` })) }] }] },
  ];
}

/** The scene files' IDs, as SceneRef.names carries them: who and what each scene names. */
const NAMES: string[][] = [
  ['C01', 'C01a', 'C02', 'C02a', 'C06a', 'P01'], ['C01', 'C01a', 'C02', 'C02a', 'C04', 'C06a'], ['C01', 'C01b', 'C02', 'C02b', 'C03', 'C06b', 'C07'],
  ['C01', 'C01b', 'C04', 'C06b', 'P01'], ['C01', 'C01c', 'C02', 'C02b', 'C07', 'P01'], ['C01', 'C01c', 'C03', 'P03'], ['C02', 'C02b', 'P03'], ['C01', 'C01c', 'P03'],
  ['C03', 'C07'], ['C01', 'C01c', 'C02'],
];

export const castKindFilms = (): FilmRef[] => REFS;
export function castKindState(slug: string): FilmState | undefined {
  const film = REFS.find((r) => r.slug === slug);
  if (!film) return undefined;
  const base: FilmState = {
    ...lighthouse, film, master: undefined, cut: undefined, post: { cuts: [], masters: [], captions: [] }, feed: { counts: {}, asks: [] }, qc: {}, warnings: [],
    characters: [], locations: [], scenes: [],
  };
  if (slug === 'sample-cast-start') {
    // the script written, not locked yet: nothing is cast before the lock
    const versions = (lighthouse.script?.versions ?? []).slice(-1).map((v) => ({ ...v, locked: false }));
    return { ...base, script: lighthouse.script ? { ...lighthouse.script, versions, current: versions[0]?.version } : undefined, scenes: [] };
  }
  const done = slug === 'sample-cast-done';
  // ten scenes, the sample film's three over and over, numbered on
  const scenes = NAMES.map((names, i) => ({ ...lighthouse.scenes[i % lighthouse.scenes.length], id: `S${i + 1}`, names, location: i >= 5 && i <= 7 ? 'L02 the rowing boat' : 'L01 the lamp room', takes: [] }));
  return { ...base, characters: cast(done), locations: locations(), scenes };
}

