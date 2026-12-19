// A take's full-size job. Alma writes `<G>-take<N>-1080p.jobid` beside a take when she sends its
// full-size finalize (the take redone in Seedance at 1080p), and `<G>-take<N>-1080p-up.jobid` for an upscale pass; the
// file it makes lands beside it as `<G>-take<N>-1080p.mp4` / `…-1080p-up.mp4` (the names server/edit/fullsize.ts
// treats as a take's full-size file). Such a job file is NOT a take: it is that take's full-size job, running while its
// file is not there complete (server/edit/complete.ts, the rule the Edit page uses), done once it is. Before this the
// scenes reader read every `*.jobid` as a take, so "take1-1080p" showed as a take rendering forever, in the thread's
// running list, the Scenes step's "running" and the Takes views.
// Pure: the reader (server/films/read/scenes.ts) and the words (shell/inFlight.ts, lib/flow.ts) share it.

export type FullPass = 'seedance' | 'upscale';

/** A job file's name, without its scene or pick-up prefix and `.jobid` ("take1-1080p", "grey-take2-1080p-up"), read
 *  as a full-size job: the take it is for ("take1") and the pass. Anything else (a take's own "take1") is not one. */
export function fullJobOf(stem: string): { take: string; pass: FullPass } | undefined {
  const m = /^((?:(?:grey|seedance|genjutsu)-)?take\w*?)-1080p(-up)?$/.exec(stem);
  return m ? { take: m[1], pass: m[2] ? 'upscale' : 'seedance' } : undefined;
}

/** The full-size file a full-size job makes, beside its job file: "S2-take1-1080p.jobid" → "S2-take1-1080p.mp4". */
export const fullFileOf = (jobFile: string): string => jobFile.replace(/\.jobid$/, '.mp4');

/** How a running full-size job is said: "full size, Seedance", "full size, upscale". */
export const fullPassWords = (pass: FullPass): string => (pass === 'upscale' ? 'full size, upscale' : 'full size, Seedance');

/** A full-size job sent this long ago with no file is no longer said to be running (as a take in flight, inFlight.ts). */
export const FULL_STALE_MS = 3 * 3600_000;

/** The takes whose full size is being made now, for a line ("S2 take 1, FIX-S6-shout · take 2: full size being made");
 *  nothing once every file landed, and nothing for one sent FULL_STALE_MS ago or more. */
export function fullBusyWords(scenes: { id: string; takes: { id: string; kind: 'take' | 'pickup'; fullFlights?: { at: string }[] }[] }[], now = Date.now()): string {
  const names: string[] = [];
  for (const sc of scenes) {
    for (const t of sc.takes) {
      const live = (t.fullFlights ?? []).some((f) => { const age = now - Date.parse(f.at); return !Number.isNaN(age) && age < FULL_STALE_MS; });
      if (live) names.push(t.kind === 'pickup' ? t.id : `${sc.id} ${t.id.replace(/take(\d)/, 'take $1').replace(/-/g, ' ')}`);
    }
  }
  return names.length ? `${names.join(', ')}: full size being made` : '';
}
