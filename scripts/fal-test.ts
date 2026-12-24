// npx tsx scripts/fal-test.ts
// fal.ai in the app (#33): the Settings row says whether FAL_KEY is set and never its value, with the same warnings as the
// studio's client (studio/tools/fal/fallib.py, compared string for string); FAL_KEY never reaches a program the server
// starts nor Alma; spend.md's fal.ai rows read as fal.ai dollars, Higgsfield rows as before; and the go card the studio's
// fal.py writes reads through the feed as an asking card. Runs fal.py with the studio's Python, with no key and no
// network (the price comes from the catalogue). Everything is in a temp folder, deleted after.
import { spawnSync } from 'node:child_process';
import { mkdirSync, mkdtempSync, rmSync, writeFileSync } from 'node:fs';
import os from 'node:os';
import path from 'node:path';

const STUDIO = path.resolve('studio');
const CATALOGUE = path.join(STUDIO, 'tools', 'fal', 'endpoints.json');
const FAL = path.join(STUDIO, 'tools', 'fal', 'fal.py');
const NEW_FILM = path.join(STUDIO, 'tools', 'film', 'new_film.py');
const KEY = `test-key-NOT-REAL-${Math.random().toString(16).slice(2)}`;
const HUNYUAN = 'fal-ai/hunyuan-3d/v3.1/pro/image-to-3d';
const SETTINGS = ['FAL_KEY', 'HARNESS_FAL_ENDPOINTS', 'HARNESS_FAL_DEFAULT_3D_TEXT', 'HARNESS_FAL_DEFAULT_3D_IMAGE', 'HARNESS_FAL_DEFAULT_IMAGE', 'HARNESS_FAL_DEFAULT_VOICE', 'HARNESS_FAL_BUDGET_EUR', 'HARNESS_FAL_EUR_PER_USD', 'HARNESS_FAL_ASK', 'HARNESS_FAL_TEST_URL'];

const root = mkdtempSync(path.join(os.tmpdir(), 'fal-test-'));
for (const k of SETTINGS) delete process.env[k];
process.env.HARNESS_DIR = path.join(root, 'harness');
process.env.HARNESS_FILM_REPO = STUDIO;
process.chdir(root); // .env.local is read from the working folder: this one, not the harness's

let checks = 0;
function check(what: string, ok: boolean, got?: unknown): void {
  checks++;
  if (!ok) { console.log(`FAIL · ${what}${got === undefined ? '' : ` · ${JSON.stringify(got).slice(0, 800)}`}`); throw new Error(`failed: ${what}`); }
  console.log(`ok · ${what}`);
}
const same = (a: unknown, b: unknown): boolean => JSON.stringify(a) === JSON.stringify(b);
const envLocal = (text: string): void => writeFileSync(path.join(root, '.env.local'), text);

