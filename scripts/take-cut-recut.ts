// npm run take-cut:recut -- --film <slug> [--write | --undo]
// A film's stored takes cut again by the new engine (src/server/edit/cutEngine.ts; src/server/edit/recut.ts).
//   (no flag)  dry: per take, its pieces kept → its pieces by the new engine, in frames and seconds, the clips of the
//              film's current cut that play it, and a summary line. Reads the take files (ffmpeg), writes nothing.
//   --write    the same, then harness/shots.json copied to harness/shots.json.recut-<UTC time>.bak and only the
//              changed takes' entries replaced (never a take with hand cuts, cuts.json). The clips already in any cut
//              keep the reading they were laid by (`laid`), so the cut, its look and its renders stay as they are.
//   --undo     the newest recut backup put back (the file it replaces kept as shots.json.undone-<time>.bak).
// The film is found as the app finds it (HARNESS_FILM_REPO, else the studio folder). Safe
// while the app runs: the app reads shots.json again when it changed on disk, and an open Edit page shows the new
// pieces at its next look (within a minute) or on a reload; nothing needs restarting.
import { driveConnected, DRIVE_MISSING } from '../src/server/actions/film';
import { cutFilm } from '../src/server/edit/timeline';
import path from 'node:path';
import { findTakes, shotTagsIn, tagsOf } from '../src/server/edit/shots';
import { currentOf, cutsOnDisk, framesOf, recutPlan, recutUndo, recutWrite, type RecutRow } from '../src/server/edit/recut';
import { shotTimeline, ownShotOf, mainTracks, type BySrc, type TakeShots } from '../src/components/edit/shots';
import type { Timeline } from '../src/server/types';

const args = process.argv.slice(2);
const flag = (k: string) => args.includes(k);
const val = (k: string) => { const i = args.indexOf(k); return i >= 0 ? args[i + 1] : undefined; };

const sec = (x: number) => x.toFixed(3);
const pieces = (cuts: number[]) => `${cuts.length + 1} ${cuts.length ? 'pieces' : 'piece'}`;
const list = (cuts: number[], fps?: number) => (cuts.length ? `${fps ? `f ${framesOf(cuts, fps).join(', ')} · ` : ''}s ${cuts.map(sec).join(', ')}` : 'no cut');

/** What the current cut's clips of a changed take would have become without `laid`, and what they show with it. */
function laidWords(tl: Timeline, r: RecutRow, nextNums: { ids?: number[]; tags?: string[] } | undefined): string[] {
  const v = mainTracks(tl).v;
  const out: string[] = [];
  for (const c of (v?.clips ?? []).filter((k) => r.inCut.some((x) => x.id === k.id))) {
    // the take as the page numbers it now, and by its new cuts (numbered by its shots file when that fits)
    const mk = (cuts: number[], nums?: { ids?: number[]; tags?: string[] }): BySrc => new Map([[c.src ?? '', { src: c.src ?? '', scene: '', name: '', seconds: r.seconds, cuts, ...(nums ?? {}), state: 'ready' } as TakeShots]]);
    const was = mk(r.old, { ids: r.ids, tags: r.tags }), now = mk(r.next ?? r.old, nextNums);
    const one = { ...tl, tracks: [{ ...v!, clips: [c] }] } as Timeline;
    const na = mainTracks(shotTimeline(one, was)).v!.clips.length, nb = mainTracks(shotTimeline(one, now)).v!.clips.length;
    const sa = ownShotOf(c, was)?.n, sb = ownShotOf(c, now)?.n;
    const said: string[] = [];
    if (nb !== na) said.push(`would be cut in ${nb} pieces (is ${na})`);
    if (sa !== sb) said.push(`would read as shot ${sb} (is shot ${sa})`);
    out.push(`      ${c.id} ${sec(c.in)}–${sec(c.out)} s “${c.label ?? ''}”: ${said.length ? `${said.join(', ')} without the guard; kept as it is` : 'the same either way'}${sa !== sb ? `; the Takes view rings its new shot ${sb}` : ''}`);
  }
  return out;
}

