// npm run scene-names -- --film <film> (--show | --set S7=S2.1 [--set S6=S3.1] | --clear S7 [--clear S6]) [--repo <dir>]
//
// The film's shown scene names: `<film>/harness/scene-names.json`, { "<folder id>": "<shown name>" }. A scene
// split off another after the folders were made (say S7 split off S2 and S6 off S3) keeps its folder
// and is shown by the name it should have had ("S2.1", "S3.1") on every page, in the cards and in what Alma is told.
// Folders, files, cut records and URLs keep the folder ids. Alma writes the record with this command, never by hand.
//   --show        the record and every scene of the film in the order of its shown name
//   --set ID=NAME the scene with folder ID shown as NAME (repeat for more); checked: ID a scene folder of the film, NAME
//                 a scene id like S2.1, unique in the film and not another scene's folder id. Nothing is written when
//                 any part fails
//   --clear ID    the scene shown by its folder id again (repeat for more); the file goes when no name is left
//   --repo <dir>  the film repo (default: the harness's, HARNESS_FILM_REPO)
// Exit: 0 done or shown, 1 refused (why is printed).
import fsAll from 'node:fs';
import path from 'node:path';

const fs = fsAll.promises;
const args = process.argv.slice(2);
const opt = (k: string): string | undefined => { const i = args.indexOf(`--${k}`); return i >= 0 ? args[i + 1] : undefined; };
const opts = (k: string): string[] => args.flatMap((a, i) => (a === `--${k}` && args[i + 1] !== undefined ? [args[i + 1]] : []));
function stop(why: string): never {
  console.log(`Refused: ${why}`);
  process.exit(1);
}

async function main(): Promise<void> {
  const slug = opt('film');
  // a film is a folder name under assets/films/ (letters, digits and dashes): nothing above or beside it
  if (slug !== undefined && !/^[a-z0-9][a-z0-9-]{0,80}$/.test(slug)) stop(`--film ${JSON.stringify(slug)} is not a film's folder name (letters, digits and dashes).`);
  if (!slug) stop('say --film <film> (its folder name under assets/films/).');
  const sets = opts('set');
  const clears = opts('clear');
  const show = args.includes('--show');
  if (!show && !sets.length && !clears.length) stop('say --show, --set S7=S2.1 or --clear S7.');
  const { harnessConfig } = await import('../src/server/config');
  const { checkSceneNames, byShownName, sceneLabel } = await import('../src/lib/scene-id');
  const { sceneDirs, sceneNamesFile, readSceneNamesRaw } = await import('../src/server/films/read/sceneNames');
  const repo = path.resolve(opt('repo') ?? harnessConfig().filmRepo);
  const dir = path.join(repo, 'assets', 'films', slug);
  if (!(await fs.stat(dir).catch(() => undefined))?.isDirectory()) stop(`there is no film folder ${dir} (is the drive connected?).`);
  const ids = await sceneDirs(dir);
  if (!ids.length) stop(`${slug} has no scene folders (blocks/S<n> or generations/S<n>).`);
  const file = sceneNamesFile(dir);
  const rel = path.relative(repo, file);
  const { raw, problem } = await readSceneNamesRaw(slug, dir);
  const was = checkSceneNames(raw, ids);
  const now: Record<string, string> = { ...was.names };
  const why = problem ?? was.problem;
  if (why) console.log(`Note: ${rel} as it was is ignored by the app (${why}); a --set or --clear writes it afresh.`);

  if (sets.length || clears.length) {
    for (const c of clears) {
      if (!ids.includes(c)) stop(`"${c}" is not a scene folder of ${slug} (${ids.join(', ')}).`);
      delete now[c];
    }
    for (const s of sets) {
      const m = /^([^=\s]+)=([^=\s]+)$/.exec(s);
      if (!m) stop(`--set takes ID=NAME, as S7=S2.1: "${s}" is not.`);
      if (m[1] === m[2]) delete now[m[1]];
      else now[m[1]] = m[2];
    }
    const checked = checkSceneNames(now, ids);
    if (checked.problem) stop(`${checked.problem}. Nothing was written.`);
    await fs.mkdir(path.dirname(file), { recursive: true });
    if (!Object.keys(checked.names).length) {
      await fs.rm(file, { force: true });
      console.log(`${rel}: no scene has a shown name now; the file is gone and every scene shows its folder id.`);
    } else {
      const tmp = `${file}.${process.pid}.tmp`;
      await fs.writeFile(tmp, `${JSON.stringify(checked.names, null, 2)}\n`);
      await fs.rename(tmp, file);
      console.log(`${rel} written: ${Object.entries(checked.names).map(([id, n]) => `${id} shows as ${n}`).join(', ')}.`);
    }
    Object.keys(now).forEach((k) => delete now[k]);
    Object.assign(now, checked.names);
  }
  const order = byShownName(ids.map((id) => ({ id })), now).map((x) => x.id);
  console.log(`${slug}, scenes as the user sees them: ${order.map((id) => (sceneLabel(now, id) === id ? id : `${sceneLabel(now, id)} (folder ${id})`)).join(', ')}.`);
}

main().catch((e) => { console.log(`Refused: ${(e as Error).message}`); process.exit(1); });
