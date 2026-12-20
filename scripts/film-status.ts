// npx tsx scripts/film-status.ts --film <film> [--scene S5] [--takes] [--cards] [--spend] [--all]
//
// A film's state on one screen, so Alma does not re-read cut/working.json, review/cards.json,
// spend.md and harness/shots.json for it: what is in the cut scene by scene; the takes, each with its job id, model,
// size, prompt version, Alma's verdict, the user's decision and whether it is in the cut; the cards that wait for the
// user; the spend. Read only, always: every file is read through the app's own readers, the ones the pages use
// (server/edit/shots.ts filmShots + components/edit/pickupRows.ts pickupView for the takes and the cut, the New takes
// page's readLanded for job, spend row and verdict, the take's -sent.json and job file through server/films/read/takeMade.ts (the Edit page's reader), readFeed + feedSummary +
// asksLeft for "Waiting for you", readSpend for the money), so this and the pages say the same. A fact no file
// records is printed "unknown", never guessed.
//
// Default: the cut, the newest 8 takes, the cards that wait, the spend total (about a screen). Narrow it:
//   --scene S5   only that scene: its part of the cut, every take of it, its cards, its spend rows
//   --takes      every take (by scene), nothing else
//   --cards      the cards that wait and those in progress, nothing else
//   --spend      the spend: totals, the last days, the last rows, nothing else
//   --all        every part in full
//   --repo <dir> the film repo (default: the harness's, HARNESS_FILM_REPO)
// Exit: 0 printed, 1 refused (why is printed).
import fsAll from 'node:fs';
import path from 'node:path';
import type { Cost, Timeline } from '../src/server/types';

const fs = fsAll.promises;
const args = process.argv.slice(2);
const flag = (k: string) => args.includes(`--${k}`);
const opt = (k: string): string | undefined => { const i = args.indexOf(`--${k}`); return i >= 0 ? args[i + 1] : undefined; };

function stop(why: string): never {
  console.log(`Refused: ${why}`);
  process.exit(1);
}

// read only, whatever a reader below might do: any write under the studio folder or a film folder throws
{
  const repoGuard = path.resolve(opt('repo') ?? process.env.HARNESS_FILM_REPO ?? path.join(process.cwd(), 'studio'));
  const guarded = (p: unknown) => { const s = String(p instanceof URL ? p.pathname : p); return s.startsWith(repoGuard) || s.includes('assets/films'); };
  const fsm = fsAll as unknown as Record<string, unknown> & { promises: Record<string, unknown> };
  for (const k of ['writeFile', 'appendFile', 'rename', 'mkdir', 'rm', 'rmdir', 'unlink', 'copyFile', 'truncate', 'utimes'] as const) {
    for (const [obj, key] of [[fsm.promises, k], [fsm, `${k}Sync`]] as const) {
      const orig = obj[key] as ((...a: unknown[]) => unknown) | undefined;
      if (typeof orig !== 'function') continue;
      obj[key] = (...a: unknown[]) => { if (guarded(a[0]) || ((k === 'rename' || k === 'copyFile') && guarded(a[1]))) throw new Error(`film-status is read only: ${k} ${String(a[0])} refused`); return orig.apply(obj, a); };
    }
  }
}

const cut1 = (s: string, n: number) => (s.length > n ? `${s.slice(0, n - 1)}…` : s);
/** "1–3, 5" from [1, 2, 3, 5] (shot ids, letters kept as they are). */
const runsOf = (ids: string[]): string => {
  const out: string[] = [];
  for (let i = 0; i < ids.length; i++) {
    let j = i;
    while (j + 1 < ids.length && /^\d+$/.test(ids[j]) && /^\d+$/.test(ids[j + 1]) && Number(ids[j + 1]) === Number(ids[j]) + 1) j++;
    out.push(j > i + 1 ? `${ids[i]}–${ids[j]}` : j === i + 1 ? `${ids[i]}, ${ids[j]}` : ids[i]);
    i = j;
  }
  return out.join(', ');
};

