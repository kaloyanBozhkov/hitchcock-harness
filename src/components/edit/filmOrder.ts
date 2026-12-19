// The film's order of scenes, one rule for the placing engine, the Edit page and the take tool (a scene split off S2 and
// played between S2 and S3, with no clip in the cut, goes back there, never after the last scene by its id). Pure.
//   - the script's last "Play order:" sentence (two scenes or more), e.g. "Play order: S1, S2, S7, S3, S6, S4, S5.";
//   - else the cut's order of the scenes it plays, each other scene by id after the scene of the id before it that the
//     cut has (so a missing S4 goes after S3 wherever S3 plays), or at the head;
//   - a scene the sentence leaves out goes the same way, after the nearest scene by id it does name.
import type { Timeline } from '@/server/types';
import { withoutEarlierDrafts } from '@/lib/script-edit';

const natural = (a: string, b: string) => a.localeCompare(b, undefined, { numeric: true });

/** The scenes of a cut in the order they first play on its picture track (by `scene` or `takeRef.scene`). */
export function cutSceneOrder(tl: Pick<Timeline, 'tracks'> | undefined): string[] {
  const v = tl?.tracks?.find((t) => t.id === 'V1') ?? tl?.tracks?.find((t) => t.kind === 'video');
  const out: string[] = [];
  for (const c of [...(v?.clips ?? [])].sort((a, b) => a.at - b.at)) {
    const s = c.scene ?? c.takeRef?.scene;
    if (s && !out.includes(s)) out.push(s);
  }
  return out;
}

/** The play order of `ids` (see the head): every id once. */
export function playOrder(script: string, ids: string[], cutOrder: string[]): string[] {
  // not a "Play order:" of a draft kept under "## Earlier drafts" (the oldest is last there)
  const said = [...withoutEarlierDrafts(script).matchAll(/Play order:\s*([^.\n]+)/gi)].pop()?.[1];
  const fromScript = said ? [...new Set(said.match(/S\d+(?:\.\d+)?[A-Za-z]?/g) ?? [])].filter((s) => ids.includes(s)) : [];
  const base = fromScript.length >= 2 ? fromScript : [...new Set(cutOrder.filter((s) => ids.includes(s)))];
  const out = [...base];
  // the rest by id, each after the nearest earlier id already placed (or at the head)
  for (const s of ids.filter((x) => !base.includes(x)).sort(natural)) {
    const before = out.filter((x) => natural(x, s) < 0).sort(natural).pop();
    out.splice(before === undefined ? 0 : out.indexOf(before) + 1, 0, s);
  }
  return [...new Set(out)];
}
