// The Finish page's 1080p card by what made the cut's takes (FinishInfo.video, sorted by the one rule, lib/paidWork.ts).
// Seedance takes are 480p drafts, made again at 1080p for credits; Blender's are rendered on this computer, full size from
// the start, so what is left for them is Render master, on the Edit page, and one that is not full size is rendered again
// in Blender. A take with nothing on record is asked about. The paid ask names the takes known to be Higgsfield's, and
// says to render the master only when nothing else is left to do. No `video`: a film with no sign of Blender, its words
// as they always were. Pure: the page draws it, scripts/finish-blender-test.ts holds the words.
import type { FinishInfo, FinishTake } from '@/server/films/read/finish';
import { UNKNOWN_MAKER } from '@/lib/paidWork';

/** `button`: the words on it; `label` the chip's, `text` what Alma is told. */
export interface FinishAsk { id: string; button: string; label: string; text: string }
export interface FinishPlan {
  /** `higgsfield`: no sign of Blender; `mixed`: some of the takes are Higgsfield's; else none is known to be:
   *  `blender`: every take is Blender's (or there is none yet); `unknown`: nothing says what made some. */
  kind: 'higgsfield' | 'mixed' | 'blender' | 'unknown';
  /** The line under the card's title. */
  sub: string;
  /** How the takes are made full size, one line a maker. */
  routes: { name: string; line: string }[];
  /** Blender's takes that are not full size, and every take with nothing on record, with what to say beside each. */
  open: { name: string; why: string }[];
  /** Alma's word at the top of the page, when it is not the step's own. */
  intro?: 'blender' | 'mixed' | 'unknown' | 'full';
  /** The 1080p in Seedance 2.5; the ask to render Blender's takes again, at no cost; the ask about the ones with no record. */
  make?: FinishAsk;
  again?: FinishAsk;
  record?: FinishAsk;
  /** Every take is full size: the ask for the master, for the phone, whose Edit page has no Render master. */
  master?: FinishAsk;
  /** What the master waits for, on a film with no paid work left. */
  waits?: string;
}

export const REDO = 'render again in Blender';

const names = (xs: string[]) => (xs.length <= 1 ? xs.join('') : `${xs.slice(0, -1).join(', ')} and ${xs[xs.length - 1]}`);
const of = (ts: FinishTake[]) => ts.map((t) => t.name);
const small = (ts: FinishTake[]) => of(ts.filter((t) => !t.full));

/** `cut`: the cut as the page names it ("cut v3"); `hasMaster`: there is a master already; `settled`: the film went out,
 *  so nothing is asked. */
export function finishPlan(video: FinishInfo['video'], cut: string, o: { hasMaster?: boolean; settled?: boolean } = {}): FinishPlan {
  const { settled } = o;
  const render = o.hasMaster ? `Render ${cut} again` : `Render the 1080p master of ${cut}`;
  if (!video) {
    return {
      kind: 'higgsfield', sub: settled ? 'Seedance 2.5' : 'Seedance 2.5 · per take, on your word',
      routes: [{ name: 'Seedance 2.5', line: 'per take, on your word' }], open: [],
      make: { id: 'finish:1080', button: render, label: `Make the 1080p · ${cut}`, text: `Make the 1080p of ${cut} with Seedance 2.5: finalize each take at 1080p, then render the master.` },
    };
  }
  const { blender, higgsfield, unknown } = video;
  const kind = higgsfield.length ? 'mixed' : unknown.length ? 'unknown' : 'blender';
  const paid = small(higgsfield), redo = small(blender), ask = small(unknown);
  // the master waits while any other take is left to do, or a scene has no take in the cut
  const left = redo.length + ask.length > 0 || !!video.planned;
  const rest = [...of(blender), ...of(unknown)];
  const one = (xs: string[], a: string, b: string) => (xs.length === 1 ? a : b);
  const what = paid.length > 3 ? `${paid.length} takes` : names(paid);
  const none = !blender.length && !higgsfield.length && !unknown.length;
  return {
    kind,
    sub: kind === 'blender' ? 'Blender · on this computer, no credits' : kind === 'unknown' ? (ask.length ? 'We don’t know yet what made some takes' : 'Not known what made some takes') : settled ? `Seedance 2.5${blender.length ? ' and Blender' : ''}` : `Seedance 2.5 per take, on your word${blender.length ? ' · Blender on this computer, no credits' : ''}`,
    routes: [
      ...(higgsfield.length ? [{ name: 'Seedance 2.5', line: paid.length ? `${paid.join(', ')} · per take, on your word` : 'takes full size already' }] : []),
      ...(blender.length ? [{ name: 'Blender', line: redo.length ? `${blender.length - redo.length} of ${blender.length} takes full size` : 'takes full size already' }] : none ? [{ name: 'Blender', line: 'takes come full size, no credits' }] : []),
    ],
    open: [...redo.map((name) => ({ name, why: REDO })), ...unknown.map((t) => ({ name: t.name, why: t.full ? `Full size · ${UNKNOWN_MAKER}` : UNKNOWN_MAKER }))],
    // Blender's words only when nothing is unknown
    ...(unknown.length ? { intro: ask.length || paid.length || redo.length ? 'unknown' as const : 'full' as const } : kind === 'blender' ? { intro: 'blender' as const } : blender.length ? { intro: 'mixed' as const } : {}),
    ...(paid.length ? { make: {
      id: 'finish:1080', button: left ? `Make the 1080p of ${what}` : render, label: `Make the 1080p · ${left ? what : cut}`,
      text: `Make the 1080p of ${names(paid)} with Seedance 2.5 for ${cut}: finalize ${one(paid, 'that take', 'each of those takes')} at 1080p, ${left ? 'and nothing else yet: the master waits for the other takes.' : 'then render the master.'}${rest.length ? ` Leave ${names(rest)} out of every paid job.` : ''}`,
    } } : {}),
    ...(redo.length ? { again: { id: 'finish:blender', button: `Ask Alma to render ${one(redo, 'it', 'them')} again in Blender`, label: `Render again in Blender · ${cut}`, text: `Render ${names(redo)} again in Blender at full size (1080p) for ${cut}: on this computer, no credits.` } } : {}),
    ...(ask.length ? { record: { id: 'finish:record', button: `Ask Alma what made ${ask.length === 1 ? ask[0] : 'them'}`, label: `What made ${one(ask, 'it', 'them')} · ${cut}`, text: `Nothing on record says what made ${names(ask)} in ${cut}. Find out, write it in ${one(ask, 'the take’s record', 'each take’s record')} and tell me. Start no video job for ${one(ask, 'it', 'them')}.` } } : {}),
    ...(video.cut && !paid.length && !left ? { master: { id: 'finish:master', button: 'Ask Alma to render the master', label: `Render master · ${cut}`, text: `Render the master of ${cut} from its takes as they are: every one is full size, so no take is made again.` } } : {}),
    ...(paid.length ? {} : { waits: redo.length + ask.length ? 'It waits for the takes above' : video.planned || !video.cut ? 'It is rendered once every scene’s take is in the cut' : 'Render it from the cut as it is' }),
  };
}
