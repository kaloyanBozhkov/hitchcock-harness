// npx tsx scripts/optional-folders-test.ts
// An optional folder that hangs never holds up a page (src/server/films/optional.ts; a final-cuts folder once
// did not answer and GET /api/films stalled ~50 s at a time). On temp folders, with a stand-in for the listing child:
// for a "hanging" folder it starts `sh -c 'trap "" TERM; sleep 30'`, a child that ignores SIGTERM like one stuck on
// a blocked folder may. Checks:
// - a folder that answers: listed as before
// - the first read of a hanging folder returns "not available" within the 1 s bound; the place is "not answering"
//   (named for the sidebar, logged once)
// - later reads during the back-off are instant and start no child; reads at the same moment start only one
// - the child that timed out ignored SIGTERM and is gone after the SIGKILL; never more than one alive per place
// - the background check, one at a time with a growing wait, brings the place back as soon as it answers
// - the registry built with a hanging final-cuts root: bounded, delivered films kept from the last reading, the
//   second build instant; a stale kept registry answers at once while one rebuild runs behind it
// Nothing outside the temp folder is read or written.
import assert from 'node:assert/strict';
import { spawn as realSpawn, type ChildProcess } from 'node:child_process';
import { mkdirSync, mkdtempSync, rmSync, writeFileSync } from 'node:fs';
import os from 'node:os';
import path from 'node:path';

const root = mkdtempSync(path.join(os.tmpdir(), 'hh-optional-'));
const repo = path.join(root, 'repo');
const synced = path.join(root, 'synced', 'final cuts');
const fine = path.join(root, 'fine');
process.env.HARNESS_OPTIONAL_BACKOFF_MS = '400,800';
process.env.HARNESS_OPTIONAL_PROBE_MS = '500';
process.env.HARNESS_PUBLISHED_LINKS = path.join(root, 'Published links.md');
process.env.HARNESS_FLOW_DIR = path.join(root, 'studio', 'flow');
process.env.HARNESS_NO_CUT_WATCH = '1';
process.env.HARNESS_DIR = path.join(root, 'harness');
process.env.HARNESS_FILM_REPO = repo;
process.env.HARNESS_OTHER_REPOS = '';
process.env.HARNESS_FINAL_CUTS = synced;
process.env.HARNESS_DRIVE_ROOT = root;
process.chdir(root);

const put = (p: string, body = 'x') => { mkdirSync(path.dirname(p), { recursive: true }); writeFileSync(p, body); };
put(path.join(fine, 'a.txt'));
mkdirSync(path.join(fine, 'sub'));
put(path.join(repo, 'films.txt'), 'gone-out\n');
put(path.join(repo, 'assets', 'films', 'gone-out', 'brief.md'), '# Gone Out\n\nStarted: 2026-11-20\n');
put(path.join(synced, '2026-11-28 Gone Out', 'Social kit', 'Gone Out - FINAL captioned.mp4'));
put(process.env.HARNESS_PUBLISHED_LINKS, '# Published links\n');

let hanging = new Set<string>();
const children: ChildProcess[] = [];
const alive = (c: ChildProcess) => c.exitCode === null && c.signalCode === null;
const aliveUnder = (dir: string) => children.filter((c) => alive(c) && (c as unknown as { at: string }).at.startsWith(dir)).length;
const stand = ((cmd: string, args: string[], opts: object) => {
  const at = [...args, (opts as { cwd?: string }).cwd ?? ''].find((a) => a.startsWith(root)) ?? '';
  const hang = [...hanging].some((h) => at.startsWith(h));
  const c = hang ? realSpawn('/bin/sh', ['-c', 'trap "" TERM; sleep 30'], opts as never) : realSpawn(cmd, args, opts as never);
  (c as unknown as { at: string }).at = at;
  children.push(c);
  return c;
}) as unknown as typeof realSpawn;
const logs: string[] = [];
const wait = (ms: number) => new Promise((r) => setTimeout(r, ms));
const timed = async <T>(fn: () => Promise<T>): Promise<[T, number]> => { const t = Date.now(); const v = await fn(); return [v, Date.now() - t]; };

