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

/** The film line, "- Video: Blender, style blocky" (bullet, quote and bold tolerated, the route word bold too:
 *  "**Video:** **Blender**, style blocky"; ":" or "="). One line only: the gaps are spaces and tabs. The route is the
 *  whole word ("Blender3" is a route we do not know, not Blender). */
export const FILM_VIDEO_LINE = String.raw`^[ \t>*-]*video\**[ \t]*[:=][ \t*]*([A-Za-z][A-Za-z0-9_-]*)\**(?:[ \t]*,[ \t]*style[ \t]+([^*\n]+))?`;
/** A scene line, "- Video for S2.1: Blender, style cute". */
export const SCENE_VIDEO_LINE = String.raw`^[ \t>*-]*video[ \t]+for[ \t]+(${SCENE_NUM}[A-Za-z]?)\**[ \t]*[:=][ \t*]*([A-Za-z][A-Za-z0-9_-]*)\**(?:[ \t]*,[ \t]*style[ \t]+([^*\n]+))?`;
/** Any line that starts as a Video line does ("Video:", "Video =", "Video for ", or a dash: "Video — ", "Video – ",
 *  "Video - "), the whole line: one that is neither line above is a warning, never a silent Higgsfield film.
 *  "Video elements: ..." is not one. */
export const ANY_VIDEO_LINE = String.raw`^[ \t>*-]*video(?:\**[ \t]*[:=–—]|\**[ \t]+-[ \t]|[ \t]+for[ \t])[^\n]*`;
/** A style id: lower case, digits and hyphens, as a film folder's name. */
export const STYLE_ID = /^[a-z0-9][a-z0-9-]*$/;

/** Whether a brief names Blender on a Video line, the film's or a scene's, in any way it can be written: a line with a
 *  bad style, or one that does not read, counts too (lib/paidWork.ts: a sign of Blender). */
export const namesBlender = (markdown: string): boolean =>
  /^[ \t>*-]*video(?:[ \t]+for[ \t]+[^\s:=]+)?\**[ \t]*[:=–—-][ \t*]*blender\b/im.test(markdown);

/** The ways an idea says that the film is to be made in Blender, the program: "a Blender film", "Blender, cute style", "made in
 *  Blender", "use Blender". The word alone is not enough: a kitchen blender has an article before it ("in the blender") or does
 *  something ("the blender films everyone"). */
