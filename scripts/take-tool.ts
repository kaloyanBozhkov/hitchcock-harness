// npx tsx scripts/take-tool.ts --film <film> --scene S5 --take <take file or name> [options]
//
// Put a take (or a pick-up's take) in the film, or swap one shot, by a fixed rule: Alma names the take and,
// when the harness's cut points are wrong, where it cuts; this writes the change exactly as the Edit page makes it from
// the Takes view (components/edit/takeIn.ts, on the page's own functions), as one drop in cut/alma/. A dry run by
// default: it prints what it would take out and put in and writes nothing. recipes/edit.md says when Alma uses it.
// It reads the takes as GET …/shots sends them and the Edit page numbers them (server/edit/placeRun.ts takesAsSent,
// components/edit/placeView.ts placedView): on a film whose placing engine is on, each piece is of the scene and shot the
// engine files it under, in the cut and in the take; a piece filed under another scene is laid with that scene
// (--scene S7 --take "S2 take 4"), and the dry run says where each piece is filed when that is not its folder's.
//
// Options:
//   --cuts 2.375,4.042,8   where the take cuts to a new shot (seconds; "48f" for frames of the cut); default: the
//                          harness's own (harness/shots.json, or the take's cuts.json). With --write and cut points
//                          that differ from the take's, they are written as the take's cuts.json first, so the page cuts
//                          it the same way.
//   --shot 4[,5]           only these shots, each in place of the cut's clips that show the same moment (a swap); the
//                          rest stays. Refused, in words, when that moment is not sure (the two takes are numbered
//                          differently): then name the clip with --in-place-of
//   --in-place-of c9[,c9~2] the one shot named (--shot) goes exactly in place of these clips (their ids in
//                          cut/working.json, one run of the film), whatever their numbers: "instead of this clip, that shot"
//   --whole-take           a scene's own take in whole, in its own order, in the scene's place: every clip of the scene
//                          goes. Taken by itself when the take is not numbered as the film's take of the scene
//   --leave-out 3[,6]      shots of the take not put in (for a scene's take, their places go with its other old clips)
//   --keep 6[,7]           places of the scene whose clips stay as they are (a pick-up cut in there)
//   --trim 4:6,0           frames off shot 4's head and tail once it is in, what follows closing up (repeatable)
//   --copy <file>          a processed copy of the take (cropped, a colour pass, made on its clock) the picture plays;
//                          the clips name the take with "madeFrom" so the page still knows their shots
//   --copy-what cropped    the word for what was done, put after each clip's label: "S5 · take 3 · shot 4 (cropped)"
//   --copy-sound           the sound twins play the copy too (default: the take's own sound)
//   --at 00:00:41:12       for a pick-up's take, the place it is added at: its shots go there one after the other as
//                          their own clips, nothing replaced, even when another take of the same pick-up is in the cut
//                          (a place inside a clip moves to its nearer end); with --new-scene, where the scene goes (a cut
//                          between two clips, else refused with the nearest)
//   --after cmxtqno120     for a pick-up's take, added right after this clip (its id in cut/working.json), as --at
//   --new-scene            the scene has no clip in the cut: put the take where the page would put the scene back, at
//                          its place in the film's order (the script's "Play order:" sentence, components/edit/filmOrder.ts)
//   --out <file>           write the drop there instead of the film (to look at it); nothing in the film is written
//   --write                write the drop into the film's cut/alma/ and wait for the harness's answer
//   --wait 20              seconds to wait for the answer (default 20)
//   --repo <dir>           the film repo (default: the harness's, HARNESS_FILM_REPO)
// Exit: 0 done (or nothing to change, or a dry run), 1 refused by the tool (why is printed), 2 the drop was refused by
// the harness (its answer is printed), 3 no answer in time.
import fsAll from 'node:fs';
import path from 'node:path';
import type { Timeline } from '../src/server/types';

const fs = fsAll.promises;

