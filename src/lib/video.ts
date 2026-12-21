// A film's video route: Higgsfield (every film before) or Blender, from its brief's "Video:" lines.
// `- Video: Blender, style blocky` sets the film's route and style; `- Video for S3: Higgsfield` sets one scene's (read and
// kept, not acted on in v1: films are whole-film Blender). No Video line: Higgsfield, and the film's state is as it was.
// Every reader asks videoOf(state, G); none reads the brief on its own. The studio's twin is
// studio/tools/blender/film_video.py: the same lines, the same answers, the same warnings.
// Client-safe: no node imports.
import { SCENE_NUM, sceneIdKey, sceneLineage } from './scene-id';

export type VideoBackend = 'higgsfield' | 'blender';
export const VIDEO_BACKENDS: readonly VideoBackend[] = ['higgsfield', 'blender'];

export interface SceneVideo { backend: VideoBackend; style?: string }
export interface FilmVideo { backend: VideoBackend; style?: string; scenes: Record<string, SceneVideo> }

/** A film whose brief has no Video line: Higgsfield, no style, no scene of its own (frozen: filmVideo hands out copies). */
export const DEFAULT_VIDEO: FilmVideo = Object.freeze<FilmVideo>({ backend: 'higgsfield', scenes: Object.freeze<Record<string, SceneVideo>>({}) });

/** The film line, "- Video: Blender, style blocky" (bullet, quote and bold tolerated; ":" or "="). One line only: the
 *  gaps are spaces and tabs. The route is the whole word ("Blender3" is a route we do not know, not Blender). */
export const FILM_VIDEO_LINE = String.raw`^[ \t>*-]*\**[ \t]*video\**[ \t]*[:=][ \t]*\**[ \t]*([A-Za-z][A-Za-z0-9_-]*)\**(?:[ \t]*,[ \t]*style[ \t]+([^*\n]+))?`;
/** A scene line, "- Video for S2.1: Blender, style cute". */
export const SCENE_VIDEO_LINE = String.raw`^[ \t>*-]*\**[ \t]*video[ \t]+for[ \t]+(${SCENE_NUM}[A-Za-z]?)\**[ \t]*[:=][ \t]*\**[ \t]*([A-Za-z][A-Za-z0-9_-]*)\**(?:[ \t]*,[ \t]*style[ \t]+([^*\n]+))?`;
/** A style id: lower case, digits and hyphens, as a film folder's name. */
export const STYLE_ID = /^[a-z0-9][a-z0-9-]*$/;

const isBackend = (x: string): x is VideoBackend => (VIDEO_BACKENDS as readonly string[]).includes(x);
/** A route, its style only when it has one. */
const route = (backend: VideoBackend, style?: string): SceneVideo => ({ backend, ...(style !== undefined ? { style } : {}) });

/** The film's route: its brief's, else Higgsfield (a new object each time). */
export const filmVideo = (state: { video?: FilmVideo }): FilmVideo => state.video ?? { backend: DEFAULT_VIDEO.backend, scenes: {} };

/** The style as written: the rest of the line, without its spaces and one full stop at the end. */
function styleWords(raw: string | undefined): string | undefined {
  if (raw === undefined) return undefined;
  const s = raw.trim();
  return (s.endsWith('.') ? s.slice(0, -1) : s).trim();
}

/** One line's route, or the problem with it (the words after "<label>: "). */
function routeOf(word: string, rawStyle: string | undefined): { route?: SceneVideo; problem?: string } {
  const backend = word.toLowerCase();
  if (!isBackend(backend)) return { problem: `"${word}" is not a video route (Higgsfield or Blender)` };
  const style = styleWords(rawStyle);
  if (style !== undefined && !STYLE_ID.test(style)) return { problem: `style "${style}" is not a style id (lower case, digits and hyphens)` };
  return { route: route(backend, style) };
}

/** The film's video route from its brief; undefined when the brief has no Video line at all (a Higgsfield film, as
 *  before). A bad line is a warning to `warn` and leaves the film (or the scene) on Higgsfield; "Video: Blender" with no
 *  style stays Blender, with a warning. The first film line counts, and the first line of each scene (its id as its
 *  folder is named), good or bad; a later one is only a warning. */
export function briefVideo(markdown: string, warn?: (msg: string) => void): FilmVideo | undefined {
  const films = [...markdown.matchAll(new RegExp(FILM_VIDEO_LINE, 'gim'))];
  const sceneLines = [...markdown.matchAll(new RegExp(SCENE_VIDEO_LINE, 'gim'))];
  if (!films.length && !sceneLines.length) return undefined;
  const say = (msg: string): void => warn?.(msg);

  const video = filmVideo({});
  if (films.length) {
    const [, word, rawStyle] = films[0];
    const { route: r, problem } = routeOf(word, rawStyle);
    if (problem) say(`Video: ${problem}; the film stays on Higgsfield`);
    else if (r) {
      video.backend = r.backend;
      if (r.style !== undefined) video.style = r.style;
      else if (r.backend === 'blender') say('Video: Blender names no style; add ", style <id>"');
    }
    if (films.length > 1) say('Video: more than one line; the first one counts');
  }
  const seen = new Set<string>();
  for (const [, id, word, rawStyle] of sceneLines) {
    const scene = sceneIdKey(id) ?? id;
    if (seen.has(scene)) {
      say(`Video for ${scene}: more than one line; the first one counts`);
      continue;
    }
    seen.add(scene);
    const { route: r, problem } = routeOf(word, rawStyle);
    if (problem) say(`Video for ${scene}: ${problem}; the line is ignored`);
    else if (r) video.scenes[scene] = r;
  }
  return video;
}

/** Which route scene G is on: its own line, else its parent's (a part or a lettered scene goes with the scene it came
 *  from), else the film's. A Blender scene line with no style takes the film's style. No G: the film's route. */
export function videoOf(state: { video?: FilmVideo }, scene?: string): SceneVideo {
  const v = filmVideo(state);
  const own = scene ? sceneLineage(scene).find((id) => Object.hasOwn(v.scenes, id)) : undefined;
  const r = own ? v.scenes[own] : route(v.backend, v.style);
  // a Blender scene line with no style of its own takes the film's
  return route(r.backend, r.backend === 'blender' && r.style === undefined ? v.style : r.style);
}
