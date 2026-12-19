// When the release texts can start (the socials depend on the film's look and feel, which the first takes show):
// once the film has its first take with a video, cut or no cut. Read off the film state the app already holds (each
// scene's takes, a landed one has its `path`), so nothing is scanned for it. Pure: the route, the Release page, the
// flow step and scripts/release-test.ts import it.

type TakesLike = { scenes?: { takes: { path?: string }[] }[]; cut?: { current?: unknown } } | undefined;

/** The film has a take (or a pick-up) whose video landed. */
export const hasFirstTake = (s: TakesLike): boolean => !!s?.scenes?.some((sc) => sc.takes.some((t) => !!t.path));

/** The texts can start: the film has its first take, or a cut (a cut is made of takes; kept for a film whose cut came
 *  from outside the takes the app reads). */
export const textsCanStart = (s: TakesLike): boolean => !!s?.cut?.current || hasFirstTake(s);

/** The route's refusal of `{op: "start"}` on a film with neither. */
export const NO_TAKE = 'The film has no take yet: the texts can start once it has its first.';
/** The closed page's quiet line in its place. */
export const NO_TAKE_LINE = 'The texts can start once the film has its first take.';
