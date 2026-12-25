// The film state as it goes to the browser, without what it carried twice (QC was 80% of a 3.4 MB state).
// The server keeps the whole state for its own readers; only the copy sent is slimmed, and the page puts back what the
// readers expect at once (fromWire), so no page reads a different shape:
// - qc: an entry's `latest` was its last round a second time: sent once (in `history`), linked again on the page;
//   older rounds' misses were the latest round's findings again (the critic carries them forward, with fixedIn): the
//   pages read only the round and score of older rounds (the score track) and the misses and answers of the latest; every round's
//   `inputs` (file and sha1 list) is read by no page.
// - spend lines: `more` (the reader's side channel) was `details` again, plus the row's place in spend.md; the pages read
//   `details` only.
// - the time (`updatedAt`) goes first in the JSON, so a state whose time alone changed is told in a few bytes on the
//   stream (src/server/films/stateStream.ts `stamp`) and the page puts the new time in its copy of the text (withStamp).
// Pure: the state route, the page (film.tsx) and scripts/state-wire-test.ts use it.
import type { FilmState, QCEntry, QCReport } from '@/server/types';

const made = new WeakMap<object, object>();

/** The copy of the state the browser gets: made once per state object (its JSON and id are cached on it). */
export function toWire<T extends FilmState>(s: T): T {
  const hit = made.get(s);
  if (hit) return hit as T;
  // the time first (Object.assign keeps the first place of a key it sets again)
  const out: T = Object.assign({ updatedAt: s.updatedAt }, s);
  if (s.qc) {
    const qc: Record<string, QCEntry> = {};
    for (const [k, e] of Object.entries(s.qc)) {
      // (a judged take's last look keeps its findings: it is shown when it is about the newest take, or when the newest report can't be read)
      const last = e.history.length - 1;
      const whole = (i: number): boolean => i === last || (!!e.history[i].grade && !e.history.slice(i + 1).some((r) => r.grade && r.take === e.history[i].take));
      const history = e.history.map((r, i): QCReport => ({ ...r, inputs: [], misses: whole(i) ? r.misses : [], ...(r.answers && !whole(i) ? { answers: [] } : {}) }));
      // `latest` is history's last: left out, linked again by fromWire
      qc[k] = { key: e.key, stage: e.stage, target: e.target, history } as QCEntry;
    }
    out.qc = qc;
  }
  if (s.spend?.lines?.length) {
    out.spend = { ...s.spend, lines: s.spend.lines.map((l) => { const { more: _more, ...rest } = l as typeof l & { more?: unknown }; return rest; }) };
  }
  made.set(s, out);
  return out;
}

/** The state as the pages read it, from what toWire sent (in place: the object was just parsed). */
export function fromWire<T extends FilmState>(s: T): T {
  if (s.qc) for (const e of Object.values(s.qc)) if (!e.latest && e.history?.length) e.latest = e.history[e.history.length - 1];
  return s;
}

/** The wire text with another time: `raw` must start with `{"updatedAt":"<old>"` (toWire puts it first); undefined
 *  when it does not (the page then reads the state). */
export function withStamp(raw: string, updatedAt: string): string | undefined {
  if (!raw.startsWith('{"updatedAt":"')) return undefined;
  const end = raw.indexOf('"', 14);
  if (end < 0) return undefined;
  return `{"updatedAt":${JSON.stringify(updatedAt)}${raw.slice(end + 1)}`;
}
