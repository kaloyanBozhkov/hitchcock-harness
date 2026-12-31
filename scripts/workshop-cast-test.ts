// npx tsx scripts/workshop-cast-test.ts
// "Cast from the Workshop" on a Blender film's Characters page (src/server/workshop/cast.ts, its two routes, the film's
// reader), on a temp library and films, with the studio's own model.py, a dry-run Alma and a stand-in for Blender: which
// characters are offered and why another isn't; only the owner's click casts, only the approved version the page showed,
// with the files and the style it must have, and nothing is written else; the default voice comes along when it may be
// used, the film's own stays, and without one the page is told; the height and a character that has a model are asked
// first; two at once; a cast cut off is taken back on the next look; Alma is told; the Characters page then has the 3D
// character in place of a face, clothing, a sheet and an element; a film in a universe is offered that one's characters first and any
// other behind one line; a Higgsfield film has none of it. Temp folder deleted.
import { AsyncLocalStorage } from 'node:async_hooks';
import { spawnSync } from 'node:child_process';
import { createHash } from 'node:crypto';
import { chmodSync, cpSync, existsSync, mkdirSync, mkdtempSync, readdirSync, readFileSync, realpathSync, rmSync, statSync, writeFileSync } from 'node:fs';
import os from 'node:os';
import path from 'node:path';

(globalThis as { AsyncLocalStorage?: unknown }).AsyncLocalStorage = AsyncLocalStorage;

const root = realpathSync(mkdtempSync(path.join(os.tmpdir(), 'workshop-cast-test-')));
const STUDIO = path.resolve('studio');
const studio = path.join(root, 'studio');                 // the app's film repo: its own films, the studio's tools
const library = path.join(studio, 'assets', 'library');
const films = path.join(studio, 'assets', 'films');
mkdirSync(library, { recursive: true });
for (const d of ['tools', 'styles', 'templates']) cpSync(path.join(STUDIO, d), path.join(studio, d), { recursive: true, filter: (f) => !f.includes('__pycache__') });
const blender = path.join(root, 'blender');
const put = (file: string, data: unknown = 'x'): string => { mkdirSync(path.dirname(file), { recursive: true }); writeFileSync(file, typeof data === 'string' ? data : JSON.stringify(data)); return file; };
Object.assign(process.env, {
  HARNESS_FILM_REPO: studio, HARNESS_DRIVE_ROOT: path.join(studio, 'assets'), HARNESS_LIBRARY: library, HARNESS_DIR: path.join(root, 'harness'),
  TMPDIR: put(path.join(root, 'tmp', 'x')).slice(0, -2),   // its own: another run beside it leaves folders there too
  HARNESS_ALMA_DRYRUN: '1', HARNESS_ALMA_DRYRUN_FILE: path.join(root, 'told.jsonl'), HARNESS_NO_CUT_WATCH: '1', PYTHONDONTWRITEBYTECODE: '1', BLENDER_BIN: blender,
});
for (const k of Object.keys(process.env)) if (k === 'MOCK' || k === 'FAL_KEY' || k.startsWith('HARNESS_FAL_')) delete process.env[k];

let checks = 0;
function check(what: string, ok: boolean, got?: unknown): void {
  checks++;
  if (!ok) { console.log(`FAIL · ${what}${got === undefined ? '' : ` · ${JSON.stringify(got).slice(0, 900)}`}`); throw new Error(`failed: ${what}`); }
  console.log(`ok · ${what}`);
}
const json = <T = Record<string, unknown>>(file: string): T => JSON.parse(readFileSync(file, 'utf8')) as T;
/** Every file under a folder with its content: to tell that nothing was written. */
const tree = (dir: string): string => JSON.stringify((readdirSync(dir, { recursive: true }) as string[]).sort().map((f) => [f, statSync(path.join(dir, f)).isFile() ? readFileSync(path.join(dir, f), 'base64') : '']));

// a Blender that makes the names in a text file, as cast_model.py would (blender_run.py gives it -P <script> -- <args>)
const works = `#!/bin/sh
while [ $# -gt 0 ]; do case "$1" in --from) F=$2;; --to) T=$2;; --cid) C=$2;; --names) N=$2;; esac; shift; done
[ -e "$0.wait" ] && { touch "$0.on"; while [ -e "$0.wait" ]; do sleep 0.05; done; }
sed "s/C01-/$C-/g" "$F" > "$T"; echo "{\\"C01-model\\": \\"$C-model\\", \\"C01-rig\\": \\"$C-rig\\"}" > "$N"
`;
const setBlender = (text: string) => { put(blender, text); chmodSync(blender, 0o755); };
setBlender(works);