async function main(): Promise<void> {
  const slug = val('--film');
  if (!slug) { console.log('usage: npm run take-cut:recut -- --film <slug> [--write | --undo]'); process.exit(1); }
  if (!(await driveConnected())) { console.log(DRIVE_MISSING); process.exit(1); }
  const film = await cutFilm(slug);
  if (flag('--undo')) {
    const r = await recutUndo(film);
    console.log(r.restored ? `restored ${film.show(r.restored)} as harness/shots.json (the file it replaced: ${film.show(r.kept!)})` : 'no recut backup to restore');
    return;
  }
  const write = flag('--write');
  console.log(`${film.slug}: ${write ? 'recut, writing' : 'dry run, nothing written'}`);
  const cur = currentOf(await cutsOnDisk(film));
  const tl = cur?.tl as Timeline | undefined;
  // the new cuts numbered as the server numbers a take (its generation's shots file, else its previz take), for the words
  const nextNums = new Map<string, { ids?: number[]; tags?: string[] }>();
  const rows = await recutPlan(film, {
    before: async (r) => {
      if (r.state !== 'change' || !r.next) return;
      const abs = path.join(film.dir, r.rel), parts = r.rel.split('/');
      const fileTags = parts.length >= 4 && parts[parts.length - 3] === 'takes' ? await shotTagsIn(path.join(film.dir, ...parts.slice(0, -3))) : undefined;
      const tg = await tagsOf(film, abs, fileTags, r.next);
      if (tg) nextNums.set(r.rel, tg);
    },
    log: (r) => {
      const head = `${r.state === 'change' ? '≠' : r.state === 'same' ? '=' : '·'} ${r.name} (${r.rel})`;
      if (r.state === 'change') {
        console.log(`${head}\n    ${pieces(r.old)} [${list(r.old, r.fps)}] → ${pieces(r.next!)} [${list(r.next!, r.fps)}]${r.planned ? ` · plan ${r.planned} shots` : ''}`);
        if (r.laidIds.length && !r.inCut.length) console.log(`    not in the current cut; ${r.laidIds.length} clip id${r.laidIds.length === 1 ? '' : 's'} in earlier versions or undo steps keep the reading they were laid by`);
        if (r.inCut.length) {
          console.log(`    in the current cut (${cur?.where}): ${r.inCut.length} clip${r.inCut.length === 1 ? '' : 's'} (${r.inCut.map((x) => `${x.track} ${x.id}`).join(', ')})`);
          if (tl) for (const l of laidWords(tl, r, nextNums.get(r.rel))) console.log(l);
        }
      } else if (r.state === 'same') console.log(`${head}: ${pieces(r.old)}, the same`);
      else console.log(`${head}: ${r.state === 'hand' ? 'hand cuts (cuts.json), left alone' : r.state === 'stale' ? 'file changed since it was read, the app reads it again itself' : r.state === 'missing' ? 'no file' : 'could not be read'}`);
    },
  });
  const n = (s: RecutRow['state']) => rows.filter((r) => r.state === s).length;
  const changed = rows.filter((r) => r.state === 'change');
  const inCut = changed.filter((r) => r.inCut.length);
  const used = rows.filter((r) => r.inCut.length).length;
  const unread = (await findTakes(film)).filter((t) => !t.making && !rows.some((r) => r.rel === t.rel)).length;
  console.log(`summary: ${rows.length} stored takes (${used} with clips in the current cut, ${cur?.where ?? 'none'}) · ${changed.length} would change · ${n('same')} the same · ${n('hand')} hand cuts skipped · ${n('stale')} changed since read · ${n('missing')} missing · ${n('failed')} unreadable · ${inCut.length} changed take${inCut.length === 1 ? '' : 's'} with clips in the current cut${inCut.length ? ` (${inCut.map((r) => r.name).join('; ')})` : ''}${unread ? ` · ${unread} take${unread === 1 ? '' : 's'} not read yet (the app cuts ${unread === 1 ? 'it' : 'them'} with the new engine)` : ''}`);
  if (!write) return;
  if (!changed.length) { console.log('nothing to write'); return; }
  const w = await recutWrite(film, rows);
  console.log(`backup: ${film.show(w.backup)} · written: ${w.written.length} take${w.written.length === 1 ? '' : 's'}${w.skipped.length ? ` · skipped (the app changed them meanwhile): ${w.skipped.join(', ')}` : ''}`);
}

main().catch((e) => { console.error(e instanceof Error ? e.message : e); process.exit(1); });