const args = process.argv.slice(2);
const flag = (k: string) => args.includes(`--${k}`);
const opt = (k: string): string | undefined => { const i = args.indexOf(`--${k}`); return i >= 0 ? args[i + 1] : undefined; };
const opts = (k: string): string[] => args.flatMap((a, i) => (a === `--${k}` && args[i + 1] !== undefined ? [args[i + 1]] : []));
const list = (k: string): string[] | undefined => { const v = opts(k); return v.length ? v.flatMap((x) => x.split(',')).map((x) => x.trim()).filter(Boolean) : undefined; };

function stop(why: string, code = 1): never {
  console.log(`Refused: ${why}`);
  process.exit(code);
}

/** "00:00:41:12" or seconds, in frames. */
function framesOf(s: string, fps: number): number | undefined {
  const m = /^(\d+):(\d{2}):(\d{2})[:;](\d{2})$/.exec(s.trim());
  if (m) return ((Number(m[1]) * 60 + Number(m[2])) * 60 + Number(m[3])) * fps + Number(m[4]);
  const n = Number(s);
  return Number.isFinite(n) && n >= 0 ? Math.round(n * fps) : undefined;
}

// a dry run (or --out) is read only, whatever the readers below do: a write under the studio folder or a film folder throws
if (!flag('write')) {
  const repoGuard = path.resolve(opt('repo') ?? process.env.HARNESS_FILM_REPO ?? path.join(process.cwd(), 'studio'));
  const guarded = (p: unknown) => { const s = String(p instanceof URL ? p.pathname : p); return s.startsWith(repoGuard) || s.includes('assets/films'); };
  const fsm = fsAll as unknown as Record<string, unknown> & { promises: Record<string, unknown> };
  for (const k of ['writeFile', 'appendFile', 'rename', 'mkdir', 'rm', 'rmdir', 'unlink', 'copyFile', 'truncate', 'utimes'] as const) {
    for (const [obj, key] of [[fsm.promises, k], [fsm, `${k}Sync`]] as const) {
      const orig = obj[key] as ((...a: unknown[]) => unknown) | undefined;
      if (typeof orig !== 'function') continue;
      obj[key] = (...a: unknown[]) => { if (guarded(a[0]) || ((k === 'rename' || k === 'copyFile') && guarded(a[1]))) throw new Error(`take-tool dry run is read only: ${k} ${String(a[0])} refused`); return orig.apply(obj, a); };
    }
  }
}

const stamp = () => new Date().toISOString().replace(/[-:]/g, '').replace('T', '-').slice(0, 15);
const sleep = (ms: number) => new Promise((r) => setTimeout(r, ms));

