// npx tsx scripts/film-status-test.ts
// The status command on a synthetic film in a temp folder (deleted after):
// the cut scene by scene as the Takes view numbers its shots; each take's job id, model, size and prompt version from
// its sent record, else from its job file and spend row, else "unknown"; Alma's verdict; whether it is in the cut; the
// cards that wait (answered and removed ones left out, as "Waiting for you" leaves them); the spend; the narrowing
// options; the default view kept short; and nothing written anywhere in the film. Never touches a real film.
import assert from 'node:assert/strict';
import { execFileSync } from 'node:child_process';
import { mkdirSync, mkdtempSync, readdirSync, rmSync, statSync, writeFileSync } from 'node:fs';
import os from 'node:os';
import path from 'node:path';

let n = 0;
const ok = (what: string, f: () => void) => { f(); n++; console.log(`ok · ${what}`); };

const root = mkdtempSync(path.join(os.tmpdir(), 'film-status-test-'));
try {
  const repo = path.join(root, 'repo');
  const dir = path.join(repo, 'assets', 'films', 'x');
  const F = 'assets/films/x';
  const put = (rel: string, body: string) => { mkdirSync(path.dirname(path.join(dir, rel)), { recursive: true }); writeFileSync(path.join(dir, rel), body); };
  const store: Record<string, unknown> = {};
  const take = (rel: string, secs: number, cuts: number[]) => {
    const abs = path.join(dir, rel);
    mkdirSync(path.dirname(abs), { recursive: true });
    execFileSync('/opt/homebrew/bin/ffmpeg', ['-v', 'error', '-f', 'lavfi', '-i', `color=c=gray:s=64x112:r=24:d=${secs}`, '-pix_fmt', 'yuv420p', '-y', abs]);
    const st = statSync(abs);
    store[rel] = { size: st.size, mtime: Math.floor(st.mtimeMs), seconds: secs, cuts, v: 2 };
  };
  take('generations/S1/takes/take1/S1-take1-480p.mp4', 6, [3]);
  take('generations/S1/takes/take2/S1-take2-480p.mp4', 6, [3]);
  take('generations/S2/takes/take1/S2-take1-480p.mp4', 4, [2]);
  put('harness/shots.json', JSON.stringify(store));
  put('brief.md', '# X\n');
  // take 1: its record of what was sent and Alma's verdict; take 2: a job file and its spend row; S2: nothing
  put('generations/S1/takes/take1/S1-take1-sent.json', JSON.stringify({ take: 'S1-take1', job_id: '11111111-aaaa-4bbb-8ccc-000000000001', model: 'seedance_2_5', settings: { resolution: '480p' }, prompt: { version: 'v3', text: 'PROMPT' } }));
  put('generations/S1/takes/take1/findings.md', 'Verdict: good — the fight holds.\n');
  put('generations/S1/takes/take2/S1-take2.jobid', '22222222-aaaa-4bbb-8ccc-000000000002\n');
  put('spend.md', [
    '# Spend', '',
    '| date | stage | service | job id | units | rate | cost | version or take | purpose |',
    '|---|---|---|---|---|---|---|---|---|',
    '| 2026-12-08 | 7 Takes | Higgsfield seedance_2_5, 480p draft | 11111111-aaaa-4bbb-8ccc-000000000001 | 6 s | 3 cr/s | 18 cr | S1 prompt v3, take 1 | S1 |',
    '| 2026-12-08 | 7 Takes | Higgsfield seedance_2_5, 1080p | 22222222-aaaa-4bbb-8ccc-000000000002 | 6 s | 6 cr/s | 36 cr | S1 prompt v4, take 2 | S1 again |',
    '| 2026-12-07 | 7 Takes | Higgsfield seedance_2_5, 480p draft | 33333333-aaaa-4bbb-8ccc-000000000003 | 4 s | 3 cr/s | 12 cr | S2 prompt v1, take 1 | S2 |', '',
  ].join('\n'));
  put('review/cards.json', JSON.stringify({ sections: [{ heading: 'Asks', cards: [
    { type: 'card', id: 'ASK-S2-keep', title: 'S2: keep take 1?', at: 'scenes', for: 'S2', ask: 'yes', updated: '2026-12-08T10:00:00Z' },
    { type: 'card', id: 'GO-S1-1080', title: 'S1 at 1080p', at: 'finish', for: 'S1', ask: 'go', cost: '36 credits', updated: '2026-12-08T11:00:00Z' },
    { type: 'card', id: 'ASK-done', title: 'Answered already', at: 'scenes', ask: 'yes', answer: true },
    { type: 'card', id: 'ASK-removed', title: 'Removed by the user', at: 'scenes', ask: 'yes' },
  ] }] }, null, 2));
  const clip = (id: string, src: string, from: number, to: number, at: number, label: string, scene: string) => ({ id, src: `${F}/${src}`, in: from, out: to, at, label, takeRef: { scene, take: label.split(' · ')[1] } });
  const pic = [
    clip('a', 'generations/S1/takes/take1/S1-take1-480p.mp4', 0, 3, 0, 'S1 · take 1 · shot 1', 'S1'),
    clip('b', 'generations/S1/takes/take2/S1-take2-480p.mp4', 3, 6, 3, 'S1 · take 2 · shot 2', 'S1'),
    clip('c', 'generations/S2/takes/take1/S2-take1-480p.mp4', 0, 2, 6, 'S2 · take 1 · shot 1', 'S2'),
    clip('d', 'generations/S2/takes/take1/S2-take1-480p.mp4', 2, 4, 8, 'S2 · take 1 · shot 2', 'S2'),
  ];
  put('cut/working.json', JSON.stringify({ rev: 7, version: 'v3', fps: 24, width: 1080, height: 1920, markers: [], tracks: [{ id: 'V1', kind: 'video', name: 'Picture', clips: pic }, { id: 'A1', kind: 'audio', name: 'Dialogue', clips: pic.map((c) => ({ ...c, id: `${c.id}a` })) }] }));
  const hdir = path.join(root, 'harness');
  mkdirSync(hdir, { recursive: true });
  writeFileSync(path.join(hdir, 'removed.json'), JSON.stringify({ x: { 'card:ASK-removed': { title: 'Removed by the user', at: '2026-12-08T12:00:00Z' } } }));

  const run = (...a: string[]) => {
    try { return { code: 0, out: execFileSync('node_modules/.bin/tsx', ['scripts/film-status.ts', '--repo', repo, ...(a.includes('--film') ? [] : ['--film', 'x']), ...a], { encoding: 'utf8', env: { ...process.env, HARNESS_FILM_REPO: repo, HARNESS_DIR: hdir } }) }; }
    catch (e) { const x = e as { status: number; stdout: string; stderr: string }; return { code: x.status, out: `${x.stdout}${x.stderr}` }; }
  };
  const snap = () => JSON.stringify(readdirSync(dir, { recursive: true }).sort().map((p) => [p, statSync(path.join(dir, String(p))).mtimeMs]));
  const before = snap();
  const d = run();

  ok('the default view: head, the cut by scene, the takes, the cards that wait, the spend; short', () => {
    assert.equal(d.code, 0, d.out);
    const lines = d.out.trim().split('\n');
    assert.match(lines[0], /^x · cut v3 \(rev 7\), 00:00:10:00 long, 24 fps$/);
    assert.match(d.out, /\n {2}S1 +00:00:00:00–00:00:06:00 {2}2 clips: take 1 shot 1 · take 2 shot 2\n/);
    assert.match(d.out, /\n {2}S2 +00:00:06:00–00:00:10:00 {2}2 clips: take 1 shots 1, 2\n/);
    assert.ok(lines.length <= 30, `${lines.length} lines`);
  });

  ok('each take: from its sent record; else its job file and spend row; else unknown; verdict and place in the cut', () => {
    assert.match(d.out, /\n {2}S1 · take 1 · 11111111-aaaa-4bbb-8ccc-000000000001 · Seedance 2\.5 · 480p · v3 · use · – · in: shot 1\n/);
    assert.match(d.out, /\n {2}S1 · take 2 · 22222222-aaaa-4bbb-8ccc-000000000002 · Seedance 2\.5 · 1080p · v4 · unknown · – · in: shot 2\n/);
    assert.match(d.out, /\n {2}S2 · take 1 · unknown · unknown · unknown · unknown · unknown · – · in: shots 1, 2\n/);
    assert.match(d.out, /Takes \(3: 3 in the cut\), the newest 3; --takes for all:/);
  });

  ok('the cards that wait: answered and removed ones left out, as "Waiting for you" does', () => {
    assert.match(d.out, /Cards waiting for the user \(2\):\n {2}GO-S1-1080 · go · finish · "S1 at 1080p" · cost 36 credits\n {2}ASK-S2-keep · yes · scenes · "S2: keep take 1\?"\n/);
    assert.doesNotMatch(d.out, /ASK-done|ASK-removed/);
  });

  ok('the spend total, net, over every row', () => {
    assert.match(d.out, /\nSpend: 66 cr net over 3 rows · today 0 cr \(0 rows\)\n?$/);
  });

  ok('--scene S2 narrows every part to the scene', () => {
    const s = run('--scene', 'S2');
    assert.equal(s.code, 0, s.out);
    assert.match(s.out, /· only S2\n/);
    assert.doesNotMatch(s.out, /\n {2}S1 /);
    assert.match(s.out, /Takes \(1 of S2: 1 in the cut\):/);
    assert.match(s.out, /Cards waiting for the user \(1\):\n {2}ASK-S2-keep/);
    assert.match(s.out, /Spend on S2 \(rows whose label names it\): 12 cr net over 1 rows/);
    assert.match(s.out, /the last rows .*\n {2}\d+ · 2026-12-07 · S2 prompt v1, take 1 · 12 cr · 33333333\n/);
  });

  ok('--takes, --cards, --spend print only their part', () => {
    const t = run('--takes');
    assert.doesNotMatch(t.out, /In the cut|Cards waiting|Spend/);
    assert.match(t.out, /Takes \(3: 3 in the cut\):/);
    const c = run('--cards');
    assert.doesNotMatch(c.out, /In the cut|Takes \(|Spend/);
    const sp = run('--spend');
    assert.match(sp.out, /by day: 12-07 12 cr · 12-08 54 cr/);
    assert.doesNotMatch(sp.out, /In the cut|Takes \(|Cards waiting/);
  });

  ok('refusals: no film, a bad scene id', () => {
    const bad = run('--scene', 'five');
    assert.equal(bad.code, 1);
    assert.match(bad.out, /^Refused: --scene is a scene id like S5/);
    const none = run('--film', 'nope');
    assert.equal(none.code, 1);
    assert.match(none.out, /^Refused: there is no film folder/);
  });

  ok('nothing in the film folder was written or touched by any run', () => {
    assert.equal(snap(), before);
  });
} finally {
  rmSync(root, { recursive: true, force: true });
}
console.log(`\n${n} checks passed`);
