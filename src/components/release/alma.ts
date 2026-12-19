// What a platform page gives Alma (Release, stage 2): the chip that carries the texts changed since she last read
// them, and the words of the two asks the pages send as the user's own message ("Ask Alma to read it", "Ask Alma to
// draft them"). Pure: the pages and scripts/release-test.ts import it. Nothing here is advice: what she does with a
// change is hers (recipes/release.md).
import type { Chip, TaskCard, ThreadEvent } from '@/server/types';
import { appName, fieldList, type Change } from './derive';
import { RELEASE_REL, type Platform, type ReleaseFinal } from './file';

/** The chip's id: one per platform, kept by its page while it has changes (it goes with every message until she
 *  has read them, and leaves with the page). */
export const editedChipId = (pid: string): string => `keep:release-edited:${pid}`;

const quote = (s: string) => (s ? `"${s.replace(/\n/g, ' / ')}"` : 'empty');

/** "Edited: TikTok caption" (one box, named as the page names it, ASKS 57) or "Edited: TikTok, 2 texts", with the old
 *  and new text of each box and the fields that changed in it. */
export function editedChip(film: string, p: Pick<Platform, 'id' | 'name'>, changes: Change[]): Chip {
  const name = appName(p);
  const label = changes.length === 1 ? `Edited: ${name} ${changes[0].label.toLowerCase()}` : `Edited: ${name}, ${changes.length} texts`;
  const ids = (c: Change) => { const xs = c.field.split(', '); return `${xs.length > 1 ? 'fields' : 'field'} ${xs.map((x) => `"${x}"`).join(', ')}`; };
  const lines = changes.map((c) => `- ${c.label} (${ids(c)}): was ${quote(c.was)}, now ${quote(c.now)}`);
  return {
    id: editedChipId(p.id),
    label,
    ref: `The user changed ${name}'s text since you last read it, in assets/films/${film}/${RELEASE_REL} (platform "${p.id}"):\n${lines.join('\n')}`,
  };
}

/** The user's message behind "Ask Alma to read it". */
export const readAsk = (p: Pick<Platform, 'name'>, changes: Change[]): string =>
  `Read what I changed in ${appName(p)}'s text: ${fieldList(changes.map((c) => c.label))}.`;

/** The user's message behind "Ask Alma to draft them" (a release with a final and no platforms yet). */
export const draftAsk = (film: string, final: Pick<ReleaseFinal, 'name' | 'version' | 'path'>): string =>
  `Draft the release texts. The final is ${final.name} (the master of ${final.version}, ${final.path}). The release file is assets/films/${film}/${RELEASE_REL}; recipes/release.md says how to start its platforms.`;

// ---- Naming the final asks for the texts: once the final is named, Alma starts drafting the text for every platform.
// Sent at the press as the user's own message, a chip carrying the request.

export const TEXTS_CHIP_ID = 'release:texts';
/** The chip's label: "Release texts · cut v12" (the final's cut version). */
export const textsLabel = (version: string): string => `Release texts · cut ${version}`;
/** The request the chip carries: the text for every platform for this final, in recipes/release.md's words. */
export const finalTextsAsk = (film: string, final: Pick<ReleaseFinal, 'name' | 'version' | 'path'>): string =>
  `I named the final: ${final.name} (the master of ${final.version}, ${final.path}). Draft the text for every platform for this final now. The release file is assets/films/${film}/${RELEASE_REL}; recipes/release.md ("Starting the platforms") says how to start its platforms.`;
/** The chip that goes to Alma right after the final is named, when the release file has no platforms (texts) yet. */
export const textsChip = (film: string, final: Pick<ReleaseFinal, 'name' | 'version' | 'path'>): Chip & { command: string } =>
  ({ id: TEXTS_CHIP_ID, label: textsLabel(final.version), ref: final.path, command: finalTextsAsk(film, final) });
/** Send the texts' ask after naming this final? Only when the file has no platforms yet (texts for any final stay: a
 *  changed final with texts sends nothing) and the final really changed (naming the same master again changes nothing). */
export const wantsTexts = (file: { platforms: unknown[]; final?: unknown }, said?: string): boolean =>
  !!file.final && file.platforms.length === 0 && !/^The final is already/.test(said ?? '');

// ---- Starting the texts before the final (the release page can be worked on at any point once the takes are in).
// "Start the texts now"
// starts the release file with no final and asks Alma at once, as the user's own message with the chip below.

/** The chip's label when the texts are asked for before there is a final. */
export const EARLY_TEXTS_LABEL = 'Release texts · no final yet';
/** The user's message behind "Start the texts now" (and "Ask Alma to draft them" on a release with no final): she drafts
 *  from the cut, the script and the story. `cut`: the cut's version now ("v12"), when the film has one; with none (the
 *  texts start from the first take) she drafts from the takes so far, the script and the story. */