async function main() {
  const slug = opt('film');
  // a film is a folder name under assets/films/ (letters, digits and dashes): nothing above or beside it
  if (slug !== undefined && !/^[a-z0-9][a-z0-9-]{0,80}$/.test(slug)) stop(`--film ${JSON.stringify(slug)} is not a film's folder name (letters, digits and dashes).`);
  const sceneId = opt('scene');
  const takeArg = opt('take');
  if (!slug || !sceneId || !takeArg) stop('say --film <film> --scene <S5> --take <the take\'s file, or its name as the Takes view says it>.');
  const { harnessConfig } = await import('../src/server/config');
  const { filmTargetOf, resolveSrc } = await import('../src/server/edit/timeline');
  const { filmShots } = await import('../src/server/edit/shots');
  const { readShotList } = await import('../src/server/films/read/shotlist');
  const { readScenes } = await import('../src/server/films/read/scenes');
  const { Warnings } = await import('../src/server/films/util');
  const { probe } = await import('../src/server/edit/probe');
  const { pickupView } = await import('../src/components/edit/pickupRows');
  const { takeNames, shotsOf, shotScene, takeInScene, takeScenes, subTag } = await import('../src/components/edit/shots');
  const { takesAsSent } = await import('../src/server/edit/placeRun');
  const { handRecordOf, placedView } = await import('../src/components/edit/placeView');
  const { plainTag } = await import('../src/components/edit/shotCols');
  const { takeIn } = await import('../src/components/edit/takeIn');
  const { loadWords } = await import('../src/server/edit/cut-check-files');
  const { wordDirs, filmRel } = await import('../src/server/edit/cut-check');
  const { smpte } = await import('../src/components/lib/format');

  const repo = path.resolve(opt('repo') ?? harnessConfig().filmRepo);
  const dir = path.join(repo, 'assets', 'films', slug);
  if (!(await fs.stat(dir).catch(() => undefined))?.isDirectory()) stop(`there is no film folder ${dir}.`);
  const film = filmTargetOf(slug, dir, repo);
  const working = await fs.readFile(path.join(dir, 'cut', 'working.json'), 'utf8').then((x) => JSON.parse(x) as Timeline & { rev: number; edited?: boolean }).catch(() => undefined);
  if (!working || !Array.isArray(working.tracks)) stop(`${slug} has no cut yet (cut/working.json): open its Edit page once, or land its first take.`);

  // the takes as the page reads them; the detector never runs from here (its queue marked busy), so nothing is written
  const g = globalThis as unknown as { __shots?: { busy: Map<string, Promise<void>>; stores: Map<string, unknown>; failed: Set<string> } };
  g.__shots ??= { busy: new Map(), stores: new Map(), failed: new Set() };
  g.__shots.busy.set(slug, new Promise<void>(() => undefined));
  const [{ takes: raw }, shotList, sc] = await Promise.all([filmShots(film), readShotList(film), readScenes({ dir, warn: new Warnings() }, [], [])]);
  const scenes = sc.scenes.map((s) => ({ id: s.id, title: s.title, ...(s.shots ? { shots: s.shots } : {}) }));
  // the takes as the Edit page reads them (GET …/shots, then EditPage.tsx): with the film's placing engine on, each take
  // the engine filed numbered by its record, every piece under the scene and shot it shows (placeView.ts); off, as before
  const sent = await takesAsSent(film, raw);
  const takes = placedView(sent.takes, handRecordOf(shotList.gens)).takes;
  const view = pickupView({ takes, scenes, gens: shotList.gens, checks: shotList.checks, cut: working });
  const names = takeNames(view.takes, working);
  // the film's order of scenes, as the Edit page has it (filmOrder.ts): the script's "Play order:", else the cut's
  const { playOrder, cutSceneOrder } = await import('../src/components/edit/filmOrder');
  const scriptText = await fs.readFile(path.join(dir, 'script.md'), 'utf8').catch(() => '');
  const order = playOrder(scriptText, scenes.map((s) => s.id), cutSceneOrder(working));

  // the take: its file, or its name among the scene's takes
  const asSrc = (p: string): string => {
    if (p.startsWith('assets/')) return p;
    const abs = path.isAbsolute(p) ? p : path.join(dir, p);
    return film.show(abs);
  };
  const all = [...view.takes, ...takes.filter((t) => !view.takes.some((x) => x.src === t.src))];
  const nameOf = (src: string, fallback: string) => names.get(src) ?? view.takes.find((x) => x.src === src)?.name ?? fallback;
  let hit = takeArg.includes('/') ? all.filter((t) => t.src === asSrc(takeArg) || t.src.endsWith(`/${takeArg.replace(/^\.\//, '')}`)) : [];
  // (another scene's take the placing engine files pieces of under this scene is one of its takes too, as in the scene's
  // Takes view: named "S2 take 4", or by its plain name when no take of the scene's own has it)
  const norm = (x: string) => x.toLowerCase().replace(/[\s·]+/g, ' ').trim();
  const otherHere = (t: (typeof all)[number]) => t.scene !== sceneId && takeScenes(view.by.get(t.src) ?? t).includes(sceneId);
  if (!takeArg.includes('/')) {
    const want = norm(takeArg);
    const mine = all.filter((t) => t.scene === sceneId);
    const others = all.filter(otherHere);
    const called = (t: (typeof all)[number], prefix: boolean) => [nameOf(t.src, t.name), t.name, t.src.split('/').slice(-2, -1)[0] ?? ''].some((n) => norm(n) === want || (prefix && norm(`${t.scene} ${n}`) === want));
    hit = mine.filter((t) => called(t, false));
    if (!hit.length) hit = others.filter((t) => called(t, true));
    if (!hit.length) hit = others.filter((t) => called(t, false));
    if (hit.length !== 1) {
      const known = [...mine.map((t) => `"${nameOf(t.src, t.name)}" (${t.src})`), ...others.map((t) => `"${t.scene} ${nameOf(t.src, t.name)}" (${t.src}; pieces of it filed under ${sceneId} by the placing engine)`)].join('\n  ');
      stop(`${hit.length ? 'more than one' : 'no'} take of ${sceneId} is called "${takeArg}". Give its file instead. ${sceneId}'s takes:\n  ${known || '(none found)'}`);
    }
  }
  if (!hit.length) stop(`no take of ${slug} has the file ${takeArg} (a take is a video in a takes/<take>/ folder under generations/, blocks/ or tests/; a processed copy goes in --copy).`);
  const found = view.by.get(hit[0].src) ?? hit[0];
  // a take of another scene asked for here: as that scene's Takes view draws it (its `scene` this one, `home` its own)
  const take0 = found.scene !== sceneId ? takeInScene(found, sceneId) ?? found : found;
  const name = nameOf(take0.src, take0.name);

  // the cut points: "2.375", "48f"
  const fps = working.fps;
  let cuts: number[] | undefined;
  const cutArg = list('cuts');
  if (cutArg) {
    cuts = cutArg.map((x) => (/f$/i.test(x) ? Number(x.slice(0, -1)) / fps : Number(x)));
    const bad = cutArg.find((x, i) => !Number.isFinite(cuts![i]));
    if (bad) stop(`"${bad}" is not a cut point: write seconds (2.375) or frames of the cut (57f).`);
  }
  const trims = opts('trim').map((x) => {
    const m = /^(\d+[a-z]?):(\d+),(\d+)$/i.exec(x.trim());
    if (!m) stop(`--trim is <shot>:<frames off the head>,<frames off the tail>, as 4:6,0: "${x}" is not.`);
    return { shot: m[1], head: Number(m[2]), tail: Number(m[3]) };
  });

  // a processed copy: in the film, there, and its length (checked against the take's)
  let copy: { src: string; seconds?: number; what?: string; sound?: boolean } | undefined;
  const copyArg = opt('copy');
  if (copyArg) {
    const src = asSrc(copyArg);
    const abs = resolveSrc(film, src);
    if (!abs || !src.startsWith(`assets/films/${slug}/`)) stop(`the processed copy must be a file in the film folder: ${copyArg} is not.`);
    if (!(await fs.stat(abs).catch(() => undefined))?.isFile()) stop(`the processed copy ${src} is not there.`);
    const pr = await probe(abs);
    if (!pr?.duration) stop(`the processed copy ${src} could not be read as a video.`);
    copy = { src, seconds: pr.duration, ...(opt('copy-what') ? { what: opt('copy-what') } : {}), ...(flag('copy-sound') ? { sound: true } : {}) };
  }
  let at: number | undefined;
  if (opt('at') !== undefined) { at = framesOf(opt('at')!, fps); if (at === undefined) stop(`--at is a timecode (00:00:41:12) or seconds: "${opt('at')}" is not.`); }

  // the takes' word times (stt.json): the cut's sounds and the take's, so the lines the change takes out are said
  const dirOfSrc = (s: string) => { const x = filmRel(s); return x.slice(0, Math.max(0, x.lastIndexOf('/'))); };
  const words = await loadWords(dir, [...new Set([...wordDirs(working), dirOfSrc(take0.src), ...(copy ? [dirOfSrc(copy.src)] : [])])]);
  const r = takeIn(working, view.by, names, order, {
    scene: sceneId, take: take0, name, ...(cuts ? { cuts } : {}), wordsOf: (d) => words.get(d),
    ...(list('shot') ? { shots: list('shot') } : {}), ...(list('leave-out') ? { leaveOut: list('leave-out') } : {}), ...(list('keep') ? { keep: list('keep') } : {}),
    ...(trims.length ? { trims } : {}), ...(copy ? { copy } : {}), ...(at !== undefined ? { at } : {}), ...(opt('after') ? { after: opt('after') } : {}), ...(flag('new-scene') ? { newScene: true } : {}),
    ...(list('in-place-of') ? { inPlaceOf: list('in-place-of') } : {}), ...(flag('whole-take') ? { wholeTake: true } : {}),
  });
  if ('error' in r) stop(r.error);

  const tc = (f: number) => smpte(f / fps, fps);
  const sec = (s: number) => s.toFixed(3);
  console.log(`Take tool · ${slug} · cut rev ${working.rev} (${working.version ?? '?'}${working.edited ? ', with edits not saved as a version' : ''})`);
  const shotWords = r.shots.map((s) => `${s.tag && s.tag !== String(s.n) ? plainTag(s.tag) : s.n} ${sec(s.in)}–${sec(s.out)}`).join(' · ');
  console.log(`${sceneId} · ${r.take.home && r.take.home !== sceneId ? `${r.take.home} ` : ''}${name} (${r.take.src}), ${sec(r.take.seconds ?? 0)} s, ${r.shots.length} ${r.shots.length === 1 ? 'shot' : 'shots'} by ${cuts ? 'the cut points given' : "the harness's cut points"}: ${shotWords}`);
  // where the placing engine files the take's pieces, when that is not the take's folder's scene or its own order
  if (r.take.placed === 'engine') {
    const rawTake = raw.find((x) => x.src === r.take.src);
    const own = shotsOf(rawTake, fps);
    const folder = rawTake?.scene ?? r.take.home ?? r.take.scene;
    const moved = shotsOf(r.take, fps).flatMap((x) => {
      const mid = (x.in + x.out) / 2;
      const k = own.findIndex((o) => mid >= o.in && mid < o.out) + 1;
      const where = shotScene(r.take, x);
      const id = plainTag(subTag(x) ?? String(x.n));
      if (where === folder && id === String(k)) return [];
      return [`  ${sec(x.in)}–${sec(x.out)} s (piece ${k || '?'} of its own order): filed under ${where} shot ${id}${where !== folder ? ` (its folder is ${folder})` : ''}${where !== sceneId ? ', not put in here' : ''}`];
    });
    if (moved.length) { console.log(`The placing engine files ${moved.length === 1 ? 'this part' : 'these parts'} of ${folder} ${name} elsewhere than its folder and its own order say:`); for (const m of moved) console.log(m); }
  }
  for (const s of r.said) console.log(`Note: ${s}`);
  if (!r.tl) { console.log(r.note); process.exit(0); }
  const row = (p: { id: string; label: string; src: string; in: number; out: number; at: number; frames: number }) => `  ${tc(p.at)}  ${String(p.frames).padStart(4)} f  ${p.label}  [${p.id}; ${p.src.split('/').pop()} ${sec(p.in)}–${sec(p.out)}]`;
  console.log(`Takes out of the picture (${r.out.length}):`);
  for (const p of r.out) console.log(row(p));
  console.log(`Puts in (${r.in.length}), each with its sound on A1:`);
  for (const p of r.in) console.log(row(p));
  console.log(r.delta ? `The film gets ${Math.abs(r.delta)} f (${(Math.abs(r.delta) / fps).toFixed(2)} s) ${r.delta > 0 ? 'longer' : 'shorter'}; everything after moves by that on every track, markers and subtitles too.` : 'The film keeps its length.');
  if (r.split) console.log('Other clips of the cut that ran over several shots are cut at their shots, as the Edit page cuts them.');
  console.log(`Note of the step: ${r.note}`);
  // spoken lines the change takes out that the take does not speak: the user is told in the step's words; say it too
  if (r.lines) console.log(`Spoken lines: ${r.lines}. Tell the user, or put them back (another take, or --keep).`);
  if (r.check.length) {
    console.log(`The placement check (${r.check.length}): fix each, or tell the user, before you say it is done:`);
    for (const x of r.check) console.log(`  ${x}`);
  } else console.log('The placement check: nothing played twice, nothing left behind, the length as the step says.');

  const drop = { basedOnRev: working.rev, note: r.note, tracks: r.tl.tracks, markers: r.tl.markers ?? [] };
  // the take's cut points written as its cuts.json, so the page cuts it the same way (only when they differ)
  const handFile = path.join(path.dirname(resolveSrc(film, r.take.src)!), 'cuts.json');
  const ownCuts = (take0.cuts ?? []).map((c) => Math.round(c * 1e6) / 1e6);
  const newCuts = cuts ? r.take.cuts ?? [] : undefined;
  const cutsChange = !!newCuts && JSON.stringify(newCuts) !== JSON.stringify(ownCuts);

  const out = opt('out');
  if (out) {
    const abs = path.resolve(out);
    if (abs.startsWith(dir + path.sep) || abs.startsWith(repo + path.sep)) stop('--out is for a file outside the film repo (to look at the drop); --write sends it.');
    await fs.writeFile(abs, `${JSON.stringify(drop, null, 1)}\n`);
    console.log(`Drop written to ${abs} (not sent).${cutsChange ? ` With --write, the cut points would also be written as ${film.show(handFile)}.` : ''}`);
    process.exit(0);
  }
  if (!flag('write')) {
    console.log(`Dry run: nothing written.${cutsChange ? ` --write also writes the cut points as ${film.show(handFile)}.` : ''} Add --write to send it as one drop (cut/alma/).`);
    process.exit(0);
  }

  if (cutsChange) {
    const tmp = `${handFile}.${process.pid}.tmp`;
    await fs.writeFile(tmp, `${JSON.stringify({ cuts: newCuts, by: 'take-tool', at: new Date().toISOString() })}\n`);
    await fs.rename(tmp, handFile);
    console.log(`Cut points written: ${film.show(handFile)}`);
  }
  const dropDir = path.join(dir, 'cut', 'alma');
  await fs.mkdir(dropDir, { recursive: true });
  const base = stamp();
  let nm = `${base}.json`;
  for (let k = 2; await fs.stat(path.join(dropDir, nm)).then(() => true, () => false); k++) nm = `${base}-${k}.json`;
  const file = path.join(dropDir, nm);
  await fs.writeFile(`${file}.tmp`, `${JSON.stringify(drop, null, 1)}\n`);
  await fs.rename(`${file}.tmp`, file);
  console.log(`Drop sent: ${film.show(file)}`);
  const ans = file.replace(/\.json$/, '.answer.json');
  const until = Date.now() + Math.max(1, Number(opt('wait') ?? 20)) * 1000;
  while (Date.now() < until) {
    const a = await fs.readFile(ans, 'utf8').then((x) => JSON.parse(x) as { taken?: boolean; why?: string; version?: string; problems?: string[] }).catch(() => undefined);
    if (a) {
      console.log(`Answer: ${JSON.stringify(a)}`);
      process.exit(a.taken ? 0 : 2);
    }
    await sleep(500);
  }
  console.log(`No answer yet in ${film.show(ans)}: read it in a moment (the harness takes drops in while it runs).`);
  process.exit(3);
}

main().catch((e) => { console.error(e); process.exit(1); });
