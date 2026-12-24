// Which takes Blender rendered, so no page offers a paid full-size job for one (the Finish page, and the Edit page's
// 1080p view through server/edit/fullsize.ts). What made a take is what its record says (takeMade.ts: the record of what
// was sent, its spend row, its card), whatever its scene's route says now; a take with nothing on record goes by its
// scene's route (lib/video.ts videoOf). Read only.
import path from 'node:path';
import type { FilmTarget } from '../../actions/film';
import { sceneOfFolder } from '../../edit/shots';
import { sceneIdKey } from '@/lib/scene-id';
import { hasBlender, videoOf } from '@/lib/video';
import { modelOf } from '@/components/takes/landed';
import { filmMadeBy, sentIn } from './takeMade';

/** A take's own video, by its place in the film ("generations/S1/takes/take1/S1-take1-480p.mp4"); a title card is not one. */
export const isTakeFile = (src: string | undefined): src is string => !!src && src.includes('/takes/');
/** The scene a take's file sits under ("…/generations/FIX-lamp-S3/takes/take2/…" is S3's). */
export const sceneOfTake = (src: string): string | undefined => {
  const rel = src.slice(0, src.lastIndexOf('/takes/')).split('/');
  return sceneIdKey(rel[rel.length - 1]) ?? sceneOfFolder(rel);
};

/** Of these files (as the cut's clips name them), the takes Blender rendered. On a film whose brief names no Blender
 *  only the takes' own records are asked, so nothing else of it is read. */
export async function blenderTakes(film: FilmTarget, files: readonly string[]): Promise<Set<string>> {
  const takes = [...new Set(files)].filter(isTakeFile);
  if (!hasBlender(film.video)) {
    const sent = await Promise.all(takes.map((src) => { const dir = path.posix.dirname(src); return sentIn(path.join(film.repo, dir), dir); }));
    return new Set(takes.filter((_, i) => modelOf(sent[i]?.model ?? '').model === 'Blender'));
  }
  const made = await filmMadeBy(film, takes.map((src) => ({ src, scene: '', name: '', state: 'ready' as const })));
  return new Set(takes.filter((src) => {
    const model = made.get(src)?.model;
    return model ? model === 'Blender' : videoOf(film, sceneOfTake(src)).backend === 'blender';
  }));
}
