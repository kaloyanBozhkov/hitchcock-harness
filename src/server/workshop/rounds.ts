// When Alma asks how to go on instead of the next round starting: the one place of that rule.
import type { ModelEntry } from '../library/models';
import { ROUND_CAP } from '../../lib/workshop';

/** The rounds that count towards the cap: every round of the model, before an approval and after it. To start the count
 *  again at an approval, make this `m.meta.rounds.length - (m.approved ?? 0)` (round n makes v<n>). */
const counted = (m: ModelEntry): number => m.meta.rounds.length;

/** Another round needs the owner's yes. While a round is open there is no next one to ask about. */
export const capped = (m: ModelEntry): boolean => m.status !== 'draft' && counted(m) >= ROUND_CAP;
