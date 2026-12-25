// npx tsx scripts/video-backend-test.ts
// A film's video route from its brief's "Video:" lines (src/lib/video.ts): no line is Higgsfield and leaves the film's
// state as it was; "- Video: Blender, style blocky" makes it Blender; "- Video for S3: Higgsfield" sets one scene, and a
// part or a lettered scene goes with the scene it came from (S2.1b, S2.1, S2). A bad line is one plain warning and the
// film stays on Higgsfield; "Video: Blender" with no style stays Blender, with a warning. The route word may be bold
// ("**Video:** **Blender**, style blocky"); a line that starts as a Video line but reads as neither is a warning, never
// a silent Higgsfield film. Checks the lines read directly,
// readBrief and buildFilmState on temp films (deleted after; the Higgsfield one is new_film.py's own, from
// studio/tools/blender/fixtures/new-film-higgsfield), and the studio's twin studio/tools/blender/film_video.py giving the
// same answers and warnings on ten briefs (run with the studio's Python: it fails when there is none). Never touches a
// real film.
import { execFileSync } from 'node:child_process';
import { cpSync, mkdirSync, mkdtempSync, readFileSync, rmSync, writeFileSync } from 'node:fs';
import { isDeepStrictEqual } from 'node:util';
import os from 'node:os';
import path from 'node:path';
import { pythonBin } from '../src/server/config';

const root = mkdtempSync(path.join(os.tmpdir(), 'video-backend-test-'));
const repo = path.join(root, 'repo');
const STUDIO = path.resolve('studio');
// the studio's own Python, found before the film repo is the temp one below (pythonBin looks in the film repo's .venv;
// importing config reads nothing, the call reads .env.local, which never overrides what is set)
process.env.HARNESS_PYTHON ??= pythonBin();
process.env.HARNESS_FILM_REPO = repo;
process.env.HARNESS_DIR = path.join(root, 'harness');
const GOLDEN_FILM = path.join(STUDIO, 'tools', 'blender', 'fixtures', 'new-film-higgsfield', 'film');
const FILM_VIDEO = path.join(STUDIO, 'tools', 'blender', 'film_video.py');

let checks = 0;
function check(what: string, ok: boolean, got?: unknown): void {
  checks++;
  if (!ok) { console.log(`FAIL · ${what}${got === undefined ? '' : ` · ${JSON.stringify(got).slice(0, 600)}`}`); throw new Error(`failed: ${what}`); }
  console.log(`ok · ${what}`);
}
/** Plain JSON, as Python prints it: no undefined fields. */
const plain = (x: unknown): unknown => (x === undefined ? null : JSON.parse(JSON.stringify(x)));
const same = (a: unknown, b: unknown): boolean => isDeepStrictEqual(plain(a), plain(b));

const HIGGS = { backend: 'higgsfield' };
const BLOCKY = { backend: 'blender', style: 'blocky' };
const NOT_A_LINE = 'does not read as a Video line ("- Video: Blender, style <id>" or "- Video for S3: Higgsfield"); the line is ignored';
const NEW_FILM_BRIEF = readFileSync(path.join(GOLDEN_FILM, 'brief.md'), 'utf8');
const withVideo = (lines: string): string => NEW_FILM_BRIEF.replace('- Aspect ratio: 9:16\n', `- Aspect ratio: 9:16\n${lines}`);

// the ten briefs the app and the studio's tool must read alike
const SAMPLES: [string, string][] = [
  ['no line (new_film.py\'s brief)', NEW_FILM_BRIEF],
  ['Blender, style blocky', withVideo('- Video: Blender, style blocky\n')],
  ['Blender, and S3 on Higgsfield', withVideo('- Video: Blender, style blocky\n- Video for S3: Higgsfield\n')],
  ['a route we do not know', withVideo('- Video: Unreal\n')],
  ['a style that is not an id', withVideo('- Video: Blender, style Blocky Style!\n')],
  ['bold and quoted, twice', withVideo('> **Video:** blender, style cute.\n- **Video** = Higgsfield\n- Video for S2.1: Higgsfield\n')],
  ['scene ids in other spellings, a route word run on', withVideo('- Video: Blender, style blocky\n- Video for s3: Higgsfield\n- Video for S02.01B: Higgsfield\n- Video for S2.1b: Blender3\n')],
  ['a bold route word', withVideo('- **Video:** **Blender**, style blocky\n- **Video for S3:** **Higgsfield**\n')],
  ['near misses only', withVideo('- **Video:** "Blender", style blocky\n- Video for S3.x: Higgsfield\n- Video \u2014 Blender, style blocky\n- Video for S\u0663: Blender, style k\n')],
  ['not quite the word style, and an i that is not i', withVideo('- Video: Blender, \u017ftyle k\n- V\u0131deo: Higgsfield\n')],
];

