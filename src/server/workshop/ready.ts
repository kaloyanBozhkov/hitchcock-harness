// Whether a model's approved version may go into a film. An approval in meta.json is not enough, since anything on this Mac
// can write one: it needs the owner's press behind it (click.ts), a version still as it was handed in, and a model that is
// not discarded. models.ts's and model.py's `castable` and `approved` say only what meta.json says; whatever casts a model
// (#39) asks here.
import { getModel, isDiscarded, notAsHandedIn, type ModelEntry } from '../library/models';
import { clicks, withoutClick, type ApprovalLine } from './click';

/** `why`: what stands in the way, in words that follow "Not ready: ". `noClick`: that nobody pressed the button, which
 *  approving the same version once more mends. */
export interface Ready { ready: boolean; why?: string; noClick?: boolean }

export async function readyOf(m: ModelEntry, pressed: ApprovalLine[]): Promise<Ready> {
  if (m.approved === null) return { ready: false, why: 'no version is approved' };
  const changed = await notAsHandedIn(m, m.approved);
  if (changed) return { ready: false, why: `v${m.approved} is not what was approved: ${changed}` };
  if (withoutClick(m.meta.id, m.meta.approvals, pressed).includes(m.approved)) return { ready: false, why: `the app has no click of yours for the approval of v${m.approved}`, noClick: true };
  if (isDiscarded(m.meta)) return { ready: false, why: 'the model is discarded' };
  return { ready: true };
}

/** The same for a library id, read afresh; undefined for no such model. */
export async function castReady(id: string): Promise<(Ready & { v: number | null }) | undefined> {
  const m = await getModel(id);
  return m && { v: m.approved, ...(await readyOf(m, await clicks())) };
}