const BLENDER_FILM = [
  /\bblender[ -]+(?:made[ -]+)?(?:3d[ -]+)?(?:animated[ -]+)?(?:film|movie|reel|video|animation|cartoon|short[ -]+film|style)\b/i,
  /\bblender[ ]*[,:(–-][ ]*(?:in[ ]+)?(?:the[ ]+|a[ ]+)?[\w-]+[ ]+(?:style|look)\b/i,
  /\bvideo:[ *]*blender\b/i,
  // the name with its capital, right after the word: no article
  /\b(?:in|with|on|by|using|use|uses|via)[ ]+(?:Blender|BLENDER)\b/,
  // the same in small letters, when it is a film that is made
  /\b(?:film|movie|reel|video|cartoon|3d|animat\w*|render\w*|mak(?:e|ing) (?:it|this|that))\b[^.!?\n]{0,30}\b(?:in|with|using)[ ]+blender\b/i,
];
/** The same in Bulgarian, the program's name in either alphabet: "блендър филм", "филм в Blender", "видео, направено на
 *  блендър". The kitchen's has its article ("блендерът", "в блендера") or is what somebody cooks or argues with ("с блендър"). */
const BG_NAME = String.raw`(?:blender|бленд[еъ]р(?:ск\p{L}+)?)(?!\p{L})`;
const BG_FILM = String.raw`(?:филм(?:че|а|ът)?|видео(?:то|клип)?|клип(?:че)?|анимация(?:та)?|мултфилм(?:че)?|рийлс?|рилс?|film|movie|reel|video)(?!\p{L})`;
const BG_MADE = String.raw`(?:напра\p{L}+|прав\p{L}+|рендер\p{L}+|аним\p{L}+|създад\p{L}+|изработ\p{L}+)`;
const BLENDER_FILM_BG = [
  String.raw`(?<!\p{L})${BG_NAME}[ -]+(?:3[dд][ -]+)?(?:(?:анимацион|кратк|къс|кратък)\p{L}*[ ]+)?${BG_FILM}`,
  String.raw`(?<!\p{L})${BG_FILM}[ ]+(?:в|във|на|чрез)[ ]+${BG_NAME}`,
  String.raw`(?<!\p{L})${BG_FILM},?[ ]+(?:\p{L}+[ ]+)?${BG_MADE}[ ]+(?:\p{L}+[ ]+)?(?:в|във|на|с|със|чрез)[ ]+${BG_NAME}`,
  String.raw`(?<!\p{L})${BG_MADE}[ ]+(?:(?:го|я|ми|ни|това|филма|видеото|изцяло)[ ]+)+(?:в|във|на)[ ]+${BG_NAME}`,
  String.raw`(?<!\p{L})(?:в|във|на|с|със|чрез|през|използвай|ползвай)[ ]+blender(?!\p{L})`,
  String.raw`(?<!\p{L})${BG_NAME}[ ]*[,:(–-][ ]*(?:\p{L}+[ ]+стил|стил[ ]+\p{L}+)`,
].map((re) => new RegExp(re, 'iu'));
const BG_NOT = new RegExp(String.raw`(?<!\p{L})(?:не|без|вместо|никакъв)(?!\p{L})[^.,;:!?\n]{0,24}${BG_NAME}[^.,;:!?\n]*`, 'giu');
/** Whether an idea asks for a film made in Blender (newFilm.ts firstMessage), in English or Bulgarian. "Not a Blender film" does not. */
export const asksForBlender = (idea: string): boolean => {
  const said = idea.replace(/\b(?:not|no|never|without|instead of|isn['’]t|don['’]t)\b[^.,;:!?\n]{0,24}\bblender\b[^.,;:!?\n]*/gi, '').replace(BG_NOT, '');
  return [...BLENDER_FILM, ...BLENDER_FILM_BG].some((re) => re.test(said));
};

/** The words after a line that starts as a Video line but is not one. */
const NOT_A_LINE = 'does not read as a Video line ("- Video: Blender, style <id>" or "- Video for S3: Higgsfield"); the line is ignored';

const isBackend = (x: string): x is VideoBackend => (VIDEO_BACKENDS as readonly string[]).includes(x);
/** A route, its style only when it has one. */
const route = (backend: VideoBackend, style?: string): SceneVideo => ({ backend, ...(style !== undefined ? { style } : {}) });

/** A film's voices route: "- Voices: fal" or "- Voices: Higgsfield" in the brief (bullet, quote and bold tolerated),
 *  case-blind. The studio's twin is VOICES_LINE in studio/tools/voices/fal_tts.py, character for character. */
export const VOICES_LINE = String.raw`^[ \t>*-]*voices\**[ \t]*:[ \t*]*(fal|higgsfield)\b`;
export type VoicesRoute = 'fal' | 'higgsfield';

/** The brief's Voices line, the first that reads; undefined without one. */
export function briefVoices(markdown: string): VoicesRoute | undefined {
  return new RegExp(VOICES_LINE, 'im').exec(markdown)?.[1].toLowerCase() as VoicesRoute | undefined;
}

/** Whether a film's voices are made on fal.ai: its Voices line, else its route (a Blender film's are). The one rule the
 *  app keeps; the studio's is fal_tts.voice_backend. */
export const voicesOnFal = (s: { video?: FilmVideo; voices?: VoicesRoute }): boolean => (s.voices ? s.voices === 'fal' : s.video?.backend === 'blender');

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

/** The film's video route from its brief; undefined when the brief has no Video line that reads (a Higgsfield film, as
 *  before). A line that starts as a Video line but reads as neither is a warning, and ignored. A bad line is a warning
 *  to `warn` and leaves the film (or the scene) on Higgsfield; "Video: Blender" with no style stays Blender, with a
 *  warning. The first film line counts, and the first line of each scene (its id as its folder is named), good or bad;
 *  a later one is only a warning. */
export function briefVideo(markdown: string, warn?: (msg: string) => void): FilmVideo | undefined {
  const films = [...markdown.matchAll(new RegExp(FILM_VIDEO_LINE, 'gim'))];
  const sceneLines = [...markdown.matchAll(new RegExp(SCENE_VIDEO_LINE, 'gim'))];
  const say = (msg: string): void => warn?.(msg);
  const read = new Set([...films, ...sceneLines].map((m) => m.index));
  for (const m of markdown.matchAll(new RegExp(ANY_VIDEO_LINE, 'gim'))) {
    if (!read.has(m.index)) say(`Video: "${m[0].replace(/^[ \t]+|[ \t\r]+$/g, '')}" ${NOT_A_LINE}`);
  }
  if (!films.length && !sceneLines.length) return undefined;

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
