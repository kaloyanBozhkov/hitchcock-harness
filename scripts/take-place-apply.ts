// npm run take-place:apply -- --film <slug> [--write | --undo]
// A film's takes that landed already, filed by the placing engine (src/server/edit/placeRun.ts), for takes that landed
// while the engine was off for the film:
//   (no flag)    dry: per take, where the Takes view files each piece today and where the engine would, with why, its
//                moment marks and flags, and a summary. Reads the film's folder (the take files with ffmpeg for their
//                pictures), writes nothing.
//   --write      the same, then harness/place.json backed up (place-backups/, its exact bytes) and the engine's records
//                written; a hand record (by Alma or the user) is never replaced.
//   --undo       the newest backup put back, byte for byte (place.json removed if there was none).
// It never touches the cut (timeline), cuts.json, a stands record, an under.json or anything written by hand. The film
// is found as the app finds it, in the studio folder.
import { driveConnected, DRIVE_MISSING } from '../src/server/actions/film';
import { cutFilm } from '../src/server/edit/timeline';
import { filmShots } from '../src/server/edit/shots';
import { placeFilmTakes, type TakeRun } from '../src/server/edit/placeRun';
import { backupPlaceFile, undoPlaceFile } from '../src/server/edit/placeRecord';
import { placeSettingsOf } from '../src/server/edit/placeSettings';
import { plainOfV2 } from '../src/server/edit/placeEngineV2';

const args = process.argv.slice(2);
const flag = (k: string) => args.includes(k);
const val = (k: string) => { const i = args.indexOf(k); return i >= 0 ? args[i + 1] : undefined; };

const sec = (x: number) => x.toFixed(2);
const shown = (p: { places: string[]; kind: string; unsure?: [string, string]; after?: string; before?: string }) =>
  p.unsure ? `not sure (${p.unsure[0]} or ${p.unsure[1]})` : p.kind === 'beat' || p.kind === 'none' ? plainOfV2({ kind: p.kind as 'beat', places: [], ...(p.after ? { after: p.after } : {}), ...(p.before ? { before: p.before } : {}) }) : p.places.join('–');

async function main(): Promise<void> {
  const slug = val('--film');
  if (!slug) { console.log('usage: npm run take-place:apply -- --film <slug> [--write | --undo]'); process.exit(1); }
  if (!(await driveConnected())) { console.log(DRIVE_MISSING); process.exit(1); }
  const film = await cutFilm(slug);
  if (flag('--undo')) {
    const r = await undoPlaceFile(film);
    console.log(r ? `${slug}: harness/place.json put back as it was before ${r.backup} (${r.restored === 'none' ? 'there was none: removed' : 'its bytes restored'})` : `${slug}: no backup to put back`);
    return;
  }
  const write = flag('--write');
  const settings = await placeSettingsOf(slug);
  console.log(`${slug}: ${write ? 'filing the takes, writing harness/place.json' : 'dry run, nothing written'} · engine ${settings.engine} · ${settings.on ? 'on for this film' : 'off for this film'}`);
  const t0 = Date.now();
  const today = new Map((await filmShots(film, () => undefined, { queue: false })).takes.map((t) => [t.src, t]));
  if (write) console.log(`backup: ${film.show(await backupPlaceFile(film, 'take-place:apply --write'))}`);
  const runs: TakeRun[] = await placeFilmTakes(film, 'all', { dry: !write });
  let pieces = 0, moving = 0, cross = 0, unsure = 0, cont = 0, marks = 0, beats = 0;
  for (const r of runs) {
    const t = r.take, rec = r.record;
    const ts = today.get(t.src);
    const todayOf = (i: number) => { const x = ts?.tags?.[i] ?? (ts?.ids ? String(ts.ids[i]) : String(i + 1)); return x.includes(':') ? x : `${t.scene}:${x}`; };
    let moved = 0;
    const lines: string[] = [];
    rec.pieces.forEach((p, i) => {
      pieces++;
      const now = todayOf(i);
      const goes = p.places.length && !p.unsure;
      const moves = goes && p.places[0] !== now || (goes && p.places.length > 1);
      if (moves) { moving++; moved++; }
      if (p.other && goes) cross++;
      if (p.unsure) unsure++;
      if (p.kind === 'span' && goes) { cont++; marks += p.marks.length; }
      if (p.kind === 'beat') beats++;
      lines.push(`   ${p.k} ${sec(p.from)}–${sec(p.to)} s  today ${now}  →  ${shown(p)}${moves ? '  (moves)' : ''}  ${p.confidence.toFixed(2)}  ${p.why}${p.marks.length ? `  · marks ${p.marks.map((m) => `${m.place} at ${sec(m.t)} s`).join(', ')}` : ''}${p.flags.length ? `  · ${p.flags.join('; ')}` : ''}`);
    });
    const dis = rec.hand?.disagree ?? [];
    console.log(`${t.scene} · ${t.name} (${t.rel}) · ${rec.pieces.length} pieces · ${moved} move · ${rec.by} · window ${rec.window.join(' ')}${rec.hand ? ` · its ${rec.hand.kind} wins${dis.length ? ` (${dis.length} disagree)` : ''}` : ''}${r.kept ? ` · ${r.kept}` : ''}`);
    for (const l of lines) console.log(l);
    for (const d of dis) console.log(`   ! piece ${d.k}: ${d.says}`);
  }
  console.log('');
  console.log(`summary: ${runs.length} takes, ${pieces} pieces; ${moving} filed elsewhere than the Takes view files them today; ${cross} in another scene than their take's; ${cont} continuous pieces over several planned shots (${marks} moment marks); ${unsure} not sure (left where they are, marked); ${beats} new moments.`);
  console.log(`${((Date.now() - t0) / 1000).toFixed(0)} s${write ? '' : ' · nothing written'}`);
}

if (process.argv[1]?.endsWith('take-place-apply.ts')) main().then(() => process.exit(0), (e) => { console.error((e as Error).message); process.exit(1); });
