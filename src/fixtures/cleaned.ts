// MOCK=boards: a sample film with a cleaned dialogue track over part of it (the cleaned dialogue,
// components/edit/cleaned.ts). Its cut is S4 take 1 in five shots, back to back, as the trim sample has them (the same
// numbers, without the pick-up), each picture clip with its sound twin on A1 Dialogue, and under A1 the track
// A4 "Dialogue demucsed" (`cleanedFrom: "A1"`) as Alma's drop leaves it after two asks:
//   "demux shot 2"                     the whole of shot 2: its cleaned clip over it, the original muted
//   "demux shot 5 from 6.5 s to 7.5 s" part of shot 5: the shot split at 6.5 and 7.5 s (picture and sound), the middle
//                                      piece's sound muted with its cleaned clip over it; the pieces around it as they were
//   "demux shot 6"                     shot 6 is S4 take 2 (put in before the cleans), cleaned whole from its own file
// An effect on A2 and one subtitle line after them. S4 has a second take (take 2) for "Replace with another take",
// which takes a clean off and marks the place "take changed". The folder audio/cleaned holds the cleanings of both
// takes and a second try of take 1's (the options of a cleaned clip list only its own take's cleanings). No pictures or sounds: the files do not exist and simply
// do not load (or MOCK_MEDIA_DIR=<dir> with <dir>/generations/…). Pure: nothing is written.
import type { CutInfo, FilmRef, FilmState, Timeline, TimelineClip } from '@/server/types';
import type { OptionGroup } from '@/server/edit/options';
import boardFilm from './boards/the-lighthouse.json';

export const CLEANED_FILM = 'sample-cleaned-dialogue';
const D = `assets/films/${CLEANED_FILM}`;
export const CLEANED_TAKE = `${D}/generations/S4/takes/take1/S4-take1-480p.mp4`;
export const CLEANED_TAKE2 = `${D}/generations/S4/takes/take2/S4-take2-480p.mp4`;
export const CLEANED_FILE = `${D}/audio/cleaned/S4-take1-demucs.wav`;
export const CLEANED_FILE_V2 = `${D}/audio/cleaned/S4-take1-demucs-v2.wav`;
export const CLEANED_FILE_TAKE2 = `${D}/audio/cleaned/S4-take2-demucs.wav`;
export const CLEANED_BOOM = `${D}/audio/sfx/boom.wav`;
export const CLEANED_SECONDS: Record<string, number> = { [CLEANED_TAKE]: 26.041667, [CLEANED_TAKE2]: 26.041667, [CLEANED_FILE]: 26.041667, [CLEANED_FILE_V2]: 26.041667, [CLEANED_FILE_TAKE2]: 26.041667, [CLEANED_BOOM]: 2 };

const lighthouse = boardFilm as unknown as FilmState;
const ref: FilmRef = { slug: CLEANED_FILM, title: 'Sample · a cleaned dialogue over part of the film', folder: `${lighthouse.film.repo}/${D}`, repo: lighthouse.film.repo, flow: 'video-driven', status: 'in-progress', stage: 9, aspect: '9:16' };

const shot = (id: string, inn: number, out: number, at: number, n: number): TimelineClip =>
  ({ id, src: CLEANED_TAKE, in: inn, out, at, label: `S4 · take 1 · shot ${n}`, takeRef: { scene: 'S4', take: 'take1' } });

