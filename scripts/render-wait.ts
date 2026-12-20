// npx tsx scripts/render-wait.ts --film <film> --version v<n> --kind proxy|master [--no-ask] [--limit <seconds>]
//
// Asks the app for a render of a saved version and waits until that request is finished, by a fixed rule, so Alma
// never writes her own wait loop (a loop that waited for "the master is there AND the marker is gone"
// waited its full nine minutes for a master made in one; the app never removes a marker, by design).
//
// It writes the empty marker cut/renders/v<n>.<kind>-requested (unless --no-ask: then it only waits), then reads what
// the app really writes when a render ends (render.ts `run`):
//   - the render's log section. The app appends one section per render to cut/renders/v<n>.log (a master made again:
//     v<n>-master-<k>.log) only when the render is over, after its files are in cut/renders/ and its record is in the
//     version: a header "== <kind> render of v<n> · <time it started>", then "done in N s → <files>", "FAILED: …" or
//     "CANCELLED …". A section that started after the ask is the answer. The marker is not a signal: it stays.
//   - a 480p that is there is the answer at once (the app makes it once; its file appears whole, by a rename).
//   - the app's own state of the version's renders, GET <app>/api/films/<film>/cut/render/v<n>, when the app answers:
//     queued or running means wait; when it shows neither some seconds after the ask (--grace) and no new section
//     came, the app took the ask without rendering: a master up to date is not made again (the one there is the
//     answer), a render that failed before in this app run is not tried again by a marker (its failure is the answer).
// Without the app (it does not answer) the files alone decide; nothing renders until the app runs again.
//
// Options:
//   --no-ask         do not write the marker; wait for the one there (its time is the ask), else from now
//   --limit <s>      how long to wait, in seconds (default 540: a master takes a few minutes; under a 10-minute tool call)
//   --app <url>      the running app (default $HARNESS_URL, else this app's address); only GET requests are sent
//   --grace <s>      seconds after the ask before "the app took it without rendering" is believed (default 15)
//   --repo <dir>     the film repo (default: the harness's, HARNESS_FILM_REPO)
// Prints one result. Exit: 0 done, 1 failed (or refused), 2 still running at the limit.
// A Done line for a render this run's ask did not make says so (madeByWords, keptWords): one that began
// before the ask, one that answers an older marker under --no-ask, the one there when the app made no new one.
import { promises as fs } from 'node:fs';
import path from 'node:path';
import { masterCleanRel, masterLogRel, masterNo, newestMaster } from '../src/components/edit/masters';

const args = process.argv.slice(2);
const flag = (k: string) => args.includes(`--${k}`);
const opt = (k: string): string | undefined => { const i = args.indexOf(`--${k}`); return i >= 0 ? args[i + 1] : undefined; };
const sleep = (ms: number) => new Promise((r) => setTimeout(r, ms));
const RENDERS = 'cut/renders';

function stop(why: string): never {
  console.log(`Refused: ${why}`);
  process.exit(1);
}

type Kind = 'proxy' | 'master';
interface Section { kind: Kind; version: string; at: number; file: string; done?: string[]; failed?: string; cancelled?: string }
interface ApiState { state?: string; path?: string; error?: string; percent?: number; finishedAt?: string; log?: string }

/** The finished render sections of a version's logs (render.ts run / appendLog / checkVersion). */
export function sections(text: string, file: string): Section[] {
  const out: Section[] = [];
  let cur: Section | undefined;
  for (const line of text.split('\n')) {
    if (line.startsWith('== ')) {
      const m = /^== (proxy|master) render of (v\d+)(?: \(made again: [^)]*\))? · (\d{4}-\d\d-\d\dT[\d:.]+Z)/.exec(line);
      cur = m ? { kind: m[1] as Kind, version: m[2], at: Date.parse(m[3]), file } : undefined;   // a render with options: not ours
      if (cur) out.push(cur);
      continue;
    }
    if (!cur) continue;
    const d = /^done in [\d.]+ s → (.+)$/.exec(line);
    if (d) cur.done = d[1].split(/ and |, /).map((s) => s.trim()).filter(Boolean);
    else if (line.startsWith('FAILED: ')) cur.failed = line.slice(8);
    else if (line.startsWith('CANCELLED')) cur.cancelled = line;
  }
  return out.filter((s) => s.done || s.failed || s.cancelled);
}

/** What the Done line adds about who made the render it answers with, so a master not made by this ask never reads as
 *  made now. `ask`: this run wrote the marker at `asked`; else (--no-ask) `marker` is the time of the marker there, if
 *  any. `began`: when the render that made it started (its log section); `waitStart`: when this run started. Empty when
 *  the render began after this run's own ask (it was made for it). */