async function main(): Promise<void> {
  const V = await import('../src/lib/video');
  const { readBrief } = await import('../src/server/films/read/brief');
  const { Warnings } = await import('../src/server/films/util');
  const { buildFilmState } = await import('../src/server/films/state');
  const { toWire } = await import('../src/lib/stateWire');
  const read = (md: string): { video: ReturnType<typeof V.briefVideo>; warnings: string[] } => {
    const warnings: string[] = [];
    return { video: V.briefVideo(md, (m) => warnings.push(m)), warnings };
  };

  console.log('\n== no Video line: Higgsfield, as before');
  const template = readFileSync(path.join(STUDIO, 'templates', 'brief.md'), 'utf8');
  for (const [what, md] of [['new_film.py\'s brief', NEW_FILM_BRIEF], ['the template brief (its "Video elements:" bullet)', template],
    ['"video" in prose only', '# T\n\nThe video is short. We video it at dawn.\n- Setup defaults: video elements 1920x1080\n']] as const) {
    const r = read(md);
    check(`${what}: no route, no warning`, r.video === undefined && r.warnings.length === 0, r);
    const state = { video: r.video };
    check(`${what}: filmVideo is Higgsfield, S1 is on Higgsfield`, same(V.filmVideo(state), { backend: 'higgsfield', scenes: {} }) && same(V.videoOf(state, 'S1'), HIGGS));
  }

  console.log('\n== Blender, and the scenes that differ');
  const mixed = read('- Video: Blender, style blocky\n- Video for S3: Higgsfield\n');
  check('the route as read', same(mixed.video, { backend: 'blender', style: 'blocky', scenes: { S3: HIGGS } }) && !mixed.warnings.length, mixed);
  const m = { video: mixed.video };
  check('S1 blender blocky, S3 higgsfield, S2.1 blender blocky, no scene the film\'s',
    same(V.videoOf(m, 'S1'), BLOCKY) && same(V.videoOf(m, 'S3'), HIGGS) && same(V.videoOf(m, 'S2.1'), BLOCKY) && same(V.videoOf(m), BLOCKY));
  const parents = { video: read('- Video: Blender, style blocky\n- Video for S2: Higgsfield\n- Video for S4.1: Higgsfield\n- Video for S5: Blender\n').video };
  check('S2.1, S2b and S2.1b go with S2 (Higgsfield)', ['S2.1', 'S2b', 'S2.1b', 'S2.10'].every((g) => same(V.videoOf(parents, g), HIGGS)));
  check('S4.1\'s line is S4.1b\'s, not S4.10\'s or S4\'s', same(V.videoOf(parents, 'S4.1b'), HIGGS) && same(V.videoOf(parents, 'S4.10'), BLOCKY) && same(V.videoOf(parents, 'S4'), BLOCKY));
  check('a Blender scene line with no style takes the film\'s', same(V.videoOf(parents, 'S5'), BLOCKY));
  check('an id that is not a scene\'s: the film\'s route', same(V.videoOf(parents, 'FIX-door-S2'), BLOCKY) && same(V.videoOf(parents, 'x2'), BLOCKY));
  const ids = read('- Video: Blender, style blocky\n- Video for s3: Higgsfield\n- Video for S04: Higgsfield\n- Video for S2.1B: Higgsfield\n- Video for S2.1b: Blender\n');
  check('scene ids kept as their folders are named (s3 → S3, S04 → S4, S2.1B → S2.1b), a repeat warned',
    same(ids.video?.scenes, { S3: HIGGS, S4: HIGGS, 'S2.1b': HIGGS }) && same(ids.warnings, ['Video for S2.1b: more than one line; the first one counts']), ids);
  check('…and found by any spelling of the id', ['S3', 's3', 'S03', 'S4.1', 'S2.1b', 'S2.1B'].every((g) => same(V.videoOf({ video: ids.video }, g), HIGGS)) && same(V.videoOf({ video: ids.video }, 'S2.1'), BLOCKY));
  const fresh = V.filmVideo({});
  fresh.backend = 'blender';
  fresh.scenes.S1 = { backend: 'higgsfield' };
  check('filmVideo hands out a new default each time', same(V.filmVideo({}), { backend: 'higgsfield', scenes: {} }) && same(V.DEFAULT_VIDEO, { backend: 'higgsfield', scenes: {} }));

  console.log('\n== bad lines: a warning each');
  const unreal = read('- Video: Unreal');
  check('an unknown route: Higgsfield, one warning', same(unreal, { video: { backend: 'higgsfield', scenes: {} }, warnings: ['Video: "Unreal" is not a video route (Higgsfield or Blender); the film stays on Higgsfield'] }), unreal);
  const badStyle = read('- Video: Blender, style Blocky Style!');
  check('a style that is not an id (read whole): Higgsfield, one warning', same(badStyle, { video: { backend: 'higgsfield', scenes: {} }, warnings: ['Video: style "Blocky Style!" is not a style id (lower case, digits and hyphens); the film stays on Higgsfield'] }), badStyle);
  const noStyle = read('- Video: Blender');
  check('Blender with no style: Blender, no style, one warning', same(noStyle, { video: { backend: 'blender', scenes: {} }, warnings: ['Video: Blender names no style; add ", style <id>"'] }), noStyle);
  const empty = read('- Video:\nBlender, style blocky\n');
  check('the route is on the Video line itself (a Video line with none is a warning)', same(empty, { video: undefined, warnings: [`Video: "- Video:" ${NOT_A_LINE}`] }), empty);
  for (const word of ['Blender3', 'Higgsfield-only']) {
    const r = read(`- Video: ${word}, style blocky`);
    check(`"${word}" is a route we do not know, not ${word.replace(/[^A-Za-z].*/, '')}`, same(r, { video: { backend: 'higgsfield', scenes: {} }, warnings: [`Video: "${word}" is not a video route (Higgsfield or Blender); the film stays on Higgsfield`] }), r);
  }
  const firstBad = read('- Video for S3: Unreal\n- Video for S3: Blender, style cute\n');
  check('a scene\'s first line counts, bad or not', same(firstBad, { video: { backend: 'higgsfield', scenes: {} }, warnings: [
    'Video for S3: "Unreal" is not a video route (Higgsfield or Blender); the line is ignored', 'Video for S3: more than one line; the first one counts'] }), firstBad);
  const twice = read('- Video: Blender, style blocky\n- Video: Higgsfield\n- Video for S3: Unreal\n- Video for S4: Higgsfield\n- Video for S4: Blender, style x\n');
  check('the first film line counts; a bad scene line and a repeated one are left out, with warnings',
    same(twice, { video: { backend: 'blender', style: 'blocky', scenes: { S4: HIGGS } }, warnings: [
      'Video: more than one line; the first one counts',
      'Video for S3: "Unreal" is not a video route (Higgsfield or Blender); the line is ignored',
      'Video for S4: more than one line; the first one counts'] }), twice);

  console.log('\n== a bold route word, and near misses');
  for (const md of ['**Video:** **Blender**, style blocky', '- **Video:** **Blender**, style blocky\n', '> **Video:** **blender**, style blocky.', '- Video: **Blender**, style blocky', '- **Video: Blender**, style blocky']) {
    const r = read(md);
    check(`${JSON.stringify(md)}: Blender, style blocky, no warning`, same(r, { video: { backend: 'blender', style: 'blocky', scenes: {} }, warnings: [] }), r);
  }
  const boldScene = read('- **Video:** **Blender**, style blocky\n- **Video for S3:** **Higgsfield**\n');
  check('a bold scene route word', same(boldScene, { video: { backend: 'blender', style: 'blocky', scenes: { S3: HIGGS } }, warnings: [] }), boldScene);
  const boldBad = read('- **Video:** **Unreal**');
  check('a bold route we do not know: the warning it always had', same(boldBad.warnings, ['Video: "Unreal" is not a video route (Higgsfield or Blender); the film stays on Higgsfield']), boldBad);
  for (const line of ['- Video:', '- Video: "Blender", style blocky', '- **Video:** _Blender_', '- Video = 3D', '> Video: ***',
    '- Video for S3.x: Higgsfield', '- Video for S3 Higgsfield', '- Video for the trailer: Blender', '- Video for S\u0663: Blender, style k',
    '- Video \u2014 Blender, style blocky', '- Video\u2013Blender, style blocky', '- **Video** - Blender, style blocky', '- Video - Blender']) {
    const r = read(`# T\n  ${line}  \r\n`);
    check(`${JSON.stringify(line)}: not read, one warning naming the line`, same(r, { video: undefined, warnings: [`Video: "${line}" ${NOT_A_LINE}`] }), r);
  }
  const amid = read('- Video: Blender, style blocky\n- Video: ??\n- Video for S3: Higgsfield\n- Video for S3 - Blender\n');
  check('near misses next to lines that read: warned first, the rest as read', same(amid, { video: { backend: 'blender', style: 'blocky', scenes: { S3: HIGGS } },
    warnings: [`Video: "- Video: ??" ${NOT_A_LINE}`, `Video: "- Video for S3 - Blender" ${NOT_A_LINE}`] }), amid);
  for (const md of ['- **Video elements: 1920x1080, 5 s**', '- Video camera: static', '- Videos: two', 'Video games are out', '- Video-first edit', '- Video -first']) {
    const r = read(md);
    check(`${JSON.stringify(md)}: not a Video line, no warning`, r.video === undefined && !r.warnings.length, r);
  }
  const longS = read('- Video: Blender, \u017ftyle k');
  check('"\u017ftyle" is not "style" (ASCII only, as the studio\'s)', same(longS, { video: { backend: 'blender', scenes: {} }, warnings: ['Video: Blender names no style; add ", style <id>"'] }), longS);
  const t0 = Date.now();
  for (const md of ['*'.repeat(50000), `- Video:${'*'.repeat(50000)}`, `- Video for S3:${'*'.repeat(50000)}x`]) read(md);
  check('long runs of stars read at once', Date.now() - t0 < 1000, Date.now() - t0);

  console.log('\n== readBrief');
  const filmDir = (slug: string): string => { const d = path.join(repo, 'assets', 'films', slug); mkdirSync(d, { recursive: true }); return d; };
  const storyFilm = filmDir('audio-first');
  writeFileSync(path.join(storyFilm, 'story.md'), '# A story\n\n- Video: Blender, style Blocky Style!\n');
  const sw = new Warnings();
  const sb = await readBrief({ dir: storyFilm, warn: sw });
  check('a story.md film: its warning is story.md\'s, the film on Higgsfield', sb?.path === 'story.md' && same(sw.list, ['story.md: Video: style "Blocky Style!" is not a style id (lower case, digits and hyphens); the film stays on Higgsfield']) && same(sb?.video, { backend: 'higgsfield', scenes: {} }), { sb, w: sw.list });
  const hw = new Warnings();
  const hb = await readBrief({ dir: GOLDEN_FILM, warn: hw });
  check('new_film.py\'s brief: no video field, no warning', !!hb && !('video' in hb) && hw.list.length === 0, { hb, w: hw.list });

  console.log('\n== the film\'s state');
  mkdirSync(process.env.HARNESS_DIR!, { recursive: true });
  const build = async (slug: string, brief: string) => {
    const folder = path.join(repo, 'assets', 'films', slug);
    cpSync(GOLDEN_FILM, folder, { recursive: true });
    writeFileSync(path.join(folder, 'brief.md'), brief);
    const film = { slug, title: 'The Golden Film', folder, repo, flow: 'video-driven', status: 'in-progress', more: { deliveryFolders: [] } } as never;
    const s = await buildFilmState(film);
    const { updatedAt: _t, ...rest } = JSON.parse(JSON.stringify(toWire(s))) as Record<string, unknown>;
    return { s, rest };
  };
  const higgs = await build('golden', NEW_FILM_BRIEF);
  // a plain colour in a place's stead: only the places a Blender film's locked script names are waited for
  const played = async (slug: string, video: string, row: string, lock = true) => {
    const folder = path.join(repo, 'assets', 'films', slug);
    cpSync(GOLDEN_FILM, folder, { recursive: true });
    mkdirSync(path.join(folder, 'locations', 'L01-bakery', 'r1'), { recursive: true });
    writeFileSync(path.join(folder, 'locations', 'L01-bakery', 'r1', 'L01-r1-1.png'), 'a picture');
    writeFileSync(path.join(folder, 'script.md'), `# Reel\n\n## IDs\n\n| what | ID | film |\n|---|---|---|\n| character | C01 | C01 Bruno |\n${row}\n## Script\n\n*v1, ${lock ? 'LOCKED by the user on 2026-12-25' : 'draft'}.*\n\n### S1 · Flour\n\n**BRUNO:** "Not again."\n`);
    const { s } = await build(slug, `# Reel\n\n- Aspect ratio: 9:16\n${video}`);
    return [s.plainColour ?? false, s.locations.map((l) => l.unused ?? false).join()];
  };
  const L = '| location | L01 | L01 the bakery |\n', BL = '- Video: Blender, style cute\n';
  const got = [await played('p1', BL, L), await played('p2', BL, ''), await played('p3', BL, '', false), await played('p4', '', '')];
  check('a place: named by a Blender film\'s script, taken out of it, before the lock, and on a Higgsfield film', same(got, [[false, 'false'], [true, 'true'], [false, 'false'], [false, 'false']]), got);
  check('a Higgsfield film (new_film.py\'s): no video key in the state or on the wire', !('video' in higgs.s) && !('video' in higgs.rest), Object.keys(higgs.rest));
  check('…and no Video warning', !higgs.s.warnings.some((w) => /Video/.test(w)), higgs.s.warnings);
  check('…and videoOf says Higgsfield', same(V.videoOf(higgs.s, 'S2.1'), HIGGS));
  const blender = await build('golden', withVideo('- Video: Blender, style blocky\n- Video for S3: Higgsfield\n'));
  check('the same film with a Video line: state.video is the brief\'s', same(blender.s.video, { backend: 'blender', style: 'blocky', scenes: { S3: HIGGS } }), blender.s.video);
  check('…videoOf S1 and S3', same(V.videoOf(blender.s, 'S1'), BLOCKY) && same(V.videoOf(blender.s, 'S3'), HIGGS));
  check('…the same warnings as the Higgsfield film', same(blender.s.warnings, higgs.s.warnings), { blender: blender.s.warnings, higgs: higgs.s.warnings });
  const strip = ({ brief: _b, video: _v, ...rest }: Record<string, unknown>) => rest;
  check('…and the rest of the state word for word (the line adds `video` and nothing else)', JSON.stringify(strip(blender.rest)) === JSON.stringify(strip(higgs.rest)));
  const bad = await build('golden', withVideo('- Video: Unreal\n'));
  check('a bad line: one brief.md warning, the film on Higgsfield', bad.s.warnings.filter((w) => w.startsWith('brief.md: Video')).length === 1 && bad.s.warnings.includes('brief.md: Video: "Unreal" is not a video route (Higgsfield or Blender); the film stays on Higgsfield') && same(V.videoOf(bad.s, 'S1'), HIGGS), bad.s.warnings);

  console.log('\n== the studio\'s film_video.py says the same');
  const py = pythonBin();
  const dir = path.join(root, 'briefs');
  mkdirSync(dir, { recursive: true });
  for (const [i, [what, md]] of SAMPLES.entries()) {
    const file = path.join(dir, `brief-${i + 1}.md`);
    writeFileSync(file, md);
    const ts = read(md);
    for (const g of ['S1', 'S2.1', 'S3']) {
      let out: string;
      try {
        out = execFileSync(py, [FILM_VIDEO, file, '--json', '--scene', g], { encoding: 'utf8', env: { ...process.env, PYTHONDONTWRITEBYTECODE: '1' } });
      } catch (e) {
        throw new Error(`film_video.py did not run with ${py} (the studio's Python: HARNESS_PYTHON, studio/.venv or python3 on the PATH): ${(e as Error).message}`);
      }
      const got = JSON.parse(out) as { video: unknown; of: unknown; warnings: string[] };
      check(`${what} · ${g}: the same route, answer and warnings`, same(got, { video: ts.video ?? null, of: V.videoOf({ video: ts.video }, g), warnings: ts.warnings }), { py: got, ts: { video: ts.video, of: V.videoOf({ video: ts.video }, g), warnings: ts.warnings } });
    }
  }

  // what an idea says: the New film form has no Blender choice, so the words are all there is
  const asks = ['A Blender film, cute style. A 20-second reel: a grumpy baker complains about flour.', 'Two penguins argue. Made in Blender.', 'a short film, animated in blender, about rain', 'BLENDER FILM about a lost sock', 'Blender, blocky style: a knight', 'A cat learns to fly (use Blender for it)', 'a blender reel about tea', 'Video: Blender',
    'Блендър филм, сладък стил: сърдит пекар се оплаква от брашното.', 'Искам филм в Blender за две пингвинчета', 'Кратко видео, направено на блендър, за дъжда', 'Направи го в Blender', 'Blender анимационен филм за изгубен чорап', 'блендерски филм за котка', 'Blender, сладък стил. Един рицар и дракон.', 'Клипче на блендър за чай'];
  const kitchen = ['A smoothie goes wrong when the blender explodes.', 'In the kitchen a blender falls in love with a toaster.', 'He drops his phone in the blender', 'The blender has style, the toaster does not', 'A blender short circuits and the lights go out', 'The blender films everyone in secret', 'Not a Blender film, please: real people', 'She sells blenders', 'A baker and his flour', '',
    'Блендерът се влюбва в тостера.', 'Филм за готвач, който прави смути с блендър', 'Искам филм с блендър и тостер, които се карат', 'Той изпуска телефона си в блендера', 'Филм за смути в блендер и един сърдит готвач', 'Не искам Blender филм, искам истински хора', 'Без блендър филми, моля', 'Един пекар и неговото брашно'];
  check('an idea that asks for a Blender film is read as one', asks.every(V.asksForBlender), asks.filter((x) => !V.asksForBlender(x)));
  check('…a kitchen blender is not, nor a film that is not to be one', !kitchen.some(V.asksForBlender), kitchen.filter(V.asksForBlender));
  const { firstMessage } = await import('../src/server/actions/newFilm');
  const { RECIPES } = await import('../src/server/recipes');
  const { SETUP_DEFAULTS } = await import('../src/lib/newFilm');
  const said = (idea: string) => firstMessage('reel', 'Reel', { ...SETUP_DEFAULTS, code: 'RL' } as never, idea, 'made: story');
  const line = `The user asks for a Blender film: read ${RECIPES.blender} first and do its step 1 before anything else, no Higgsfield project or balance. `;
  check('Alma\'s first message for such an idea sends her to the recipe, once and before the setup defaults', said(asks[0]).split(line).length === 2 && said(asks[0]).indexOf(line) < said(asks[0]).indexOf('Setup defaults') && said(asks[0]).endsWith(`${asks[0]}\n\nmade: story`), said(asks[0]));
  check('…and any other idea\'s is as it was', kitchen.every((x) => !said(x).includes('Blender film: read')) && said(asks[0]).replace(line, '').replace(asks[0], 'X') === said('X'));
  console.log(`\nvideo-backend · ${checks} checks passed`);
}

main().catch((e) => { console.error(e); process.exitCode = 1; }).finally(() => rmSync(root, { recursive: true, force: true }));