/** The sample cut (v1). */
export function cleanedCut(): Timeline {
  const pic: TimelineClip[] = [
    shot('s4-2', 2.333333, 4.291667, 0, 2),
    shot('s4-3', 6.625, 8.333333, 1.958333, 3),
    shot('s4-4', 8.333333, 10.583333, 3.666667, 4),
    shot('s4-5', 10.583333, 11.166667, 5.916667, 5),
    shot('s4-5-p2', 11.166667, 12.166667, 6.5, 5),
    shot('s4-5-p3', 12.166667, 13.291667, 7.5, 5),
    { ...shot('s4-6', 13.291667, 15.708333, 8.625, 6), src: CLEANED_TAKE2, label: 'S4 · take 2 · shot 6', takeRef: { scene: 'S4', take: 'take2' } },
  ];
  const cleanedIds = new Set(['s4-2', 's4-5-p2', 's4-6']);
  const snd = pic.map((c) => ({ ...c, id: `${c.id}a`, ...(cleanedIds.has(c.id) ? { muted: true } : {}) }));
  const clean = pic.filter((c) => cleanedIds.has(c.id)).map((c) => ({ ...c, id: `${c.id}a-clean`, src: c.src === CLEANED_TAKE2 ? CLEANED_FILE_TAKE2 : CLEANED_FILE, label: `${c.label} · demucsed` }));
  return {
    version: 'v1', fps: 24, width: 480, height: 854, at: '2026-11-28T09:00:00.000Z', by: 'alma', note: 'S4 shot 5 demucsed from 00:00:06:12 to 00:00:07:12 on A4 Dialogue demucsed, the original muted under it',
    markers: [],
    tracks: [
      { id: 'V1', kind: 'video', name: 'Picture', clips: pic },
      { id: 'A1', kind: 'audio', name: 'Dialogue', clips: snd },
      { id: 'A4', kind: 'audio', name: 'Dialogue demucsed', cleanedFrom: 'A1', clips: clean },
      { id: 'A2', kind: 'audio', name: 'Effects', clips: [{ id: 'boom', src: CLEANED_BOOM, in: 0, out: 1, at: 9.5, label: 'boom', gain: -6 }] },
      { id: 'C1', kind: 'captions', name: 'Subtitles', clips: [{ id: 'l1', in: 0, out: 1.5, at: 6.5, text: 'Is the lamp lit yet?' }] },
    ],
  } as Timeline;
}

const CLEANED_DIR = `${D}/audio/cleaned`;
const wave = (n: number, k: number) => Array.from({ length: 96 }, (_, i) => Math.round(Math.abs(Math.sin((i + k) / n)) * 100) / 100);
/** The options of the sample's folders (fixtures/options.ts, in sample-data mode): audio/cleaned holds take 1's cleaning
 *  in the film, a second try of it, and take 2's (in the film over shot 6). Undefined for another film. */
export function cleanedSampleOptions(film: string, dirs: string[]): OptionGroup[] | undefined {
  if (!isCleanedSample(film)) return undefined;
  const o = (src: string, name: string, k: number) => ({ src, files: [src], name, seconds: 26.041667, peaks: wave(7, k) });
  const groups: OptionGroup[] = [{ dir: CLEANED_DIR, options: [o(CLEANED_FILE, 'S4 take 1 demucs', 0), o(CLEANED_FILE_V2, 'S4 take 1 demucs v 2', 3), o(CLEANED_FILE_TAKE2, 'S4 take 2 demucs', 6)] }];
  return groups.filter((g) => dirs.includes(g.dir));
}

export const cleanedSampleFilms = (): FilmRef[] => [ref];
export const isCleanedSample = (slug: string) => slug === CLEANED_FILM;

export function cleanedSampleCut(slug: string): { current: Timeline; versions: unknown[]; sourceSeconds: Record<string, number> } | undefined {
  if (!isCleanedSample(slug)) return undefined;
  const cur = cleanedCut();
  return { current: cur, versions: [{ version: cur.version, at: cur.at, note: cur.note, by: 'alma' }], sourceSeconds: CLEANED_SECONDS };
}

export function cleanedSampleState(slug: string): FilmState | undefined {
  const c = cleanedSampleCut(slug);
  if (!c) return undefined;
  const cur = c.current;
  // the sample film has three scenes: its last one stands in as this sample's S4
  const s4 = { ...lighthouse.scenes[lighthouse.scenes.length - 1], id: 'S4' };
  const takes = [
    { ...s4.takes[0], id: 'take1', path: 'generations/S4/takes/take1/S4-take1-480p.mp4', seconds: 26 },
    { ...s4.takes[0], id: 'take2', path: 'generations/S4/takes/take2/S4-take2-480p.mp4', seconds: 26 },
  ];
  return {
    ...lighthouse, film: ref, master: undefined, post: undefined, feed: undefined,
    scenes: [{ ...s4, takes }],
    cut: { name: `cut ${cur.version}`, fps: cur.fps, source: { cut: `cut ${cur.version}`, from: [`cut/${cur.version}.json`], date: '2026-11-28', label: `from cut/${cur.version}.json` },
      versions: c.versions as CutInfo['versions'], current: cur },
  };
}