export function madeByWords(o: { ask: boolean; asked: number; marker?: number; began: number; waitStart: number }): string {
  const iso = (ms: number) => new Date(ms).toISOString();
  if (o.ask) {
    if (o.began >= o.asked) return '';
    return ` (not made by this ask: its render began at ${iso(o.began)}, ${Math.max(1, Math.round((o.asked - o.began) / 1000))} s before the ask, and the app joined the ask to it. A full-size file that landed after it began is not in it: ask again now that it is done)`;
  }
  const what = o.marker !== undefined ? `it answers the marker of ${iso(o.marker)}` : 'there is no marker';
  return ` (no ask was written now (--no-ask): ${what}; its render began at ${iso(o.began)}${o.began < o.waitStart ? ', and was done before this wait started' : ''})`;
}

/** The Done line's words when the app took the ask without rendering and the master there is the answer. */
export function keptWords(o: { ask: boolean; marker?: number }): string {
  if (o.ask) return ' is up to date: the app made no new one, the one there is the answer';
  if (o.marker !== undefined) return ` is the one there: no ask was written now (--no-ask), and the app made no new one after the marker of ${new Date(o.marker).toISOString()}`;
  return ' is the one there: no ask was written now (--no-ask) and there is no marker, so the app was not asked for a new one';
}