async function main(): Promise<void> {
  const { pythonBin } = await import('../src/server/config');
  const python = pythonBin();
  process.chdir(root);                                   // the app's .env.local is this folder's from here on
  for (const k of ['FAL_KEY']) delete process.env[k];
  const { workAsyncStorage } = await import('next/dist/server/app-render/work-async-storage.external');
  const { workshopView } = await import('../src/server/workshop/view');
  const act = await import('../src/app/api/workshop/[id]/[act]/route');
  const castRoute = await import('../src/app/api/workshop/[id]/cast/route');
  const listRoute = await import('../src/app/api/films/[film]/castables/route');
  const { getFilmState, invalidateFilmState } = await import('../src/server/films/state');
  type Castables = import('../src/server/workshop/cast').Castables;
  type Done = import('../src/server/workshop/cast').CastDone;
  const py = (...args: string[]) => { const r = spawnSync(python, [path.join(studio, 'tools', 'blender', 'model.py'), ...args], { cwd: studio, encoding: 'utf8', env: process.env }); return { code: r.status, out: `${r.stdout}${r.stderr}` }; };

  const PAGE = { host: 'localhost:8800', origin: 'http://localhost:8800', 'sec-fetch-site': 'same-origin', 'sec-fetch-mode': 'cors' };
  const inNext = <T,>(run: () => Promise<Response>) => (workAsyncStorage.run({ route: '/api', forceStatic: true } as never, run) as Promise<Response>).then(async (r) => ({ status: r.status, body: (await r.json()) as T }));
  const button = (id: string, name: string, body: object) => inNext<{ error?: string }>(() => act.POST(new Request(`http://localhost:8800/api/workshop/${id}/${name}`, { method: 'POST', body: JSON.stringify(body), headers: PAGE }), { params: Promise.resolve({ id, act: name }) } as never));
  const list = (film = 'reel') => inNext<Castables & { error?: string }>(() => listRoute.GET(new Request('http://localhost:8800/'), { params: Promise.resolve({ film }) } as never));
  const press = (id: string, body: object, headers: Record<string, string> = PAGE) => inNext<{ done?: Done; ask?: { ask: string; was: number; is: number }; error?: string; details?: string }>(() => castRoute.POST(new Request(`http://localhost:8800/api/workshop/${id}/cast`, { method: 'POST', body: JSON.stringify({ film: 'reel', ...body }), headers }), { params: Promise.resolve({ id }) } as never));
  const told = () => (existsSync(process.env.HARNESS_ALMA_DRYRUN_FILE!) ? readFileSync(process.env.HARNESS_ALMA_DRYRUN_FILE!, 'utf8').trim().split('\n').filter(Boolean).map((l) => JSON.parse(l) as { film: string; text: string }) : []);

  /** Alma's messages, once there are `n`: she gets them a moment after the press. */
  const heard = async (n: number) => { for (let i = 0; i < 500 && told().length < n; i++) await new Promise((done) => setTimeout(done, 20)); return told(); };

  // ---- the films and the library
  const SCRIPT = '# Reel\n\n## IDs\n\n| what | id | this film |\n|---|---|---|\n| character | C01, C02 ... | C01 Bruno · C02 Rex (no lines) |\n\n## Script\n\n*v1, LOCKED by the user 2026-12-24.*\n\n### S1 · The bakery\n\n**BRUNO**\nNot again.\n';
  const film = (slug: string, video: string) => { const dir = path.join(films, slug); put(path.join(dir, 'brief.md'), `# ${slug}\n\nStarted 2026-12-24. Aspect ratio 9:16.\n\n${video}\n`); put(path.join(dir, 'script.md'), SCRIPT); put(path.join(dir, 'cast', 'C01-bruno', 'notes.md')); return dir; };
  const reel = film('reel', '- Video: Blender, style cute');
  film('old', '');
  const duo = film('duo', '- Video: Blender, style cute');
  put(path.join(studio, 'films.txt'), 'reel\nold\nduo\n');
  put(path.join(reel, 'previz', 'film.json'), { cast: { BRUNO: { height: 1.7, name: 'Bruno' } } });
  spawnSync(python, [path.join(studio, 'tools', 'blender', 'style.py'), 'copy', '--film', reel, 'cute'], { cwd: studio, env: process.env });

  /** A character handed in, and approved with the page's own press; `voice`: its default voice, chosen the same way. */
  const model = async (id: string, name: string, o: { style?: string; version?: number; approve?: boolean; voice?: string; height?: number } = {}) => {
    const dir = path.join(library, 'models', id);
    const style = o.style ?? 'cute';
    for (const a of [['new', id, '--name', name, '--type', 'character', '--style', style, '--asked', 'A baker'], ['bench', id, '--height', '1.0'], ['next', id]]) { const r = py(...a); if (r.code !== 0) throw new Error(r.out); }
    put(path.join(dir, 'v1', `${id}-model-v1.blend`), 'C01-model C01-rig');
    put(path.join(dir, 'v1', 'turntable.png'), 'png');
    put(path.join(dir, 'v1', 'model.json'), { id, name, version: 1, made: '2026-12-24', height: o.height ?? 1, style: { id: style, version: o.version ?? 2 }, provenance: { kind: 'built', by: 'modeler', base: null } });
    const h = py('hand-in', id, '--no-sheet', 'a test');
    if (h.code !== 0) throw new Error(h.out);
    if (o.voice) {
      put(path.join(dir, 'bench', 'voices', 'options', 'C01-r1-1.mp3'), o.voice === 'Roger' ? 'a recording' : `a recording of ${o.voice}`);
      put(path.join(dir, 'bench', 'voices', 'options.json'), { C01: { name, options: [{ option: 1, round: 'r1', kind: 'fal', file: 'voices/options/C01-r1-1.mp3', f0: 112.4, seconds: 3, fal: { endpoint: 'elevenlabs/tts/eleven-v4', voice: o.voice, settings: { stability: 0.5 } } }] } });
      const v = (await workshopView(id))!.voice!.rounds[0].options[0];
      const r = await button(id, 'voice', { key: v.key, of: v.of });
      if (r.status !== 200) throw new Error(r.body.error);
    }
    if (o.approve !== false) { const v = (await workshopView(id))!.versions[0]; const r = await button(id, 'approve', { v: 1, files: v.files }); if (r.status !== 200) throw new Error(r.body.error); }
    return dir;
  };
  const baker = await model('baker', 'Grumpy baker', { voice: 'Roger' });
  await model('quiet', 'Quiet one', { height: 1.2 });
  await model('singer', 'Singer', { height: 1.4, voice: 'Aria' });
  await model('waits', 'Still waiting', { approve: false });
  await model('square', 'Square man', { style: 'blocky' });
  await model('early', 'Early one', { version: 1 });
  // an approval nobody clicked: anything on this Mac can write one
  const forge = await model('forged', 'Forged', { approve: false });
  { const m = json<{ approvals: unknown[]; rounds: { handed: string }[] }>(path.join(forge, 'meta.json')); m.approvals = [{ v: 1, at: m.rounds[0].handed, by: 'owner' }]; put(path.join(forge, 'meta.json'), m); }

  // ---- what is offered
  let r = await list();
  const of = (id: string) => r.body.models.find((m) => m.id === id)!;
  check('the characters that can be cast come first, with their voice, height and picture', r.status === 200 && r.body.models.slice(0, 3).every((m) => !m.cannot) && 'name' in of('baker').voice && (of('baker').voice as { name: string }).name === 'Roger' && of('baker').height === 1 && of('baker').v === 1 && of('baker').picture === 'v1/turntable.png', r.body);
  check('…each other one says why it can\'t, in plain words', of('waits').cannot === 'No version of it is approved yet.' && of('square').cannot === 'It is made in the style Blocky, and this film is in Cute.' && /no record that v1 was approved as it is now/.test(of('forged').cannot ?? ''), r.body.models.map((m) => m.cannot));
  check('…one made in a version of the style with other proportions can be, and says what differs', !of('early').cannot && JSON.stringify(of('early').older) === JSON.stringify({ made: 1, parts: ['proportions'] }) && !of('baker').older, of('early'));
  check('…and one without a voice says so', 'why' in of('quiet').voice);
  check('the people of the film are those of its script, and the next id is free', JSON.stringify(r.body.people) === JSON.stringify([{ cid: 'C01', name: 'Bruno' }, { cid: 'C02', name: 'Rex', silent: true }]) && r.body.free === 'C03', r.body);
  const no = await list('old');
  check('a Higgsfield film: no list at all', no.status === 409 && /not made in Blender/.test(no.body.error ?? ''), no);

  // ---- a film in a universe: its characters first, the others offered all the same (nothing is cast yet)
  const { castOffer, inFilm } = await import('../src/components/cast/offer');
  const asIs = JSON.stringify(r.body);
  const universe = (id: string, name: string, characters: string[], was: string[] = []) => put(path.join(library, 'universes', id, 'universe.json'), { format: 1, id, name, was, characters });
  const inUniverse = async (project: string) => { const brief = path.join(reel, 'brief.md'); const was = readFileSync(brief, 'utf8'); writeFileSync(brief, was.replace('- Video:', `- Project: ${project}\n- Video:`)); try { return (await list()).body; } finally { writeFileSync(brief, was); } };
  const offered = (b: Castables) => { const o = castOffer(b); return [o.ready.map((m) => m.id).sort(), o.notReady.map((m) => m.id).sort(), o.others.map((m) => m.id).sort(), o.line]; };
  const whole = offered(r.body);
  universe('sunny-bakery', 'Sunny Bakery', ['baker', 'quiet', 'waits'], ['The Bakery']);
  universe('moon-radio', 'Moon Radio', ['square', 'waits']);
  universe('empty', 'Night Shift', []);
  check('universes there, the film in none: the list is the same, byte for byte', JSON.stringify((await list()).body) === asIs && whole[2].length === 0 && whole[3] === '4 characters of the Workshop are ready for this film.', whole);
  check('…a project that is no universe: the same', JSON.stringify(await inUniverse('Some Project')) === asIs);
  let u = await inUniverse('sunny bakery');
  check('in one: its characters, those that are ready first, and all others behind one line', JSON.stringify(u.universe) === '{"id":"sunny-bakery","name":"Sunny Bakery"}' && JSON.stringify(offered(u)) === JSON.stringify([['baker', 'quiet'], ['waits'], ['early', 'forged', 'singer', 'square'], '2 characters of Sunny Bakery are ready for this film.']), offered(u));
  check('…each other one as it is offered anywhere: castable, or why not', JSON.stringify(u.models.map(({ outside, ...m }) => (void outside, m))) === JSON.stringify(r.body.models));
  check('…by the name it had before, too', (await inUniverse('The Bakery')).universe?.id === 'sunny-bakery');
  u = await inUniverse('Moon Radio');
  check('none of its characters is ready: said by its name', offered(u)[3] === 'None of Moon Radio’s characters is ready for this film yet. See why below.' && offered(u)[0].length === 0, offered(u));
  u = await inUniverse('Night Shift');
  check('nobody is in it: said, and everybody is below', offered(u)[3] === 'Night Shift has no characters yet. Put some in, in the Workshop, or look at the others below.' && offered(u)[2].length === r.body.models.length, offered(u));
  put(path.join(library, 'universes', 'sunny-bakery', 'universe.json'), '{');
  check('its file can\'t be read: the film counts as in none, and everybody shows', JSON.stringify(await inUniverse('Sunny Bakery')) === asIs);
  universe('sunny-bakery', 'Sunny Bakery', ['baker', 'quiet', 'waits'], ['The Bakery']);
  {
    const b = await inUniverse('Sunny Bakery');
    const there: Castables = { ...b, people: [{ cid: 'C01', name: 'Bruno', now: { version: 1, id: 'singer', v: 1 } }] };
    check('whoever is in this film already stands above, wherever they belong, and is not counted as its own', inFilm(there, 'singer') && castOffer(there).ready.some((m) => m.id === 'singer') && !castOffer(there).others.some((m) => m.id === 'singer') && castOffer(there).line === '2 characters of Sunny Bakery are ready for this film.', offered(there));
  }

  // ---- refused, nothing written
  const go = (id: string, more: object = {}) => { const m = r.body.models.find((x) => x.id === id)!; return { cid: 'C01', v: m.v, files: m.files, ...more }; };
  const before = tree(films), kept = tree(library);
  const refused = async (what: string, id: string, body: object, words: RegExp, status = 409, headers?: Record<string, string>) => {
    const x = await press(id, body, headers);
    check(`${what}: refused, nothing written`, x.status === status && words.test(x.body.error ?? '') && tree(films) === before && told().length === 0, x);
  };
  await refused('a call that is no click', 'baker', go('baker'), /owner’s own button/, 403, { host: 'localhost:8800' });
  await refused('a click from another site', 'baker', go('baker'), /owner’s own button/, 403, { ...PAGE, 'sec-fetch-site': 'cross-site' });
  await refused('not approved', 'waits', { cid: 'C01', v: 1, files: 'x' }, /^Not cast\. No version of it is approved yet\./);
  await refused('approved without a click', 'forged', go('forged'), /no record that v\d+ was approved as it is now/);
  await refused('another style', 'square', go('square'), /style Blocky/);
  await refused('other proportions, without the owner\'s yes to them', 'early', go('early'), /made in version 1 of this film’s style, and the page did not say so/);
  await refused('other files than the page showed', 'baker', go('baker', { files: 'sha256:x' }), /the page showed you another/);
  await refused('a person who is not there', 'baker', go('baker', { cid: 'C09' }), /not in this film any more/);
  await refused('someone new under an id that is somebody\'s by now', 'baker', go('baker', { cid: 'C02', added: true }), /^Not cast\. Rex joined this film meanwhile/);
  await refused('…or that is no longer the next free one', 'baker', go('baker', { cid: 'C07', added: true }), /people changed meanwhile/);
  await refused('no such character', 'nobody', { cid: 'C01', v: 1 }, /no such model/, 404);
  await refused('a Higgsfield film', 'baker', go('baker', { film: 'old' }), /not made in Blender/);
  await refused('no such film', 'baker', go('baker', { film: 'none' }), /no such film/, 404);
  const blend = path.join(baker, 'v1', 'baker-model-v1.blend');
  put(blend, 'C01-model C01-rig!');
  await refused('files changed since the approval', 'baker', go('baker'), /^Not cast\. Its files changed after it was approved\. Open it in the Workshop and ask for a new version\./);
  put(blend, 'C01-model C01-rig');
  setBlender('#!/bin/sh\necho "cast_model: it ran out of memory"\nexit 1\n');
  await refused('Blender fails', 'baker', go('baker', { cid: 'C02' }), /^Not cast\. Blender could not make the copy\. The film is as it was\./);
  check('…with Blender\'s own words apart', (await press('baker', go('baker', { cid: 'C02' }))).body.details === 'it ran out of memory');
  setBlender(works);

  // ---- cast, with its voice
  let x = await press('baker', go('baker'));
  check('the film has them at another height: asked first, nothing written', x.status === 200 && x.body.ask?.ask === 'height' && x.body.ask.was === 1.7 && x.body.ask.is === 1 && tree(films) === before, x);
  x = await press('baker', go('baker', { heightWas: 1.7 }));
  check('cast as Bruno, with its voice', x.status === 200 && x.body.done?.cid === 'C01' && x.body.done.name === 'Bruno' && x.body.done.version === 1 && x.body.done.height === 1 && x.body.done.voice === 'came' && x.body.done.voiceName === 'Roger' && !x.body.done.untold, x);
  const voice = json<Record<string, { voice_id: string; preview: string; source: string; fal: unknown }>>(path.join(reel, 'voices', 'cast.json')).C01;
  check('…the voice with its settings, its recording in the film', voice.voice_id === 'fal:elevenlabs/tts/eleven-v4#Roger' && JSON.stringify(voice.fal) === JSON.stringify({ endpoint: 'elevenlabs/tts/eleven-v4', voice: 'Roger', settings: { stability: 0.5 } }) && voice.source === 'library: model baker v1, its default voice' && readFileSync(path.join(reel, voice.preview), 'utf8') === 'a recording', voice);
  check('…pinned, at its height, and the film passes its check', JSON.stringify(json(path.join(reel, 'blender', 'cast.json'))) === JSON.stringify({ cast: { BRUNO: { cid: 'C01', version: 1, from: 'library:baker@v1' } } }) && json<{ cast: { BRUNO: { height: number } } }>(path.join(reel, 'previz', 'film.json')).cast.BRUNO.height === 1 && py('check', '--film', reel).code === 0, py('check', '--film', reel));
  check('…the library as it was, and still good', tree(library) === kept && py('check', 'baker').code === 0);
  const words = await heard(1);
  check('…Alma is told once, in the film\'s thread, what is done and that casting is never hers', words.length === 1 && words[0].film === 'reel' && words[0].text.startsWith('<harness-action kind="cast-model"') && /tag BRUNO/.test(words[0].text) && /Roger, came along/.test(words[0].text) && /never yours/.test(words[0].text), words);
  check('…each write is in the app\'s log', /cast baker as C01\trun\t.*reel/.test(readFileSync(path.join(root, 'harness', 'writes.log'), 'utf8')) && /cast baker as C01\twrite\tassets\/films\/reel\/voices\/cast\.json/.test(readFileSync(path.join(root, 'harness', 'writes.log'), 'utf8')));
  check('…no folder of the voice is left behind', !readdirSync(os.tmpdir()).some((n) => n.startsWith('hh-cast-voice-')));

  // ---- what the Characters page then shows
  const { castByKind } = await import('../src/components/lib/castKinds');
  const { flowOf } = await import('../src/components/lib/flow');
  const page = async (slug: string) => { invalidateFilmState(slug); const s = (await getFilmState(slug))!; return { s, cast: castByKind(s as never, flowOf(s as never, [])) }; };
  const shown = await page('reel');
  const bruno = shown.cast.all.find((m) => m.id === 'C01')!;
  check('the page has the 3D character and the voice, both done, and no face, clothing, sheet or element to make', bruno.state === 'done' && bruno.tiles.map((t) => `${t.label} ${t.mark}`).join() === '3D character done,Voice done' && bruno.avatar === 'cast/C01-bruno/pick-model.png', bruno.tiles);
  // …and every other page says the same: one answer (components/lib/needs.ts)
  const { castLines, stepWords } = await import('../src/components/characters/Cards');
  const { elementPart, needsNewElement } = await import('../src/components/lib/derive');
  const { blockOrder } = await import('../src/components/characters/CharacterView');
  const { takesReady } = await import('../src/components/edit/takesReady');
  const { castStatus } = await import('../src/components/pages/CharacterPage');
  const him = shown.s.characters.find((c) => c.id === 'C01')!;
  check('…the step pages, the elements page and every round ask him for nothing but his voice', castLines(him).map((l) => l.mark).join() === 'none,none,none,done,none' && blockOrder(him).join() === 'voice' && !needsNewElement(him) && elementPart(shown.s as never, [], him).state === 'done' && /1 needs none/.test(stepWords(shown.cast, 'elements')), [castLines(him), stepWords(shown.cast, 'elements')]);
  check('…his voice is called his own on every page, not by its file', him.voice?.rounds[0].candidates[0].note === 'Its own voice, from the Workshop', him.voice);
  put(path.join(reel, 'cast', 'C01b-bruno-apron', 'notes.md'));
  const looks = await page('reel');
  const withLook = looks.cast.all.find((m) => m.id === 'C01')!;
  check('…a second look of him has nothing to make', withLook.state === 'done' && withLook.of === 2 && withLook.looks.length === 0 && !!looks.s.characters.find((c) => c.id === 'C01b')?.model && looks.cast.stages.find((x) => x.key === 'clothing')!.of === looks.cast.all.length, [withLook, looks.cast.stages]);
  rmSync(path.join(reel, 'cast', 'C01b-bruno-apron'), { recursive: true });
  const asCast = (over: object) => { const s = { ...shown.s, ...over } as never; return castByKind(s, flowOf(s, [])); };
  const guests = { id: 'C06-C06', name: 'Guests', folder: 'cast/C06-C06-guests', extra: true, model: { version: 1 } };
  const group = asCast({ characters: [guests] }).all[0];
  check('…a group shown with one is asked for no group picture', group.state === 'done' && group.tiles.every((t) => t.mark !== 'todo') && castStatus(guests as never, []).dot === 'done', [group, castStatus(guests as never, [])]);
  const quiet = { ...him, voice: undefined };
  check('…a delivered film keeps a cast character that has no voice', asCast({ film: { ...shown.s.film, status: 'delivered' }, characters: [quiet] }).all.length === 1);
  const mixed = { ...shown.s, characters: [him, guests], video: { backend: 'blender', style: 'cute', scenes: { S2: { backend: 'higgsfield' } } }, scenes: [{ id: 'S1', takes: [], promptVersions: [] }, { id: 'S2', takes: [], promptVersions: [] }] };
  const missing = JSON.stringify(takesReady(mixed as never, ['S1', 'S2']));
  check('…a film with a Higgsfield scene in it asks for no sheet, element or group picture of theirs', !/sheet|video element|group picture/.test(missing), missing);
  check('…and still for those of a character without one', /1 sheet not locked \(Bruno\)/.test(JSON.stringify(takesReady({ ...mixed, characters: [{ ...him, model: undefined }] } as never, ['S1', 'S2']))));
  const old = await page('old');
  check('…a Higgsfield film\'s characters are as they were', old.s.characters.every((c) => !('model' in c)) && old.cast.all.find((m) => m.id === 'C01')!.tiles.length === 5, old.cast.all.map((m) => m.tiles.length));

  // ---- again, over another, and without a voice
  r = await list();
  check('the list says who it is', JSON.stringify(r.body.people[0]) === JSON.stringify({ cid: 'C01', name: 'Bruno', now: { version: 1, id: 'baker', v: 1, name: 'Grumpy baker' }, voice: 'default' }), r.body.people);
  x = await press('baker', go('baker'));
  check('the same character twice: refused', x.status === 409 && /is Bruno \(C01\) in this film already/.test(x.body.error ?? ''), x);
  x = await press('quiet', go('quiet'));
  check('over a character that is there, without its version: refused', x.status === 409 && /has a model already, v1/.test(x.body.error ?? ''), x);
  x = await press('quiet', go('quiet', { over: 1, heightWas: 1 }));
  check('with it, the new one takes its place: v2, the earlier one kept, the voice he had stays', x.body.done?.version === 2 && x.body.done.over === 1 && x.body.done.voice === 'kept' && existsSync(path.join(reel, 'cast', 'C01-bruno', 'model', 'v1', 'model.json')) && /show the earlier character/.test((await heard(2)).at(-1)!.text), x);
  put(path.join(reel, 'voices', 'cast.json'), { C02: { name: 'Rex', voice_id: 'fal:x#Aria', source: 'voice round r1, option 2' } });
  // pick.py's own rows for a face or a variant option, and for --preview: a recording, and no voice id
  put(path.join(duo, 'voices', 'cast.json'), { C01: { name: 'Bruno', source: 'voice round r1, option 3 (face)', preview: 'voices/options/C01-r1-3.mp3' } });
  put(path.join(duo, 'cast', 'C01-bruno', 'notes.md'));
  check('a voice picked by its recording alone is the film\'s own too', (await list('duo')).body.people.find((p) => p.cid === 'C01')?.voice === 'own', (await list('duo')).body.people);
  const picked = readFileSync(path.join(duo, 'voices', 'cast.json'), 'utf8');
  put(path.join(duo, 'voices', 'cast.json'), { C01: { name: 'Bruno', voice_type: 'own', source: 'library: model singer v1, its default voice' } });
  check('…and so are the owner\'s own recordings (#156)', (await list('duo')).body.people.find((p) => p.cid === 'C01')?.voice === 'own', (await list('duo')).body.people);
  put(path.join(duo, 'voices', 'cast.json'), picked);
  x = await press('baker', go('baker', { film: 'duo' }));
  check('…it stays, and the page is told', x.body.done?.voice === 'kept' && json<Record<string, { preview: string }>>(path.join(duo, 'voices', 'cast.json')).C01.preview === 'voices/options/C01-r1-3.mp3', x);
  const metaFile = path.join(baker, 'meta.json');
  const good = readFileSync(metaFile, 'utf8');
  x = await press('baker', go('baker', { cid: 'C02' }));
  check('a voice the film chose stays; the names in the copy are the film\'s', x.body.done?.voice === 'kept' && json<Record<string, { voice_id: string }>>(path.join(reel, 'voices', 'cast.json')).C02.voice_id === 'fal:x#Aria' && readFileSync(path.join(reel, 'cast', 'C02-rex', 'model', 'v1', 'C02-model-v1.blend'), 'utf8').trim() === 'C02-model C02-rig', x);
  put(metaFile, good.replace(/"stability": 0\.5/, '"stability": 0.9'));
  r = await list();
  check('a voice changed without the owner\'s click: the character is still ready, and the voice is said not to be used', !of('baker').cannot && /^Its voice changed since you chose it, so it stays behind\./.test((of('baker').voice as { why?: string }).why ?? ''), of('baker'));
  x = await press('baker', go('baker', { cid: 'C03', name: 'Twin', added: true }));
  check('…cast as someone new without it', x.body.done?.name === 'Twin' && x.body.done.voice === 'none' && !json<object>(path.join(reel, 'voices', 'cast.json')).hasOwnProperty('C03') && /normal voice round/.test((await heard(5)).at(-1)!.text) && /C03 is new in this film/.test(told().at(-1)!.text), x);
  put(metaFile, good);
  x = await press('quiet', go('quiet', { cid: 'C04', name: 'Baker of an older style', added: true }));
  check('…and is called what the owner called them, on the list and in the film, whatever their folder is', (await list()).body.people.find((p) => p.cid === 'C04')?.name === 'Baker of an older style' && (await page('reel')).s.characters.find((c) => c.id === 'C04')?.name === 'Baker of an older style', (await list()).body.people);

  // ---- two characters in one film, each with its own voice
  for (const f of ['cast', 'voices', 'blender', 'previz']) rmSync(path.join(duo, f), { recursive: true, force: true });
  put(path.join(duo, 'cast', 'C01-bruno', 'notes.md'));
  x = await press('baker', go('baker', { film: 'duo' }));
  const files = (dir: string) => Object.fromEntries((readdirSync(dir, { recursive: true }) as string[]).filter((f) => statSync(path.join(dir, f)).isFile()).map((f) => [f, readFileSync(path.join(dir, f), 'base64')]));
  type Rows = Record<string, { voice_id: string; preview: string }>;
  const [one, rowOf] = [files(duo), (cid: string) => json<Rows>(path.join(duo, 'voices', 'cast.json'))[cid]];
  const his = JSON.stringify(rowOf('C01'));
  const SHARED = ['blender/cast.json', 'previz/film.json', 'voices/cast.json'];
  x = await press('singer', go('singer', { film: 'duo', cid: 'C02' }));
  const both = files(duo);
  check('a second character into the same film: every file of the first is as it was', x.body.done?.voiceName === 'Aria' && Object.keys(one).length > 8 && Object.entries(one).every(([f, was]) => SHARED.includes(f) || both[f] === was), x);
  check('…each has their own voice, recording, pin and height', JSON.stringify(rowOf('C01')) === his && rowOf('C02').voice_id.endsWith('#Aria') && readFileSync(path.join(duo, rowOf('C01').preview), 'utf8') === 'a recording' && readFileSync(path.join(duo, rowOf('C02').preview), 'utf8') === 'a recording of Aria'
    && JSON.stringify(json(path.join(duo, 'blender', 'cast.json'))) === JSON.stringify({ cast: { BRUNO: { cid: 'C01', version: 1, from: 'library:baker@v1' }, REX: { cid: 'C02', version: 1, from: 'library:singer@v1' } } })
    && JSON.stringify(json(path.join(duo, 'previz', 'film.json'))) === JSON.stringify({ cast: { BRUNO: { name: 'Bruno', height: 1 }, REX: { name: 'Rex', height: 1.4 } } }) && py('check', '--film', duo).code === 0, both);
  // a person's own recordings (#156): another model for the same character, and the recording and what is built from it stay
  const marked = spawnSync(python, [path.join(studio, 'tools', 'voices', 'pick.py'), 'C02', '--own'], { cwd: studio, env: { ...process.env, FILM: duo }, encoding: 'utf8' });
  put(path.join(duo, 'audio', 'own', 'note.m4a'), 'a person');
  put(path.join(duo, 'audio', 'lines.json'), [{ id: 'V01', character: 'C02', own: true, file: 'audio/lines/V01-rex.wav' }]);
  const recorded = files(duo);
  x = await press('baker', go('baker', { film: 'duo', cid: 'C02', over: 1, heightWas: 1.4 }));
  check('cast over a character who speaks with own recordings: the recording stays, and the row as it was', marked.status === 0 && x.body.done?.version === 2 && x.body.done.voice === 'kept' && json<Record<string, { voice_type: string }>>(path.join(duo, 'voices', 'cast.json')).C02.voice_type === 'own'
    && Object.entries(recorded).every(([f, was]) => !/^(voices|audio)\//.test(f) || files(duo)[f] === was), [marked.stderr, x]);
  check('…and the page calls it an own recording', (await page('duo')).s.characters.find((c) => c.id === 'C02')?.voice?.own === true);

  // ---- one from outside the film's universe: the same press, and the universe stays as it was
  {
    film('guest', '- Project: Sunny Bakery\n- Video: Blender, style cute');
    const its = path.join(library, 'universes', 'sunny-bakery', 'universe.json');
    const was = readFileSync(its, 'utf8');
    const n = told().length;
    const o = (await list('guest')).body;
    x = await press('singer', go('singer', { film: 'guest', cid: 'C01' }));
    check('cast from outside its universe: it goes in, and into no universe', o.models.find((m) => m.id === 'singer')?.outside === true && x.body.done?.name === 'Bruno' && readFileSync(its, 'utf8') === was, x);
    check('…and stands among the film\'s own from then on', !castOffer((await list('guest')).body).others.some((m) => m.id === 'singer'));
    await heard(n + 1);
  }

  // ---- a new look of the style alone, and one that changes the models
  const lookFile = path.join(duo, 'blender', 'style.json');
  spawnSync(python, [path.join(studio, 'tools', 'blender', 'style.py'), 'copy', '--film', duo, 'cute'], { cwd: studio, env: process.env });
  const look = json<{ version: number; materials: { saturation: number }; face: { blink: boolean } }>(lookFile);
  put(lookFile, { ...look, version: look.version + 1, materials: { ...look.materials, saturation: 0.3 } });
  const newer = async () => (await list('duo')).body.models.find((m) => m.id === 'quiet')!;
  check('the film\'s style got a new look: a character made before it is offered as ever, and the film\'s check passes', !(await newer()).cannot && !(await newer()).older && py('check', '--film', duo).code === 0, await newer());
  x = await press('early', go('early', { film: 'duo', cid: 'C03', name: 'Older', madeIn: 1, added: true }));
  const said = py('check', '--film', duo);
  check('one with other proportions, on the owner\'s yes: cast, and the check says it without a problem', x.body.done?.cid === 'C03' && said.code === 0 && /made in cute v1; the film is cute v\d \(other proportions\); it was cast from the library so/.test(said.out), [x, said]);

  // ---- a group of extras, through a real cast: it stays a group, with no lines
  put(path.join(duo, 'script.md'), SCRIPT.replace('C02 Rex (no lines)', 'C02 Rex (no lines) · C06 Crowd'));
  put(path.join(duo, 'cast', 'C06-C06-crowd', 'notes.md'));
  const crowd = (await list('duo')).body.people.find((p) => p.cid === 'C06');
  check('a group is offered as one with no lines', crowd?.silent === true && !(await list('duo')).body.people.find((p) => p.cid === 'C01')?.silent, crowd);
  const before6 = told().length;
  x = await press('baker', go('baker', { film: 'duo', cid: 'C06' }));
  check('…cast, it is asked for no voice, and brings none', x.body.done?.silent === true && x.body.done.voice === 'none' && !('C06' in json<object>(path.join(duo, 'voices', 'cast.json'))) && /They have no lines/.test((await heard(before6 + 1)).at(-1)!.text), [x, told().at(-1)]);
  const withCrowd = await page('duo');
  const row = withCrowd.cast.all.filter((m) => m.name === 'Crowd');
  const { qcTargets } = await import('../src/components/qc/targets');
  check('…it is one row, not speaking, done with its 3D character alone', row.length === 1 && row[0].kind === 'silent' && row[0].state === 'done' && row[0].of === 1, row);
  check('…every step counts it once', withCrowd.cast.stages.filter((x) => ['clothing', 'sheet', 'elements'].includes(x.key)).every((x) => x.of <= withCrowd.cast.all.length), [withCrowd.cast.stages, withCrowd.cast.all.map((m) => m.id)]);
  check('…and no sheet of a cast character is on the check\'s list', qcTargets(withCrowd.s as never, 'sheet').every((t) => !withCrowd.s.characters.find((c) => c.id === t.target)?.model) && withCrowd.s.characters.some((c) => c.model), qcTargets(withCrowd.s as never, 'sheet'));

  // ---- two at once, and one cut off
  put(`${blender}.wait`);
  const first = press('quiet', go('quiet', { cid: 'C05', name: 'Slow', added: true }));
  for (let i = 0; i < 400 && !existsSync(`${blender}.on`); i++) await new Promise((done) => setTimeout(done, 25));
  x = await press('baker', go('baker', { cid: 'C05', name: 'Fast', added: true }));
  check('a second cast while one is at work: refused, by the first one\'s name', x.status === 409 && /Quiet one is being cast into this film right now/.test(x.body.error ?? ''), x);
  check('…the page says who is being cast', (await list()).body.busy?.name === 'Quiet one');
  rmSync(`${blender}.wait`);
  x = await first;
  check('…and the first one lands whole', x.body.done?.cid === 'C05' && py('check', '--film', reel).code === 0, x);
  const stood = tree(reel);
  const part = path.join(reel, '.cast-0000.nosync');
  const pinsFile = path.join(reel, 'blender', 'cast.json');
  const pinsNow = readFileSync(pinsFile, 'utf8');
  const withGone = `${JSON.stringify({ cast: { ...json<{ cast: object }>(pinsFile).cast, GONE: { cid: 'C06', version: 1 } } }, null, 1)}\n`;
  const cutOff = () => {
    const picture = put(path.join(reel, 'cast', 'C06-gone', 'pick-model.png'), 'a picture');
    put(path.join(part, 'journal.json'), { who: 'Gone (C06)', pin: ['C06', 1], version: 'cast/C06-gone/model/v1', tags: ['GONE'], made: ['cast/C06-gone'], new: { 'cast/C06-gone/pick-model.png': { '': `sha256:${createHash('sha256').update(readFileSync(picture)).digest('hex')}` } }, files: { 'blender/cast.json': { before: pinsNow, after: withGone, keys: [['cast', 'GONE']] } } });
  };
  cutOff();
  r = await list();
  check('a cast that was cut off half way is taken back on the next look, and the page says so', r.status === 200 && !r.body.blocked && tree(reel) === stood && r.body.free === 'C06' && r.body.note === 'The cast of Gone (C06) was cut off, so it was undone. Cast the character again.', r.body);
  cutOff();
  put(pinsFile, withGone);
  put(path.join(reel, 'cast', 'C06-gone', 'mine.txt'), 'work done since');
  put(path.join(reel, 'cast', 'C06-gone', 'model', 'v1', 'C06-model-v1.blend'));
  put(path.join(reel, 'cast', 'C06-gone', 'model', 'v1', 'model.json'), { ...json<object>(path.join(reel, 'cast', 'C01-bruno', 'model', 'v1', 'model.json')), id: 'C06', version: 1 });
  const planFile = path.join(reel, 'previz', 'film.json');
  const planNow = readFileSync(planFile, 'utf8');
  put(planFile, { cast: { ...json<{ cast: object }>(planFile).cast, GONE: { name: 'Gone', height: 1 } } });
  r = await list();
  check('one that was cut off with only the tidying up left is finished: nothing done since is lost', /finished now\. Alma has not heard of it/.test(r.body.note ?? '') && existsSync(path.join(reel, 'cast', 'C06-gone', 'mine.txt')) && readFileSync(pinsFile, 'utf8') === withGone && !existsSync(part), r.body);
  rmSync(path.join(reel, 'cast', 'C06-gone'), { recursive: true });
  put(pinsFile, pinsNow);
  put(planFile, planNow);

  console.log(`\n${checks} checks passed`);
}

main().then(() => { rmSync(root, { recursive: true, force: true }); process.exit(0); }, (e: unknown) => {
  console.error(e);
  rmSync(root, { recursive: true, force: true });
  process.exit(1);
});
