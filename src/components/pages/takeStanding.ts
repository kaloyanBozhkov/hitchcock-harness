// Where a take of a scene stands, and what comes before the first one, in the scene page's words. A scene Blender renders
// (`onBlender`) is made on this computer: nothing is sent, and no prompt comes first. The page asks `sceneWords` for all of it, by the
// scene's route. Pure; scripts/board-test.ts holds the words.
import { BLENDER_INTROS } from '@/components/intro/intros';
import { videoOf } from '@/lib/video';
import type { FilmState, TakeRef } from '@/server/types';
import { fmtDate } from '@/components/lib/format';

/** Where a take stands, in a word and a sentence: used wherever a take has no clip to show (13 Nov 2026: "no video
 *  file yet" said nothing). */
function takeStanding(t: TakeRef, onBlender: boolean): { word: string; tone: 'bad' | 'run' | 'warn' | 'ok' | 'idle'; detail: string } {
  if (t.path) {
    if (t.verdict === 'redo') return { word: 'Needs a redo', tone: 'warn', detail: t.finding ? `${t.finding}.` : 'Its check says it needs a redo.' };
    if (t.verdict === 'usable') return { word: 'Usable', tone: 'ok', detail: t.finding ? `${t.finding}.` : 'Its check says it is usable.' };
    if (t.verdict === 'good') return { word: 'Holds', tone: 'ok', detail: t.finding ? `${t.finding}.` : 'Its check found nothing to redo.' };
    return { word: 'Landed', tone: 'idle', detail: 'The clip is here. It has not been checked yet.' };
  }
  const free = t.cost?.credits === 0 ? ' It cost nothing.' : '';
  if (onBlender) {
    return t.stopped ? { word: 'Failed', tone: 'bad', detail: `Blender did not finish this take, so no clip was made.${free}${t.stoppedWhy ? ` What it said: ${t.stoppedWhy}.` : ''}` }
      : { word: 'Rendering', tone: 'run', detail: `Blender is making it on your own computer${t.date ? `, since ${fmtDate(t.date)}` : ''}. The clip appears here when it lands, in some minutes. If it takes much longer, ask Alma what became of it.` };
  }
  if (t.stopped === 'blocked') return { word: 'Blocked', tone: 'bad', detail: `The video service refused this take, so no clip was made.${free}${t.stoppedWhy ? ` Reason given: ${t.stoppedWhy}.` : ''}` };
  if (t.stopped === 'failed') return { word: 'Failed', tone: 'bad', detail: `The video service failed on this take, so no clip was made.${free}${t.stoppedWhy ? ` What it said: ${t.stoppedWhy}.` : ''}` };
  return { word: 'Rendering', tone: 'run', detail: `Sent to the video service${t.date ? ` on ${fmtDate(t.date)}` : ''}. The clip appears here when it lands. If it has been more than a few minutes, ask Alma what became of it.` };
}

/** A scene with no take. */
const noTakeYet = (onBlender: boolean): string => (onBlender
  ? 'No take yet. First you see a quick version with its sound; Blender makes the take once you say yes to it.'
  : 'No take yet. The prompt and the quote come first; nothing runs until you say go.');

/** The scene page's words for this scene: Alma's (none: the step's own), what stands where no take is (in the player,
 *  and in the list of takes below it), and a take's standing. */
export function sceneWords(s: Pick<FilmState, 'video'>, scene: string): { onBlender: boolean; intro?: string; none: string; noneBelow: string; standing: (t: TakeRef) => ReturnType<typeof takeStanding> } {
  const onBlender = videoOf(s, scene).backend === 'blender';
  return { onBlender, ...(onBlender ? { intro: BLENDER_INTROS.scene } : {}), none: noTakeYet(onBlender), noneBelow: noTakeYet(onBlender).replace(/^No take yet/, 'No takes yet'), standing: (t) => takeStanding(t, onBlender) };
}