async function main() {
  const opt = await import('../src/server/films/optional');
  const { listSlow } = await import('../src/server/films/util');
  opt.setOptionalDeps({ spawn: stand, log: (l) => logs.push(l) });
  let pass = 0;
  const ok = (cond: unknown, msg: string) => { assert.ok(cond, msg); pass++; };

  // a folder that answers
  const got = await listSlow(fine);
  ok(JSON.stringify(got) === JSON.stringify([{ name: 'a.txt', dir: false }, { name: 'sub', dir: true }]), `listed as before: ${JSON.stringify(got)}`);

  // a hanging place: bounded, marked, logged once
  const hang = path.join(root, 'nas');
  mkdirSync(hang);
  opt.registerPlace(hang, 'the NAS');
  hanging.add(hang);
  const spawnedBefore = children.length;
  // three reads at the same moment (inside the place): one child only
  const [[a, b, c], ms] = await timed(() => Promise.all([listSlow(hang), listSlow(path.join(hang, 'x')), listSlow(hang)]));
  ok(a === undefined && b === undefined && c === undefined, 'not available');
  ok(ms >= opt.ASK_MS - 50 && ms < opt.ASK_MS + 400, `the first read waited the 1 s bound, no more (${ms} ms)`);
  ok(children.length - spawnedBefore === 1, `one child for three reads at once (${children.length - spawnedBefore})`);
  ok(opt.notAnswering().includes('the NAS'), 'named as not answering');
  ok(logs.filter((l) => /the NAS not answering/.test(l)).length === 1, 'logged once');
  // during the back-off: instant, no child
  const [, ms2] = await timed(async () => { for (let i = 0; i < 20; i++) await listSlow(hang); });
  ok(ms2 < 50, `20 reads during the back-off took ${ms2} ms`);
  ok(children.length - spawnedBefore === 1, 'no new child during the back-off');
  ok(aliveUnder(hang) <= 1, 'at most one child alive');
  // the timed-out child ignored SIGTERM: SIGKILL 2 s later takes it; still at most one alive meanwhile
  await wait(2400);
  ok(aliveUnder(hang) <= 1, 'at most one child alive while the checks fail');
  // the background checks: each a single child, killed in turn; logged still once
  await wait(1500);
  ok(logs.filter((l) => /the NAS not answering/.test(l)).length === 1, 'a failed check logs nothing new');
  ok(opt.notAnswering().includes('the NAS'), 'still not answering');
  ok(logs.some((l) => /ignored SIGTERM; sent SIGKILL/.test(l)), 'the stuck child was sent SIGKILL');
  // it answers again: back to normal at the next check
  hanging = new Set();
  const t0 = Date.now();
  while (opt.notAnswering().includes('the NAS') && Date.now() - t0 < 6000) await wait(50);
  ok(!opt.notAnswering().includes('the NAS'), `back to normal ${Date.now() - t0} ms after it answers`);
  ok(logs.some((l) => /the NAS answering again/.test(l)), 'the recovery is logged');
  ok(JSON.stringify(await listSlow(hang)) === '[]', 'read normally again');
  await wait(2200);
  ok(children.filter(alive).length === 0, `no child left alive (${children.filter(alive).map((x) => x.pid).join(',')})`);

  // the registry, with the synced final cuts hanging after one good reading
  const { buildRegistry, getRegistry } = await import('../src/server/films/registry');
  const cfg = { filmRepo: repo, otherRepos: [], finalCuts: [synced], harnessDir: path.join(root, 'harness'), driveRoot: path.join(root, 'nodrive'), port: 0 } as never;
  const good = await buildRegistry(cfg);
  const gone = good.films.find((f) => f.slug === 'gone-out');
  ok(gone?.status === 'delivered', `delivered from a good reading (${gone?.status})`);
  hanging.add(synced);
  const [slow, msA] = await timed(() => buildRegistry(cfg));
  ok(msA < opt.ASK_MS + 600, `a build with the final cuts hanging took ${msA} ms`);
  ok(slow.films.find((f) => f.slug === 'gone-out')?.status === 'delivered', 'the last reading keeps it delivered');
  ok(slow.notAnswering?.includes('final cuts (synced)'), `the registry names it: ${JSON.stringify(slow.notAnswering)}`);
  const [, msB] = await timed(() => buildRegistry(cfg));
  ok(msB < 300, `the next build skips it: ${msB} ms`);
  ok(aliveUnder(synced) <= 1, 'one child at most under the final cuts');
  // getRegistry: the first waits for a build, a stale one answers at once with one rebuild behind it
  await getRegistry();
  const [, msC] = await timed(() => getRegistry(1).then(() => getRegistry(1)).then(() => getRegistry(1)));
  ok(msC < 30, `a stale registry answered at once (${msC} ms)`);

  hanging = new Set();
  opt.resetOptional();
  await wait(2200);
  ok(children.filter(alive).length === 0, 'no child left alive at the end');
  console.log(`optional-folders-test: ok (${pass} checks)`);
}

main()
  .catch((e) => { console.error(e); process.exitCode = 1; })
  .finally(() => { for (const c of children) if (alive(c) && c.pid) try { process.kill(-c.pid, 'SIGKILL'); } catch { /* gone */ } rmSync(root, { recursive: true, force: true }); });
