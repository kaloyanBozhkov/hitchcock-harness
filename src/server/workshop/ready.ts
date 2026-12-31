// Whether a model's approved version may go into a film. An approval in meta.json is not enough, since anything on this Mac
// can write one: the model's last press of Approve, or the last approval an assistant made while the owner let it, must be for that version with those files (click.ts), the files must
// still be as they were handed in, and the model must not be discarded. models.ts's and model.py's `castable` and
// `approved` say only what meta.json says; whatever casts a model (#39) asks here.
// The default voice is answered apart, and never makes a version not ready: it is no file of a version, and a character
// without one can be cast (its film then chooses a voice). So a voice the owner did not choose with a click is left out,
// `voice.use` false, and the model goes into the film without it.
import { getModel, handedInAs, isDiscarded, madeForYou, notAsHandedIn, type ModelEntry, type ModelVoice } from '../library/models';
import { clicks, pressBehind, voiceClicks, type ApprovalLine, type Behind } from './click';
import { voiceNow, type VoiceReady } from './voice';

/** `why`: what stands in the way, in words that follow "Not ready: ". `noClick`: that the owner's last press is not
 *  behind it, which approving the version once more mends. */
export interface Ready { ready: boolean; why?: string; noClick?: boolean; /** Its files are not what was handed in: approving them again is refused, a new version mends it. */ changed?: boolean }

const NO_CLICK: Record<Exclude<Behind, 'yes'>, (v: number) => string> = {
  never: (v) => `the app has no click of yours for the approval of v${v}`,
  'other version': (v) => `the last version you approved with your own click was not v${v}`,
  'other files': (v) => `v${v} has other files now than when you approved it`,
};

/** Whether the owner's last press is behind the approved version; undefined when nothing is approved. */
export const behindOf = (m: ModelEntry, pressed: ApprovalLine[]): Behind | undefined =>
  (m.approved === null ? undefined : pressBehind(m.meta.id, m.approved, handedInAs(m, m.approved), pressed, madeForYou(m.meta) ? 'assistant' : 'owner'));

export async function readyOf(m: ModelEntry, pressed: ApprovalLine[]): Promise<Ready> {
  const behind = behindOf(m, pressed);
  if (m.approved === null || behind === undefined) return { ready: false, why: 'no version is approved' };
  const changed = await notAsHandedIn(m, m.approved);
  if (changed) return { ready: false, why: `v${m.approved} is not what was approved: ${changed}`, changed: true };
  if (behind !== 'yes') return { ready: false, why: behind === 'never' && madeForYou(m.meta) ? `the app has no record that you let ${madeForYou(m.meta)!.name} approve v${m.approved} for you` : NO_CLICK[behind](m.approved), noClick: true };
  if (isDiscarded(m.meta)) return { ready: false, why: 'the model is discarded' };
  return { ready: true };
}

/** What casting a model may take: its approved version when `ready`, and its default voice when `voice.use` (`voice.value`
 *  is what meta.json holds, whether it may be used or not; null when there is none). */
export interface CastReady extends Ready { v: number | null; voice: VoiceReady & { value: ModelVoice | null } }

/** The same for a library id, read afresh; undefined for no such model. */
export async function castReady(id: string): Promise<CastReady | undefined> {
  const m = await getModel(id);
  if (!m) return undefined;
  const now = await voiceNow(m, await voiceClicks());
  const voice = now ? { value: m.meta.voice ?? null, use: now.use, ...(now.why ? { why: now.why } : {}), ...(now.noClick ? { noClick: true } : {}) } : { value: null, use: false, why: 'It has no default voice yet.' };
  return { v: m.approved, ...(await readyOf(m, await clicks())), voice };
}