export const draftAskEarly = (film: string, cut?: string): string =>
  `Draft the release texts now, before the final. ${cut
    ? `There is no final yet: draft them from the cut (${cut}), the script and the story.`
    : 'There is no final and no cut yet: draft them from the takes so far, the script and the story.'} The release file is assets/films/${film}/${RELEASE_REL}, started without a final; recipes/release.md ("Before the final") says what you may write before one.`;
/** The chip that goes with it (the same id as the final's texts ask, so the pages know the texts were asked for). */
export const earlyTextsChip = (film: string, cut?: string): Chip & { command: string } =>
  ({ id: TEXTS_CHIP_ID, label: EARLY_TEXTS_LABEL, ref: `assets/films/${film}/${RELEASE_REL}`, command: draftAskEarly(film, cut) });

// ---- The final named on a release whose texts were written before it: Alma is told once, at the press,
// to read them again against the final; nothing is drafted from nothing, nothing the user picked or typed changes.

export const RECHECK_CHIP_ID = 'release:recheck';
/** "Re-read the texts · cut v12". */
export const recheckLabel = (version: string): string => `Re-read the texts · cut ${version}`;
export const recheckAsk = (film: string, final: Pick<ReleaseFinal, 'name' | 'version' | 'path'>): string =>
  `I named the final: ${final.name} (the master of ${final.version}, ${final.path}). The texts were drafted before it: re-read them against the final, its length and the thumbnail times (give each of your thumbnail options its time in the final now). Keep every pick and every text of mine. The release file is assets/films/${film}/${RELEASE_REL}; recipes/release.md ("When the final is named") says what to do.`;
export const recheckChip = (film: string, final: Pick<ReleaseFinal, 'name' | 'version' | 'path'>): Chip & { command: string } =>
  ({ id: RECHECK_CHIP_ID, label: recheckLabel(final.version), ref: final.path, command: recheckAsk(film, final) });
/** Tell Alma to re-read the texts after naming this final? Only for the first final of a release that already has
 *  platforms (texts written before any final); a final changed later sends nothing, as before. */
export const wantsRecheck = (file: { platforms: unknown[]; final?: { before?: unknown[] } }, said?: string): boolean =>
  !!file.final && file.platforms.length > 0 && !file.final.before?.length && !/^The final is already/.test(said ?? '');

/** Alma is drafting the texts for the final: the release has a final and no platforms, the thread holds the user's
 *  "Release texts · cut <the final's version>" ask, and her turn after it has not ended, or a release task of hers is
 *  live. Her turn ending without texts lets the step read "no texts yet" again (the Release page can ask again).
 *  `early`: a release with no final, asked with "Release texts · no final yet". */
export function textsAsked(events: ThreadEvent[], tasks: TaskCard[], release: { final?: { version: string }; platforms: number; early?: boolean } | undefined,
  /** The whole thread's asks (useThread's facts.textsAsks: label → answered), for an ask older than the events held. */
  older?: Record<string, boolean>): boolean {
  const v = release?.final?.version;
  if (!release || release.platforms > 0 || (!v && !release.early)) return false;
  const label = v ? textsLabel(v) : EARLY_TEXTS_LABEL;
  let i = -1;
  for (let k = events.length - 1; k >= 0 && i < 0; k--) {
    const e = events[k];
    if (e.kind === 'user' && e.context?.selected?.some((c) => c.id === TEXTS_CHIP_ID && c.label === label)) i = k;
  }
  // an ask older than the part of the thread the page holds: the server's facts say whether a result followed it
  if (i < 0 && !(older && label in older)) return false;
  if (tasks.some((t) => (t.state === 'running' || t.state === 'queued') && /release|texts?\b|caption/i.test(t.title))) return true;
  if (i < 0) return !older![label];
  return !events.slice(i + 1).some((e) => e.kind === 'result');
}

/** The line Alma's next turn reads after the user picks which file goes out, as the route switch tells her. */
export function postsChip(final: ReleaseFinal, film: string): Chip {
  const itself = final.posts === 'final';
  return {
    id: 'release:posts',
    label: itself ? 'Posts the final itself' : 'Posts the smaller file',
    ref: itself
      ? `The user chose to post the final itself (${final.path}), not its smaller file: final.posts is "final" in assets/films/${film}/social/release.json. From now on the asks name the final; a platform already asked keeps the file of its ask.`
      : `The user chose to post the smaller file of the final (${final.companions.post?.path}): final.posts is "smaller" in assets/films/${film}/social/release.json. The app's render queue makes it if it is not made yet (nothing is spent); the asks wait for it and then name it. A platform already asked keeps the file of its ask.`,
  };
}
