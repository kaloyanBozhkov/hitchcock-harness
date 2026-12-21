// A film's video route: Higgsfield (every film before) or Blender, from its brief's "Video:" lines.
// `- Video: Blender, style blocky` sets the film's route and style; `- Video for S3: Higgsfield` sets one scene's (read and
// kept, not acted on in v1: films are whole-film Blender). No Video line: Higgsfield, and the film's state is as it was.
// Every reader asks videoOf(state, G); none reads the brief on its own. The studio's twin is
// studio/tools/blender/film_video.py: the same lines, the same answers, the same warnings.
// Client-safe: no node imports.
import { parseSceneId } from './scene-id';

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
export const SCENE_VIDEO_LINE = String.raw`^[ \t>*-]*\**[ \t]*video[ \t]+for[ \t]+(S\d+(?:\.\d+)?[A-Za-z]?)\**[ \t]*[:=][ \t]*\**[ \t]*([A-Za-z][A-Za-z0-9_-]*)\**(?:[ \t]*,[ \t]*style[ \t]+([^*\n]+))?`;
/** A style id: lower case, digits and hyphens, as a film folder's name. */
export const STYLE_ID = /^[a-z0-9][a-z0-9-]*$/;

const isBackend = (x: string): x is VideoBackend => (VIDEO_BACKENDS as readonly string[]).includes(x);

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
  return { route: { backend, ...(style !== undefined ? { style } : {}) } };
}

/** A scene id as its folder is named: "S", the numbers without leading zeros, a lower-case letter ("s03B" → "S3b");
 *  undefined for anything that is not a scene id. */
function sceneKey(id: string): string | undefined {
  const p = /^s/i.test(id) ? parseSceneId(`S${id.slice(1)}`) : undefined;
  return p && `S${p.n}${p.part !== undefined ? `.${p.part}` : ''}${p.letter ? p.letter.toLowerCase() : ''}`;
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

  const video: FilmVideo = { backend: 'higgsfield', scenes: {} };
  if (films.length) {
    const [, word, rawStyle] = films[0];
    const { route, problem } = routeOf(word, rawStyle);
    if (problem) say(`Video: ${problem}; the film stays on Higgsfield`);
    else if (route) {
      video.backend = route.backend;
      if (route.style !== undefined) video.style = route.style;
      else if (route.backend === 'blender') say('Video: Blender names no style; add ", style <id>"');
    }
    if (films.length > 1) say('Video: more than one line; the first one counts');
  }
  const seen = new Set<string>();
  for (const [, id, word, rawStyle] of sceneLines) {
    const scene = sceneKey(id) ?? id;
    if (seen.has(scene)) {
      say(`Video for ${scene}: more than one line; the first one counts`);
      continue;
    }
    seen.add(scene);
    const { route, problem } = routeOf(word, rawStyle);
    if (problem) say(`Video for ${scene}: ${problem}; the line is ignored`);
    else if (route) video.scenes[scene] = route;
  }
  return video;
}

/** The film's route: its brief's, else Higgsfield (a new object each time). */
export const filmVideo = (state: { video?: FilmVideo }): FilmVideo => state.video ?? { backend: DEFAULT_VIDEO.backend, scenes: {} };

/** The ids a scene's route is looked up under, nearest first: "S2.1b" → S2.1b, S2.1, S2; "S2b" → S2b, S2. */
function sceneChain(scene: string): string[] {
  const key = sceneKey(scene);
  const p = key ? parseSceneId(key) : undefined;
  if (!key || !p) return [];
  const chain = [key];
  if (p.letter && p.part !== undefined) chain.push(`S${p.n}.${p.part}`);
  if (p.letter || p.part !== undefined) chain.push(`S${p.n}`);
  return chain;
}

/** Which route scene G is on: its own line, else its parent's (a part or a lettered scene goes with the scene it came
 *  from), else the film's. A Blender scene line with no style takes the film's style. No G: the film's route. */
export function videoOf(state: { video?: FilmVideo }, scene?: string): SceneVideo {
  const v = filmVideo(state);
  const own = scene ? sceneChain(scene).find((id) => Object.hasOwn(v.scenes, id)) : undefined;
  const route: SceneVideo = own ? v.scenes[own] : { backend: v.backend, ...(v.style !== undefined ? { style: v.style } : {}) };
  if (route.backend === 'blender' && route.style === undefined && v.style !== undefined) return { backend: 'blender', style: v.style };
  return { backend: route.backend, ...(route.style !== undefined ? { style: route.style } : {}) };
}