async function main(): Promise<void> {
  const { pythonBin } = await import('../src/server/config');
  const { falSettings, falService, falBudgetDefault } = await import('../src/server/fal');
  const { childEnv } = await import('../src/server/childEnv');
  const { almaEnv } = await import('../src/server/claude/reserve');
  const { parseCost, readSpend } = await import('../src/server/films/read/spend');
  const { readFeed } = await import('../src/server/films/read/feed');
  const { Warnings } = await import('../src/server/films/util');
  const py = pythonBin();
  const env = (more: Record<string, string> = {}): NodeJS.ProcessEnv => {
    const e: NodeJS.ProcessEnv = { ...process.env, PYTHONDONTWRITEBYTECODE: '1', HARNESS_APP: root, ...more };
    for (const k of SETTINGS) if (!(k in more)) delete e[k];
    return e;
  };
  /** fallib.settings()'s warnings, the studio's words, with the same .env.local. */
  const pyWarnings = (): string[] => {
    const r = spawnSync(py, ['-c', 'import json, sys; sys.path.insert(0, sys.argv[1]); import fallib; print(json.dumps(fallib.settings()["warnings"]))', path.dirname(FAL)], { cwd: STUDIO, env: env(), encoding: 'utf8' });
    if (r.status !== 0) throw new Error(`fallib did not run with ${py}: ${r.stderr}`);
    return JSON.parse(r.stdout) as string[];
  };

  console.log('\n== the Settings row');
  const none = falSettings(CATALOGUE);
  const row = falService(none);
  check('no .env.local: no key', !none.keySet && row.state === 'no key', row);
  check('…its words', row.detail === 'no FAL_KEY: add FAL_KEY=… to .env.local in the harness folder (fal.ai › API keys); Higgsfield films do not need it', row.detail);
  check('…the catalogue\'s endpoints and €10', none.endpoints.length === 14 && none.budgetEur === 10 && none.ask === 'uncovered' && !none.warnings.length, none);
  check('…the image kind is listed: FLUX.2 text-to-image, its default (#51)', none.endpoints.some((e) => e.id === 'fal-ai/flux-2' && e.kind === 'image' && e.isDefault), none.endpoints);
  check('…a list endpoint is never a default: Hyper3D stock clips', none.endpoints.some((e) => e.kind === 'list') && !none.endpoints.some((e) => e.kind === 'list' && e.isDefault), none.endpoints);
  check('the defaults line', falBudgetDefault(none).value.startsWith('€10 a film (HARNESS_FAL_BUDGET_EUR), unless the brief says "- fal budget: €N"; Blender films only'), falBudgetDefault(none));

  envLocal(`FAL_KEY="${KEY}"\n`);
  const keyed = falSettings(CATALOGUE);
  const keyedRow = falService(keyed);
  check('FAL_KEY in .env.local: key present', keyed.keySet && keyedRow.state === 'key present', keyedRow);
  check('…the detail names what is on, the prices\' date and the cap', /^14 endpoints on: Tripo H3\.1 text-to-3D \(default\), Tripo v2\.5 image-to-3D \(default\), TRELLIS 2, .*ElevenLabs v4 \(default\), .* · prices checked \d{4}-\d\d-\d\d · €10 a film$/.test(keyedRow.detail ?? ''), keyedRow.detail);
  check('…and never the key\'s value', !JSON.stringify({ keyed, keyedRow, d: falBudgetDefault(keyed) }).includes(KEY));

  envLocal(`FAL_KEY=${KEY}\nHARNESS_FAL_ENDPOINTS=fal-ai/trellis-2,tripo3d/h3.1/text-to-3d\nHARNESS_FAL_DEFAULT_3D_IMAGE=fal-ai/trellis-2\nHARNESS_FAL_BUDGET_EUR=80\nHARNESS_FAL_ASK=always\n`);
  const set = falSettings(CATALOGUE);
  check('settings without code: endpoints, default, cap, ask', same(set.endpoints.map((e) => [e.id, e.isDefault]), [['fal-ai/trellis-2', true], ['tripo3d/h3.1/text-to-3d', true]]) && set.budgetEur === 80 && set.budgetFrom === 'setting' && set.ask === 'always' && !set.warnings.length, set);

  envLocal(`HARNESS_FAL_ENDPOINTS=nope/x,fal-ai/trellis-2\nHARNESS_FAL_DEFAULT_3D_IMAGE=fal-ai/meshy/v6/image-to-3d\nHARNESS_FAL_DEFAULT_3D_TEXT=fal-ai/trellis-2\nHARNESS_FAL_BUDGET_EUR=lots\nHARNESS_FAL_EUR_PER_USD=-1\nHARNESS_FAL_ASK=sometimes\n`);
  const bad = falSettings(CATALOGUE);
  check('bad settings: six warnings', bad.warnings.length === 6 && bad.budgetEur === 10 && bad.ask === 'uncovered', bad.warnings);
  check('…the studio\'s words, string for string', same(bad.warnings, pyWarnings()), { app: bad.warnings, studio: pyWarnings() });
  check('…shown on the row', falService(bad).detail?.includes(bad.warnings[0]) ?? false);

  envLocal(`HARNESS_FAL_ENDPOINTS=${HUNYUAN}\nHARNESS_FAL_DEFAULT_3D_IMAGE=${HUNYUAN}\n`);
  const hy = falSettings(CATALOGUE);
  check('Hunyuan3D named: never on, the licence words', !hy.endpoints.some((e) => e.id === HUNYUAN) && hy.warnings[0] === `HARNESS_FAL_ENDPOINTS: ${HUNYUAN} stays off: Hunyuan3D's licence does not cover the EU`, hy.warnings);
  check('…the same words as the studio\'s', same(hy.warnings, pyWarnings()), { app: hy.warnings, studio: pyWarnings() });

  envLocal('HARNESS_FAL_ENDPOINTS=hyper3d/rigging\n');
  const h3d = falSettings(CATALOGUE);
  check('a list endpoint is on with its parent: hyper3d/rigging brings its stock clips', same(h3d.endpoints.map((e) => [e.id, e.isDefault]), [['hyper3d/rigging', true], ['hyper3d/rigging/animations', false]]) && !h3d.warnings.length, h3d);
  envLocal('HARNESS_FAL_ENDPOINTS=tripo3d/h3.1/text-to-3d\n');
  check('…and off without it', !falSettings(CATALOGUE).endpoints.some((e) => e.kind === 'list'), falSettings(CATALOGUE).endpoints);

  envLocal('HARNESS_FAL_DEFAULT_VOICE=fal-ai/kokoro/american-english\n');
  const voice = falSettings(CATALOGUE);
  check('HARNESS_FAL_DEFAULT_VOICE: Kokoro is the default voice', voice.endpoints.find((e) => e.id === 'fal-ai/kokoro/american-english')?.isDefault === true && !voice.warnings.length, voice);
  envLocal('HARNESS_FAL_DEFAULT_VOICE=fal-ai/minimax/voice-clone\nHARNESS_FAL_ENDPOINTS=fal-ai/minimax/voice-clone,fal-ai/trellis-2\n');
  const notVoice = falSettings(CATALOGUE);
  check('…a voice-clone endpoint is not a voice default: the studio\'s words', notVoice.warnings.length === 1 && same(notVoice.warnings, pyWarnings()), { app: notVoice.warnings, studio: pyWarnings() });
  envLocal('HARNESS_FAL_DEFAULT_IMAGE=fal-ai/trellis-2\n');
  const notImage = falSettings(CATALOGUE);
  check('HARNESS_FAL_DEFAULT_IMAGE: a 3D endpoint is not an image default: the studio\'s words', same(notImage.warnings, ['HARNESS_FAL_DEFAULT_IMAGE: fal-ai/trellis-2 is not an image endpoint; fal-ai/flux-2 is the default']) && same(notImage.warnings, pyWarnings()), { app: notImage.warnings, studio: pyWarnings() });

  console.log('\n== FAL_KEY never leaves the server');
  check('childEnv drops FAL_KEY', same(childEnv({}, { FAL_KEY: 'x', PATH: '/bin' } as unknown as NodeJS.ProcessEnv), { PATH: '/bin' }));
  check('Alma\'s environment has no FAL_KEY', !('FAL_KEY' in almaEnv({ FAL_KEY: 'x', PATH: '/bin' } as unknown as NodeJS.ProcessEnv)));
  const { localCommand } = await import('../src/server/edit/localWords');
  process.env.FAL_KEY = KEY;
  const words = (['mlx', 'whisper'] as const).map((e) => localCommand(e, '/f/t.mp4', '/o.json').env);
  delete process.env.FAL_KEY;
  check('the local word models (uv, faster-whisper) get no FAL_KEY', words.every((e) => !('FAL_KEY' in e) && e.PYTHONDONTWRITEBYTECODE === '1'));

  console.log('\n== spend.md: fal.ai dollars, Higgsfield credits as before');
  const fal = 'fal.ai · Tripo v2.5 image-to-3D';
  const about = parseCost('about $0.30 (€0.28)', fal);
  check('"about $0.30 (€0.28)": fal.ai $0.30, an estimate', same(about.cost, { usd: [{ amount: 0.3, service: 'fal.ai' }] }) && about.estimate && !about.unpriced, about);
  check('"$0.28 (€0.26)": fal.ai $0.28, settled', same(parseCost('$0.28 (€0.26)', fal).cost, { usd: [{ amount: 0.28, service: 'fal.ai' }] }) && !parseCost('$0.28 (€0.26)', fal).estimate);
  check('"$0 (failed: image_load_error)": fal.ai $0', same(parseCost('$0 (failed: image_load_error)', fal).cost, { usd: [{ amount: 0, service: 'fal.ai' }] }));
  check('"about $0.012 (€0.0112)", a FLUX picture: fal.ai $0.012, not $0.01 (#51)', same(parseCost('about $0.012 (€0.0112)', 'fal.ai · FLUX.2 text-to-image').cost, { usd: [{ amount: 0.012, service: 'fal.ai' }] }));
  check('"about $0.0044 (€0.0041)", a voice take: fal.ai $0.0044, not $0', same(parseCost('about $0.0044 (€0.0041)', 'fal.ai · ElevenLabs v4').cost, { usd: [{ amount: 0.0044, service: 'fal.ai' }] }));
  check('a Higgsfield row is still credits', same(parseCost('3 cr', 'Higgsfield · seedance_2_5').cost, { credits: 3 }));

  const film = path.join(root, 'assets', 'films', 'fal-film');
  mkdirSync(path.dirname(film), { recursive: true });
  const made = spawnSync(py, [NEW_FILM, film, '--title', 'Fal Film', '--code', 'FF', '--video', 'blender', '--style', 'blocky'], { cwd: STUDIO, env: env(), encoding: 'utf8' });
  check('new_film.py --video blender', made.status === 0, made.stderr);
  const table = '\n| date | stage | service | job id | units | rate | cost | version or take | purpose | the user\'s go |\n|---|---|---|---|---|---|---|---|---|---|\n';
  writeFileSync(path.join(film, 'spend.md'), `# Spend\n${table}`
    + '| 2026-12-21 | 2 Characters | Higgsfield · soul_cinematic 2k | 1 job | 20 images | 0.12 cr | 2.4 cr | C01 r1 | faces | the script lock |\n'
    + `| 2026-12-21 | 2 Characters | ${fal} | 11111111-2222-4333-8444-555555555555 | 1 request | $0.30 a request | about $0.30 (€0.28) | C01 model v1 source | C01 Anna model | go on GO-FAL-C01-model-1 |\n`
    + `| 2026-12-21 | 2 Characters | ${fal} | 21111111-2222-4333-8444-555555555555 | 1 request | $0.30 a request | $0.28 (€0.26) | C01 model v2 source | C01 Anna model | go on GO-FAL-C01-model-2 |\n`
    + `| 2026-12-21 | 2 Characters | ${fal} | 31111111-2222-4333-8444-555555555555 | 1 request | $0.30 a request | $0 (failed: image_load_error) | C01 model v3 source | C01 Anna model | go on GO-FAL-C01-model-3 |\n`);
  const ctx = { dir: film, warn: new Warnings() };
  const spend = await readSpend(ctx);
  check('readSpend: four rows, Higgsfield credits and fal.ai dollars apart', spend?.lines.length === 4 && same(spend.total, { credits: 2.4, usd: [{ service: 'fal.ai', amount: 0.58 }] }) && !ctx.warn.list.length, { total: spend?.total, w: ctx.warn.list });
  check('…the job ids read', same(spend?.lines.map((l) => l.jobId?.slice(0, 1)), [undefined, '1', '2', '3']), spend?.lines.map((l) => l.jobId));

  console.log('\n== the card fal.py writes reads through the feed');
  const { FEED_PLACES } = await import('../src/server/types');
  const places = spawnSync(py, ['-c', 'import json, sys; sys.path.insert(0, sys.argv[1]); import fallib; print(json.dumps(fallib.FEED_PLACES))', path.dirname(FAL)], { cwd: STUDIO, env: env(), encoding: 'utf8' });
  check('fallib.FEED_PLACES is the app\'s FEED_PLACES', same(JSON.parse(places.stdout || 'null'), FEED_PLACES), { studio: places.stdout, app: FEED_PLACES });
  mkdirSync(path.join(film, 'cast', 'C01-anna'), { recursive: true });
  writeFileSync(path.join(film, 'cast', 'C01-anna', 'pick.png'), 'png');
  writeFileSync(path.join(root, 'input.json'), JSON.stringify({ image_url: { file: 'cast/C01-anna/pick.png' } }));
  envLocal('');
  const q = spawnSync(py, [FAL, 'quote', film, '--endpoint', 'tripo3d/tripo/v2.5/image-to-3d', '--input', path.join(root, 'input.json'), '--for', 'C01', '--kind', 'model', '--what', 'C01 Anna model', '--stage', '2 Characters', '--label', 'C01 model v1 source'], { cwd: STUDIO, env: env(), encoding: 'utf8' });
  check('fal.py quote, no key: the catalogue\'s price', q.status === 0 && /^quote C01-model-1: €[\d.]+ \(about \$0\.30, price table, checked \d{4}-\d\d-\d\d\); waits for the go on GO-FAL-C01-model-1\n$/.test(q.stdout), { out: q.stdout, err: q.stderr });
  const feed = await readFeed({ dir: film, warn: new Warnings() }, 'fal-film');
  const card = feed.cards.find((c) => c.id === 'GO-FAL-C01-model-1');
  check('an asking go card at sheet for C01', !!card && card.place === 'sheet' && card.placed === 'card' && same(card.ids, ['C01']) && card.ask?.kind === 'go' && !card.ask.answer, card);
  check('…with no feed warning', !feed.warnings.length, feed.warnings);

  console.log(`\n${checks} checks passed`);
}

main().then(() => rmSync(root, { recursive: true, force: true }), (e: unknown) => {
  rmSync(root, { recursive: true, force: true });
  console.error(e);
  process.exit(1);
});
