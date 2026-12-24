// Whether a model's approved version may go into a film. An approval in meta.json is not enough, since anything on this Mac
// can write one: the model's last press of Approve must be for that version with those files (click.ts), the files must
// still be as they were handed in, and the model must not be discarded. models.ts's and model.py's `castable` and
// `approved` say only what meta.json says; whatever casts a model (#39) asks here.
import { getModel, handedInAs, isDiscarded, notAsHandedIn, type ModelEntry } from '../library/models';
import { clicks, pressBehind, type ApprovalLine, type Behind } from './click';

/** `why`: what stands in the way, in words that follow "Not ready: ". `noClick`: that the owner's last press is not
 *  behind it, which approving the version once more mends. */
export interface Ready { ready: boolean; why?: string; noClick?: boolean }

const NO_CLICK: Record<Exclude<Behind, 'yes'>, (v: number) => string> = {
  never: (v) => `the app has no click of yours for the approval of v${v}`,
  'other version': (v) => `the last version you approved with your own click was not v${v}`,
  'other files': (v) => `v${v} has other files now than when you approved it`,
};

/** Whether the owner's last press is behind the approved version; undefined when nothing is approved. */
export const behindOf = (m: ModelEntry, pressed: ApprovalLine[]): Behind | undefined =>
  (m.approved === null ? undefined : pressBehind(m.meta.id, m.approved, handedInAs(m, m.approved), pressed));

export async function readyOf(m: ModelEntry, pressed: ApprovalLine[]): Promise<Ready> {
  const behind = behindOf(m, pressed);
  if (m.approved === null || behind === undefined) return { ready: false, why: 'no version is approved' };
  const changed = await notAsHandedIn(m, m.approved);
  if (changed) return { ready: false, why: `v${m.approved} is not what was approved: ${changed}` };
  if (behind !== 'yes') return { ready: false, why: NO_CLICK[behind](m.approved), noClick: true };
  if (isDiscarded(m.meta)) return { ready: false, why: 'the model is discarded' };
  return { ready: true };
}

/** The same for a library id, read afresh; undefined for no such model. */
export async function castReady(id: string): Promise<(Ready & { v: number | null }) | undefined> {
  const m = await getModel(id);
  return m && { v: m.approved, ...(await readyOf(m, await clicks())) };
}