async function main() {
  const slug = opt('film');
  // a film is a folder name under assets/films/ (letters, digits and dashes): nothing above or beside it
  if (slug !== undefined && !/^[a-z0-9][a-z0-9-]{0,80}$/.test(slug)) stop(`--film ${JSON.stringify(slug)} is not a film's folder name (letters, digits and dashes).`);
  if (!slug) stop('say --film <film> (its folder name under assets/films/).');
  const scene = opt('scene')?.toUpperCase();
  if (scene !== undefined && !/^S\d+(?:\.\d+)?[A-Z]?$/.test(scene)) stop(`--scene is a scene id like S5: "${opt('scene')}" is not.`);
  const only = (['takes', 'cards', 'spend'] as const).filter((k) => flag(k));
  const all = flag('all');
  const show = (k: 'cut' | 'takes' | 'cards' | 'spend') => all || (only.length ? (only as readonly string[]).includes(k) : true);
  const full = (k: 'takes' | 'cards' | 'spend') => all || !!scene || (only as readonly string[]).includes(k);

  const { harnessConfig } = await import('../src/server/config');
  const { filmTargetOf } = await import('../src/server/edit/timeline');
  const { filmShots } = await import('../src/server/edit/shots');
  const { readShotList } = await import('../src/server/films/read/shotlist');
  const { readScenes } = await import('../src/server/films/read/scenes');
  const { readLanded } = await import('../src/server/films/read/landed');
  const { sentIn, rowsByJob, takeFolderOf } = await import('../src/server/films/read/takeMade');
  const { madeOf } = await import('../src/components/edit/takeMade');
  const { readSpend, addCosts } = await import('../src/server/films/read/spend');
  const { readFeed, feedSummary, idsIn } = await import('../src/server/films/read/feed');
  const { readRemoved } = await import('../src/server/actions/removed');
  const { readDecided } = await import('../src/server/edit/takeDecisions');
  const { Warnings } = await import('../src/server/films/util');
  const { pickupView, withAliases } = await import('../src/components/edit/pickupRows');
  const { inFilm, sceneRuns, takeFile, takeNames, ownShotOf, subTag, mainTracks } = await import('../src/components/edit/shots');
  const { takeTitle } = await import('../src/components/takes/inbox');
  const { verdictOf } = await import('../src/components/takes/landed');
  const { readFinding } = await import('../src/server/films/read/scenes');
  const { asksLeft } = await import('../src/components/lib/remove');
  const { fmtCost, smpte } = await import('../src/components/lib/format');
  const { totalF } = await import('../src/components/edit/model');

  const repo = path.resolve(opt('repo') ?? harnessConfig().filmRepo);
  const dir = path.join(repo, 'assets', 'films', slug);
  if (!(await fs.stat(dir).catch(() => undefined))?.isDirectory()) stop(`there is no film folder ${dir}.`);
  const film = filmTargetOf(slug, dir, repo);
  const ctx = { dir, warn: new Warnings() };
  const working = await fs.readFile(path.join(dir, 'cut', 'working.json'), 'utf8').then((x) => JSON.parse(x) as Timeline & { rev?: number; edited?: boolean; equals?: string }).catch(() => undefined);
  const tl = working && Array.isArray(working.tracks) ? working : undefined;

  // the takes as the Takes view reads them; the shot detector never runs from here (its queue marked busy)
  const g = globalThis as unknown as { __shots?: { busy: Map<string, Promise<void>>; stores: Map<string, unknown>; failed: Set<string> } };
  g.__shots ??= { busy: new Map(), stores: new Map(), failed: new Set() };
  g.__shots.busy.set(slug, new Promise<void>(() => undefined));
  const [{ takes }, shotList, sc, landed, spend, feed, removed, decided] = await Promise.all([
    filmShots(film), readShotList(film), readScenes({ dir, warn: new Warnings() }, [], []), readLanded(film),
    readSpend(ctx), readFeed(ctx, slug), readRemoved(slug), readDecided(slug),
  ]);
  const scenes = sc.scenes.map((s) => ({ id: s.id, title: s.title, ...(s.shots ? { shots: s.shots } : {}) }));
  const view = pickupView({ takes, scenes, gens: shotList.gens, checks: shotList.checks, cut: tl });
  const names = takeNames(view.takes, tl);
  const fps = tl?.fps ?? 24;
  const tc = (sec: number) => smpte(sec, fps);
  const out: string[] = [];
  const say = (s = '') => out.push(s);

  // ---- head
  const len = tl ? totalF(tl) / fps : undefined;
  const cutWords = tl
    ? `cut ${tl.version ?? 'unknown'}${working?.rev !== undefined ? ` (rev ${working.rev}${working.edited ? ', edits not saved as a version' : ''})` : ''}, ${tc(len!)} long, ${fps} fps`
    : 'no cut yet (cut/working.json)';
  say(`${slug} · ${cutWords}${scene ? ` · only ${scene}` : ''}`);

  // ---- the cut, scene by scene
  const by = view.by;
  const nameOf = (src: string) => { const t = by.get(src) ?? takes.find((x) => x.src === src); return names.get(src) ?? (t ? takeTitle(t) : src.split('/').pop() ?? src); };
  if (show('cut') && tl) {
    say();
    say('In the cut, scene by scene (picture track):');
    const v = mainTracks(tl).v?.clips ?? [];
    const runs = sceneRuns(tl, by).filter((r) => !scene || r.scene === scene);
    if (!runs.length) say(scene ? `  ${scene} has no clip in the cut.` : '  nothing on the picture track.');
    for (const r of runs) {
      const clips = v.filter((c) => !c.muted && Math.round(c.at * fps) >= r.from && Math.round(c.at * fps) < r.to).sort((a, b) => a.at - b.at);
      // consecutive clips of one take read as one: "take 2 shot 1 · take 1 shots 2–6"
      const parts: { take: string; shots: string[]; other?: string }[] = [];
      for (const c of clips) {
        if (c.plan || !c.src) { parts.push({ take: '', shots: [], other: cut1(c.label ?? c.plan ?? 'clip', 30) }); continue; }
        const src = takeFile(c) ?? c.src;
        const s = ownShotOf(c, by);
        const id = s ? subTag(s) ?? String(s.n) : '?';
        const take = nameOf(src).replace(new RegExp(`^${r.scene ?? '@'} · `), '');
        const last = parts[parts.length - 1];
        if (last && !last.other && last.take === take) { if (last.shots[last.shots.length - 1] !== id) last.shots.push(id); }
        else parts.push({ take, shots: [id] });
      }
      const words = parts.map((p) => p.other ?? `${p.take} ${p.shots.length === 1 ? 'shot' : 'shots'} ${runsOf(p.shots)}`).join(' · ');
      say(`  ${(r.scene ?? r.label).padEnd(4)} ${tc(r.from / fps)}–${tc(r.to / fps)}  ${clips.length} ${clips.length === 1 ? 'clip' : 'clips'}: ${words}`);
    }
  }

  // ---- the takes
  if (show('takes')) {
    const used = tl ? withAliases(inFilm(tl, by), view.alias) : new Set<string>();
    // job, model, size and prompt version as the Edit page reads them (server/films/read/takeMade.ts): the
    // take's record of what was sent (record_sent.py), then its job file and spend row, then its card
    const byJob = rowsByJob(spend?.lines ?? []);
    const listed = [...view.takes, ...takes.filter((t) => t.state !== 'ready' && !view.takes.some((x) => x.src === t.src))]
      .filter((t) => !t.group && (!scene || t.scene === scene));
    const rows = await Promise.all(listed.map(async (t) => {
      const folder = takeFolderOf(t);
      const l = landed[folder];
      const abs = path.join(repo, folder);
      const made = madeOf(await sentIn(abs, folder), l, byJob);
      const { job, model, size, pv } = made ?? {};
      // Alma's verdict as the New takes page reads it (her findings record, findings.md's "Verdict:", the card's first
      // word), else as the Scenes page reads findings.md; a findings.md neither can read is named, not guessed from
      const md = l?.note || (await fs.stat(path.join(abs, 'findings.md')).catch(() => undefined)) ? await fs.readFile(path.join(abs, 'findings.md'), 'utf8').catch(() => undefined) : undefined;
      const vd = verdictOf(l)?.v ?? (md ? readFinding(md).verdict ?? 'see findings.md' : undefined);
      const shotsIn = [...used].filter((k) => k.startsWith(`${t.src}#`)).map((k) => k.slice(t.src.length + 1));
      const d = decided[t.src]?.d;
      return { t, job, model, size, pv, verdict: vd, d, shotsIn };
    }));
    const inCut = rows.filter((r) => r.shotsIn.length).length;
    const newest = [...rows].sort((a, b) => (b.t.made ?? 0) - (a.t.made ?? 0));
    const shown = full('takes') ? rows : newest.slice(0, 8);
    say();
    say(`Takes (${rows.length}${scene ? ` of ${scene}` : ''}: ${inCut} in the cut${rows.length - inCut ? `, ${rows.length - inCut} not` : ''})${full('takes') ? '' : `, the newest ${shown.length}; --takes for all`}:`);
    say('  take · job id · model · size · prompt · Alma\'s verdict · user · in the cut');
    for (const r of shown) {
      const state = r.t.state === 'ready' ? '' : ` [${r.t.state === 'making' ? 'being made' : r.t.state === 'waiting' ? 'cuts not read yet' : 'could not be read'}]`;
      const cutWords = r.shotsIn.length ? `in: ${r.shotsIn.length === 1 ? 'shot' : 'shots'} ${runsOf(r.shotsIn)}` : 'out';
      say(`  ${takeTitle(r.t)}${state} · ${r.job ?? 'unknown'} · ${r.model ?? 'unknown'} · ${r.size ?? 'unknown'} · ${r.pv ?? 'unknown'} · ${r.verdict ?? 'unknown'} · ${r.d ?? '–'} · ${cutWords}`);
    }
  }

  // ---- the cards that wait
  if (show('cards')) {
    const summary = feedSummary(feed);
    const about = (c: { ids: string[] }) => !scene || c.ids.includes(scene);
    const waiting = asksLeft({ feed: summary, removed }).filter(about);
    const working = (summary.working ?? []).filter(about);
    const line = (c: (typeof waiting)[number]) => {
      const a = c.ask!;
      const extra = [a.kind === 'go' && a.cost ? `cost ${a.cost}` : '', a.prediction ? `predicted ${a.prediction}` : '', a.kind === 'pick' && a.options.length ? `options ${a.options.map((o) => o.id).join(', ')}` : ''].filter(Boolean).join(' · ');
      return `  ${c.id ?? c.key} · ${a.kind} · ${c.place} · "${cut1(c.title, 70)}"${extra ? ` · ${cut1(extra, 60)}` : ''}`;
    };
    say();
    const cap = full('cards') ? Infinity : 6;
    say(`Cards waiting for the user (${waiting.length})${working.length ? `, ${working.length} in progress` : ''}${waiting.length > cap ? `, the newest ${cap}; --cards for all` : ''}:`);
    if (!waiting.length) say('  none.');
    for (const c of waiting.slice(0, cap)) say(line(c));
    if (full('cards')) {
      if (working.length) say('In progress (the user wrote about it, or you said so with "progress"):');
      for (const c of working) say(line(c));
      const bad = feed.warnings.filter((w) => w.startsWith('review/cards.json'));
      if (bad.length) { say(`Warnings about review/cards.json (${bad.length}):`); for (const w of bad.slice(0, 5)) say(`  ${cut1(w.replace(/^review\/cards\.json: /, ''), 110)}`); }
    }
  }

  // ---- the spend
  if (show('spend')) {
    say();
    if (!spend) say('Spend: unknown (no spend.md).');
    else {
      const rows = scene ? spend.lines.filter((l) => idsIn(l.more.label ?? l.what).includes(scene)) : spend.lines;
      const total: Cost = scene ? addCosts(rows.map((l) => l.cost)) : spend.total;
      const now = new Date();
      const today = `${now.getFullYear()}-${String(now.getMonth() + 1).padStart(2, '0')}-${String(now.getDate()).padStart(2, '0')}`;
      const todays = rows.filter((l) => l.date === today);
      const unpriced = rows.filter((l) => l.more.unpriced).length;
      const head = `Spend${scene ? ` on ${scene} (rows whose label names it)` : ''}: ${fmtCost(total) || '0 cr'} net over ${rows.length} rows`;
      const extra = [!scene && spend.refunded ? `${fmtCost(spend.charged)} charged, ${fmtCost(spend.refunded)} refunded` : '', `today ${fmtCost(addCosts(todays.map((l) => l.cost))) || '0 cr'} (${todays.length} rows)`, unpriced ? `${unpriced} rows name no amount` : ''].filter(Boolean).join(' · ');
      say(`${head} · ${extra}`);
      if (full('spend')) {
        const days = [...new Set(rows.map((l) => l.date))].sort().slice(-5);
        say(`  by day: ${days.map((d) => `${d.slice(5)} ${fmtCost(addCosts(rows.filter((l) => l.date === d).map((l) => l.cost))) || '0 cr'}`).join(' · ')}`);
        say('  the last rows (spend.md line · date · what for · cost · job):');
        for (const l of rows.slice(-6)) say(`  ${l.more.line} · ${l.date} · ${cut1(l.more.label ?? l.what, 50)} · ${cut1(l.more.costText, 24)} · ${l.jobId?.slice(0, 8) ?? '–'}`);
      }
    }
  }
  console.log(out.join('\n'));
}

main().then(() => process.exit(0), (e) => { console.error(e); process.exit(1); });