async function main() {
  const waitStart = Date.now();
  const slug = opt('film');
  // a film is a folder name under assets/films/ (letters, digits and dashes): nothing above or beside it
  if (slug !== undefined && !/^[a-z0-9][a-z0-9-]{0,80}$/.test(slug)) stop(`--film ${JSON.stringify(slug)} is not a film's folder name (letters, digits and dashes).`);
  const version = opt('version');
  const kind = opt('kind') as Kind | undefined;
  if (!slug || !version || !kind) stop('say --film <film> --version v<n> --kind proxy|master.');
  if (!/^v\d+$/.test(version)) stop(`--version is like v12: "${version}" is not.`);
  if (kind !== 'proxy' && kind !== 'master') stop(`--kind is proxy or master: "${kind}" is not.`);
  const limit = Number(opt('limit') ?? 540);
  const grace = Number(opt('grace') ?? 15);
  if (!(limit > 0) || !(grace >= 0)) stop('--limit and --grace are seconds (a number).');
  const { harnessConfig, harnessUrl } = await import('../src/server/config');
  const app = (opt('app') ?? process.env.HARNESS_URL ?? harnessUrl()).replace(/\/+$/, '');
  const repo = path.resolve(opt('repo') ?? harnessConfig().filmRepo);
  const dir = path.join(repo, 'assets', 'films', slug);
  if (!(await fs.stat(dir).catch(() => undefined))?.isDirectory()) stop(`there is no film folder ${dir}.`);
  if (!(await fs.stat(path.join(dir, 'cut', `${version}.json`)).catch(() => undefined))) stop(`${slug} has no saved version ${version} (cut/${version}.json): render a version a taken drop named.`);
  const show = (rel: string) => path.join('assets/films', slug, rel);
  const abs = (rel: string) => path.join(dir, rel);
  const there = (rel: string) => fs.access(abs(rel)).then(() => true, () => false);
  const names = () => fs.readdir(abs(RENDERS)).catch(() => [] as string[]);
  const what = kind === 'proxy' ? `the 480p of ${version}` : `the master of ${version}`;
  const proxyRel = `${RENDERS}/${version}-proxy.mp4`;

  // the 480p is made once: one there is the answer, and nothing is asked
  if (kind === 'proxy' && (await there(proxyRel))) {
    console.log(`Done: ${what} is there (the app makes it once).\n  ${show(proxyRel)}`);
    process.exit(0);
  }

  const get = async <T>(url: string): Promise<T | undefined> => {
    try {
      const r = await fetch(url, { signal: AbortSignal.timeout(3000), headers: { accept: 'application/json' } });
      return r.ok ? ((await r.json()) as T) : undefined;
    } catch {
      return undefined;
    }
  };
  const stateUrl = `${app}/api/films/${encodeURIComponent(slug)}/cut/render/${version}`;
  const appState = async (): Promise<ApiState | undefined> => (await get<Record<string, ApiState>>(stateUrl))?.[kind] ?? undefined;
  // asking the app first also makes it watch the film's cut/ folder (routeFilm), so the marker is seen
  let answered = (await appState()) !== undefined;

  const marker = `${RENDERS}/${version}.${kind}-requested`;
  const masterBefore = newestMaster(await names(), version)?.path;
  let asked: number;
  const ask = !flag('no-ask');
  let markerAt: number | undefined;
  if (!ask) {
    const st = await fs.stat(abs(marker)).catch(() => undefined);
    markerAt = st?.mtimeMs;
    asked = st ? st.mtimeMs : Date.now();
  } else {
    await fs.mkdir(abs(RENDERS), { recursive: true });
    // a fresh file each time (an "add" for the app's watcher, as a first ask); the app never removes it itself
    await fs.rm(abs(marker), { force: true });
    asked = Date.now();
    await fs.writeFile(abs(marker), '');
  }
  const since = asked - 1000;   // the same clock: the log's times are the app's, on this machine

  const logFiles = async (): Promise<string[]> => {
    const own = kind === 'master' ? (await names()).filter((n) => n.startsWith(`${version}-master-`) && n.endsWith('.log')).map((n) => `${RENDERS}/${n}`) : [];
    return [masterLogRel(version), ...own];
  };
  const tail = async (rel: string, n = 15): Promise<string> => {
    const text = await fs.readFile(abs(rel), 'utf8').catch(() => '');
    return text.trimEnd().split('\n').slice(-n).map((l) => `  | ${l}`).join('\n');
  };
  const newSection = async (): Promise<Section | undefined> => {
    let best: Section | undefined;
    for (const rel of await logFiles()) {
      const text = await fs.readFile(abs(rel), 'utf8').catch(() => '');
      for (const s of sections(text, rel)) if (s.kind === kind && s.version === version && s.at >= since && (!best || s.at > best.at)) best = s;
    }
    return best;
  };
  const masterFiles = async (rel: string): Promise<string[]> => {
    const n = masterNo(rel)?.n ?? 1;
    const clean = masterCleanRel(version, n);
    return [rel, ...((await there(clean)) ? [clean] : [])];
  };
  const doneWith = (files: string[], note = ''): never => {
    console.log(`Done: ${what}${note}.\n${files.map((f) => `  ${show(f)}`).join('\n')}`);
    process.exit(0);
  };

  const t0 = Date.now();
  let quietSince: number | undefined;   // when the app last showed it neither queued nor running
  let last: ApiState | undefined;
  while (true) {
    const s = await newSection();
    if (s?.done) {
      const files = s.done.filter((f) => f.startsWith(`${RENDERS}/`));
      const again = kind === 'master' && (masterNo(files[0] ?? '')?.n ?? 1) > 1 ? ' (made again, beside the one before)' : '';
      doneWith(files.length ? files : kind === 'master' ? await masterFiles(newestMaster(await names(), version)!.path) : [proxyRel], again + madeByWords({ ask, asked, marker: markerAt, began: s.at, waitStart }));
    }
    if (s?.failed || s?.cancelled) {
      console.log(`FAILED: ${what}${s.cancelled ? ' was cancelled' : ''}: ${s.failed ?? s.cancelled}\nThe last lines of ${show(s.file)}:\n${await tail(s.file)}`);
      process.exit(1);
    }
    if (kind === 'proxy' && (await there(proxyRel))) doneWith([proxyRel]);

    const st = await appState();
    if (st) { answered = true; last = st; }
    const busy = st?.state === 'queued' || st?.state === 'running';
    if (!st || busy) quietSince = undefined;
    else quietSince ??= Date.now();
    const pastGrace = Date.now() - asked >= grace * 1000;
    // the app shows it neither queued nor running, for two looks in a row, past the grace: it took the ask without rendering
    if (st && !busy && pastGrace && quietSince !== undefined && Date.now() - quietSince >= 1000) {
      const fresh = st.finishedAt && Date.parse(st.finishedAt) >= since;
      if (st.state === 'done' && kind === 'master' && st.path && !fresh && st.path === masterBefore) {
        doneWith(await masterFiles(st.path), keptWords({ ask, marker: markerAt }));
      }
      if (st.state === 'failed' && !fresh) {
        const log = st.log ?? masterLogRel(version);
        console.log(`FAILED: ${what} failed before in this run of the app, and a marker does not try it again (the Renders tab's "Try again" does): ${st.error ?? 'no reason kept'}\nThe last lines of ${show(log)}:\n${await tail(log)}`);
        process.exit(1);
      }
      if (st.state === 'none' || st.state === 'cancelled') {
        console.log(`FAILED: the app has not taken the ask for ${what} (${st.state}) ${grace} s after it. A version that still holds boards, planned shots or script lines is never rendered. The marker ${show(marker)} stays where it is.`);
        process.exit(1);
      }
    }
    if (Date.now() - t0 >= limit * 1000) break;
    await sleep(1000);
  }
  const now = last?.state === 'running' ? `running, ${Math.round(last.percent ?? 0)}%` : last?.state === 'queued' ? 'queued behind another render' : undefined;
  console.log(`Still running after ${limit} s: ${what}${now ? ` is ${now}` : ''}.${answered ? '' : ` The app did not answer at ${app}; nothing renders until it runs (it takes the marker when it starts).`} Wait again with the same command and --no-ask.`);
  process.exit(2);
}

if (process.argv[1] && /render-wait\.ts$/.test(process.argv[1])) main().catch((e) => { console.error(e); process.exit(1); });
