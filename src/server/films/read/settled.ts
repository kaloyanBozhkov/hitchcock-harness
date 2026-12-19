// The cards the user's own edit probably settled (the rule: components/feed/settled.ts). Reads the film's cut
// in time: the working cut's steps (harness/cut-history.json and harness/cut-states/<hash>.json.gz, up to the step the
// film is at now), else the saved versions (cut/v<n>.json with their times). Read only. A state's takes are kept by its
// hash (a snapshot never changes), a version's by its file and time, so a film read again costs a stat or two.
// Only when a card could be caught (it still asks, offers takes by their files, has a time) is anything read at all.
import { promises as fs } from 'node:fs';
import path from 'node:path';
import { gunzipSync } from 'node:zlib';
import type { FeedCard, TimelineVersionRef } from '../../types';
import { offeredTakes, probablySettled, takeKeyOf, type CutPoint } from '@/components/feed/settled';

const kept = new Map<string, ReadonlySet<string>>();
const keep = (k: string, v: ReadonlySet<string>) => { kept.set(k, v); if (kept.size > 4000) kept.delete(kept.keys().next().value!); return v; };

/** The takes a cut's content uses: its video clips' files, as take keys. */
function takesOf(c: unknown): ReadonlySet<string> {
  const out = new Set<string>();
  const tracks = (c as { tracks?: { kind?: string; clips?: { src?: string }[] }[] })?.tracks;
  for (const t of Array.isArray(tracks) ? tracks : []) {
    if (t?.kind !== 'video' || !Array.isArray(t.clips)) continue;
    for (const cl of t.clips) { const k = takeKeyOf(cl?.src); if (k) out.add(k); }
  }
  return out;
}

const could = (c: FeedCard): boolean => !!c.ask && !c.ask.answer && !c.ask.progress && (c.ask.kind === 'pick' || c.ask.kind === 'yes') && !!c.date && offeredTakes(c).length > 0;

/** The cut's states from the last one at or before `from` (ISO) to now, oldest first; [] when none can be read. */
export async function cutPoints(dir: string, from: string, versions: TimelineVersionRef[] = []): Promise<CutPoint[]> {
  const fromMs = Date.parse(from);
  const raw = await fs.readFile(path.join(dir, 'harness/cut-history.json'), 'utf8').catch(() => undefined);
  let h: { at?: number; steps?: { at: string; by?: string; state: string }[] } | undefined;
  try { h = raw ? JSON.parse(raw) : undefined; } catch { h = undefined; }
  if (h && Array.isArray(h.steps) && h.steps.length && typeof h.at === 'number') {
    const steps = h.steps.slice(0, h.at + 1);
    let i0 = 0;
    for (let i = 0; i < steps.length; i++) if (Date.parse(steps[i].at) <= fromMs) i0 = i;
    const out: CutPoint[] = [];
    for (const st of steps.slice(i0)) {
      if (!/^[0-9a-f]{16}$/.test(st.state ?? '')) return [];
      let takes = kept.get(`s:${st.state}`);
      if (!takes) {
        const buf = await fs.readFile(path.join(dir, 'harness/cut-states', `${st.state}.json.gz`)).catch(() => undefined);
        if (!buf) return [];   // a missing snapshot: the history cannot be followed, nothing is said
        try { takes = keep(`s:${st.state}`, takesOf(JSON.parse(gunzipSync(buf).toString('utf8')))); } catch { return []; }
      }
      out.push({ at: st.at, by: st.by, takes });
    }
    return out;
  }
  // no working cut yet: the saved versions (who saved each is the version's own `by`)
  const vs = versions.filter((v) => /^v\d+$/.test(v.version) && !Number.isNaN(Date.parse(v.at)));
  let i0 = 0;
  for (let i = 0; i < vs.length; i++) if (Date.parse(vs[i].at) <= fromMs) i0 = i;
  const out: CutPoint[] = [];
  for (const v of vs.slice(i0)) {
    const k = `v:${dir}:${v.version}:${v.at}`;
    let takes = kept.get(k);
    if (!takes) {
      const t = await fs.readFile(path.join(dir, 'cut', `${v.version}.json`), 'utf8').catch(() => undefined);
      if (!t) return [];
      try { takes = keep(k, takesOf(JSON.parse(t))); } catch { return []; }
    }
    out.push({ at: v.at, by: v.by, takes });
  }
  return out;
}

/** Marks each card that asks and that the user's edit probably settled (FeedCard.settledBy). */
export async function markSettled(dir: string, cards: FeedCard[], versions?: TimelineVersionRef[]): Promise<void> {
  const open = cards.filter(could);
  if (!open.length) return;
  const from = open.map((c) => c.date!).sort()[0];
  const points = await cutPoints(dir, from, versions);
  if (points.length < 2) return;
  for (const c of open) {
    const s = probablySettled(c, points);
    if (s) c.settledBy = s;
  }
}
