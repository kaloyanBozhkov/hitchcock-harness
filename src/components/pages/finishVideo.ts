// The Finish page's 1080p card by what made the cut's takes (FinishInfo.video). Seedance takes are 480p drafts, made again
// at 1080p for credits; Blender's are rendered on this computer, full size from the start, so they never go to a paid
// job: what is left for them is Render master, on the Edit page, and a take that is not full size is rendered again in
// Blender. With both kinds in the cut, the paid ask names Higgsfield's takes only. No `video`: a Higgsfield film, its
// words as they always were. Pure: the page draws it, scripts/finish-blender-test.ts holds the words.
import type { FinishInfo, FinishTake } from '@/server/films/read/finish';

export interface FinishAsk { id: string; label: string; text: string }
export interface FinishPlan {
  /** `blender`: nothing in the cut can go to a paid job. */
  kind: 'higgsfield' | 'mixed' | 'blender';
  /** The takes still to make at 1080p in Seedance 2.5, and Blender's to render again: their names. */
  paid: string[];
  redo: string[];
  /** The line under the card's title. */
  sub: string;
  /** What Blender's takes are, in one line; absent on a Higgsfield film. */
  blender?: string;
  /** The ask for the 1080p in Seedance 2.5: only while a Higgsfield take needs it. */
  make?: FinishAsk;
  /** The ask to render Blender's takes again, at no cost. */
  again?: FinishAsk;
  /** Every take is full size: the ask for the master, for the phone, whose Edit page has no Render master. */
  master?: FinishAsk;
}

const names = (xs: string[]) => (xs.length <= 1 ? xs.join('') : `${xs.slice(0, -1).join(', ')} and ${xs[xs.length - 1]}`);
const of = (ts: FinishTake[]) => ts.map((t) => t.name);

/** `cut`: the cut as the page names it ("cut v3"); `settled`: the film went out, so nothing is asked. */
export function finishPlan(video: FinishInfo['video'], cut: string, settled = false): FinishPlan {
  const make = (text: string): FinishAsk => ({ id: 'finish:1080', label: `Make the 1080p · ${cut}`, text });
  if (!video) {
    return {
      kind: 'higgsfield', paid: [], redo: [], sub: settled ? 'Seedance 2.5' : 'Seedance 2.5 · per take, on your word',
      make: make(`Make the 1080p of ${cut} with Seedance 2.5: finalize each take at 1080p, then render the master.`),
    };
  }
  const kind = video.higgsfield.length ? 'mixed' : 'blender';
  // before a cut the sizes are not known: a Higgsfield scene will need its 1080p, a Blender one comes full size
  const paid = of(video.higgsfield.filter((t) => !t.full));
  const redo = of(video.blender.filter((t) => t.full === false));
  const known = video.blender.some((t) => t.full !== undefined);
  const mine = names(of(video.blender));
  return {
    kind, paid, redo,
    sub: kind === 'blender' ? 'Blender · on this computer, no credits' : settled ? 'Seedance 2.5 and Blender' : 'Seedance 2.5 per take, on your word · Blender on this computer, no credits',
    blender: !known ? 'takes come full size, no credits' : redo.length ? `${video.blender.length - redo.length} of ${video.blender.length} takes full size` : 'takes full size already',
    ...(paid.length ? { make: make(`Make the 1080p of ${cut} with Seedance 2.5 for ${names(paid)} only: finalize each of those takes at 1080p, then render the master. Blender made ${mine}: leave ${video.blender.length === 1 ? 'it' : 'them'} out of every paid job.`) } : {}),
    ...(redo.length ? { again: { id: 'finish:blender', label: `Render again in Blender · ${cut}`, text: `Render ${names(redo)} again in Blender at full size (1080p) for ${cut}: on this computer, no credits.` } } : {}),
    ...(known && !paid.length && !redo.length ? { master: { id: 'finish:master', label: `Render master · ${cut}`, text: `Render the master of ${cut} from its takes as they are: every one is full size, so no take is made again.` } } : {}),
  };
}
