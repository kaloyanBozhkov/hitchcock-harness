// npm run flow-switch:test
// The app ready for a new Film Flow with no code edit (v3.4 → v3.5): the live version and note prefix come from the
// flow folder's index note (src/server/flow.ts liveFlow); Alma's standing text carries no spend rule and no version,
// for v3.4 live and for v3.5 live (with its card); the one approval from v3.5 on the board, the gate, the What's next
// steps; a new film's placing engine on with the default engine written; the master's yes as the app counts it. In a
// temp folder (deleted after); never the real setting or a film. FLOW_SWITCH_V35=<a copy of a v3.5 flow folder>: the
// v3.5 standing text is also built from its card (the app's own studio/flow is used when it is v3.5).
import { mkdirSync, mkdtempSync, readdirSync, readFileSync, realpathSync, rmSync, writeFileSync } from 'node:fs';
import os from 'node:os';
import path from 'node:path';

const REPO = path.join(__dirname, '..');
const root = realpathSync(mkdtempSync(path.join(os.tmpdir(), 'flow-switch-test-')));
process.env.HARNESS_DIR = path.join(root, 'harness');
process.env.HARNESS_FILM_REPO = path.join(root, 'repo');
delete process.env.HARNESS_FLOW_DIR;
delete process.env.MOCK;

let checks = 0;
function check(what: string, ok: boolean, got?: unknown): void {
  checks++;
  if (!ok) { console.log(`FAIL · ${what}${got === undefined ? '' : ` · ${JSON.stringify(got).slice(0, 700)}`}`); throw new Error(`failed: ${what}`); }
  console.log(`ok · ${what}`);
}
const put = (file: string, text: string) => { mkdirSync(path.dirname(file), { recursive: true }); writeFileSync(file, text); };

async function main(): Promise<void> {
  // the harness root (recipes.ts) is found from the working folder at import: from the repo, as the server does; then
  // the temp folder, as alma-start-test.ts runs (the snapshot's paths are its placeholders)
  process.chdir(REPO);
  await import('../src/server/recipes');
  process.chdir(root);
  const fv = await import('../src/lib/flow-version');
  const f = await import('../src/server/flow');

  // ---- 1. one source for the version and the note prefix: the rules folder's index note
  const flowDefault = path.join(root, 'repo', 'flow');
  const v34 = path.join(root, 'v34');
  const v35 = flowDefault;
  put(path.join(v34, 'Film Flow v3.4.md'), '# index\n');
  put(path.join(v34, 'Flow v3.4 - 0 Standing rules.md'), 'rules\n');
  process.env.HARNESS_FLOW_DIR = v34;
  const i34 = f.liveFlowSync();
  check('v3.4 live: version and prefix from its index note', i34.dir === v34 && i34.from === 'env' && i34.version === '3.4' && i34.notePrefix === 'Flow v3.4 - ', i34);
  delete process.env.HARNESS_FLOW_DIR;
  put(path.join(v35, 'Film Flow v3.5.md'), '# index\n');
  put(path.join(v35, 'Flow v3.5 - Card.md'), '---\ntags: [x]\n---\n# Flow v3.5 · Card\n\n1. **You are the orchestrator.**\n');
  const i35 = f.liveFlowSync();
  check('no setting: studio/flow is live, v3.5 from its index note, with its own prefix', i35.dir === v35 && i35.from === 'default' && i35.version === '3.5' && i35.notePrefix === 'Flow v3.5 - ', i35);
  check('the server\'s liveFlow gives the same', JSON.stringify(await f.liveFlow()) === JSON.stringify(i35));
  check('a "Film Flow v<n>" folder: the version from its name', f.flowInfo({ dir: path.join(root, 'Film Flow v3.6 (x)'), from: 'env' }).version === '3.6');
  check('nothing answers: the fallback', f.flowInfo({ dir: path.join(root, 'nowhere'), from: 'default' }, []).version === fv.FALLBACK_FLOW_VERSION);
  check('a note by its version: flowNoteOf, noteInFlow', fv.flowNoteOf('3.5', '12 Release') === 'Flow v3.5 - 12 Release' && f.noteInFlow(v35, '7 Takes') === path.join(v35, 'Flow v3.5 - 7 Takes.md'));
  check('the one approval from v3.5: 3.4 no, 3.5 and 3.10 yes, unknown no',
    !fv.oneApproval('3.4') && fv.oneApproval('3.5') && fv.oneApproval('3.10') && fv.oneApproval('4') && !fv.oneApproval(undefined) && !fv.oneApproval('x'));
  const src = readFileSync(path.join(REPO, 'src/lib/flow-version.ts'), 'utf8');
  check('the version is written once, as the fallback only', (src.match(/= '3\.\d+'/g) ?? []).length === 2 && /FALLBACK_FLOW_VERSION = '3\.5'/.test(src) && !/export const FLOW_VERSION/.test(src));

  // ---- 3. Alma's standing text, v3.4 live and v3.5 live (snapshot: scripts/fixtures/alma-standing.txt)
  const { almaAppendPrompt, almaStandingText } = await import('../src/server/claude/process');
  const ALMA_APPEND_PROMPT = almaAppendPrompt();
  const shown = ALMA_APPEND_PROMPT.split(root).join('<root>').split(realpathSync(REPO)).join('<harness>').replace(/http:\/\/localhost:\d+/g, 'http://localhost:<port>');
  if (process.env.WRITE_SNAPSHOT === '1') writeFileSync(path.join(REPO, 'scripts/fixtures/alma-standing.txt'), `${shown}\n`);
  const snap = readFileSync(path.join(REPO, 'scripts/fixtures/alma-standing.txt'), 'utf8');
  check('the standing text is the intended one (the snapshot), with no spend rule and no version',
    snap === `${shown}\n` && !/Go for the video|take precedence|credits a still|one hard gate|redo or retake|(?:Film )?Flow v\d/.test(ALMA_APPEND_PROMPT));
  check('it points to the flow for spending, and says the flow holds',
    /Spending is the film flow's alone/.test(ALMA_APPEND_PROMPT) && /standing rules note, section "Spending"/.test(ALMA_APPEND_PROMPT) && /the flow holds/.test(ALMA_APPEND_PROMPT));
  check('what is about the app stays: cards, pages and links, the thread, helpers in the background, the care rules',
    ['"Waiting for you" must hold only', 'make the page\'s name a link', 'background sub-agents through the recipe', 'never delete anything without the user\'s yes', 'Video generations are never handed to sub-agents'].every((w) => ALMA_APPEND_PROMPT.includes(w)));
  process.env.HARNESS_FLOW_DIR = v34;
  const c34 = await f.readCard();
  check('v3.4 live: no card, the standing text is the snapshot itself', c34 === undefined && almaStandingText(c34, false, false) === ALMA_APPEND_PROMPT);
  process.env.HARNESS_FLOW_DIR = v35;
  const c35 = await f.readCard();
  check('v3.5 live: the snapshot, then the card block', !!c35 && almaStandingText(c35, false, false) === `${ALMA_APPEND_PROMPT}\n\n${f.cardBlock(c35.file, c35.text)}` && almaStandingText(c35, false, false).endsWith('1. **You are the orchestrator.**'));
  const own = path.join(REPO, 'studio', 'flow');
  const real = process.env.FLOW_SWITCH_V35 || (f.flowInfo({ dir: own, from: 'env' }, (() => { try { return readdirSync(own); } catch { return []; } })()).version === '3.5' ? own : undefined);
  if (real) {
    process.env.HARNESS_FLOW_DIR = real;
    const cr = await f.readCard();
    const t = almaStandingText(cr, false, false);
    check(`v3.5 live (${real}): its card follows the standing text, which adds no spend rule; the card is under 6,000 characters`,
      !!cr && t === `${ALMA_APPEND_PROMPT}\n\n${f.cardBlock(cr.file, cr.text)}` && /spent|spend/i.test(cr.text) && (await f.liveFlow()).version === '3.5' && f.stripFrontMatter(readFileSync(cr.file, 'utf8')).length < 6000);
  }
  delete process.env.HARNESS_FLOW_DIR;

  // ---- 4. the one approval on the board and the gate (D12), and What's next (D19)
  const { day1SampleState } = await import('../src/fixtures/day1');
  const { gateItems, goScenes } = await import('../src/components/lib/derive');
  const { flowOf } = await import('../src/components/lib/flow');
  const { earlySteps } = await import('../src/components/edit/early');
  const { whatIsLeft } = await import('../src/components/edit/left');
  const { leftInputBefore } = await import('../src/components/edit/leftInput');
  const bd = day1SampleState('sample-day1-boards')!;
  const with4 = { ...bd, flow: { version: '3.4' } }, with5 = { ...bd, flow: { version: '3.5' } };
  check('the sample is ready for its first takes', goScenes(bd, []).length > 0);
  check('v3.4 (and no version): the gate asks "Go for the video", the Scenes step waits for you',
    [bd, with4].every((s) => gateItems(s, []).some((g) => g.kind === 'go') && flowOf(s, []).nodes.scenes.state === 'pick'));
  const n5 = flowOf(with5, []).nodes.scenes;
  check('v3.5: no go waits at the gate; the Scenes step is in work and says the previz approval was the go',
    !gateItems(with5, []).some((g) => g.kind === 'go') && n5.state === 'running' && /the first takes go on the previz approval/.test(n5.status) && /approval of the previz/.test(n5.body), n5);
  // the boards on the timeline, one still per scene (the step's own reading: lib planned.ts sceneKinds)
  const boardsTl = { tracks: [{ id: 'V1', kind: 'video', clips: bd.scenes.map((x, k) => ({ id: `b${k}`, at: k, in: 0, out: 1, scene: x.id, plan: 'board', src: 'x.png' })) }] } as never;
  const t4 = earlySteps(with4, boardsTl).find((x) => x.id === 'takes')!, t5 = earlySteps(with5, boardsTl).find((x) => x.id === 'takes')!;
  check('What\'s next, the first takes: v3.4 a "Go for the n takes" button; v3.5 none, said as given', /^Go for the/.test(t4.act?.label ?? '') && !t5.act && /their go was your approval of the previz/.test(t5.facts), [t4, t5]);
  const before = (one: boolean) => whatIsLeft(leftInputBefore([], undefined, one));
  const a4 = before(false).steps.find((x) => x.id === 'approved')!, a5 = before(true).steps.find((x) => x.id === 'approved')!;
  check('What\'s next, the cut: v3.4 "The cut approved at 480p"; v3.5 "Ready for 1080p", no yes on the cut asked',
    a4.name === 'The cut approved at 480p' && !!a4.action?.label.startsWith('Approve') && a5.name === 'Ready for 1080p' && a5.action?.label === 'Ready for 1080p' && /no yes on the cut/.test(a5.facts), [a4, a5]);
  const full = { cut: 'v3', versions: ['v3'], ready: true, sound: { music: 0, effects: 0 }, subs: { lines: 0, srt: 0, unread: 0 }, master: { state: 'none' as const }, ticks: {}, full: { shots: 4, full: 1, takes: 0, markedShots: 0, has: true } };
  check('v3.5: the step is done once the 1080p is under way (a standing word may start it); v3.4 still asks',
    whatIsLeft({ ...full, oneYes: true }).steps[0].done && !whatIsLeft(full).steps[0].done && whatIsLeft({ ...full, oneYes: true }).current === 'full');

  // ---- 5. the placing engine on for a new film: its entry written with the default engine; every film is on anyway
  const ps = await import('../src/server/edit/placeSettings');
  put(path.join(process.env.HARNESS_DIR!, 'place-engine.json'), JSON.stringify({ 'an-older-film': { on: false } }));
  const made = await ps.placeOnForNewFilm('a-new-film');
  const file = JSON.parse(readFileSync(path.join(process.env.HARNESS_DIR!, 'place-engine.json'), 'utf8'));
  check('a new film: on, the default engine written in its entry', made?.on === true && file['a-new-film'].on === true && file['a-new-film'].engine === ps.PLACE_DEFAULTS.engine, file);
  check('a film turned off keeps its entry as it was', JSON.stringify(file['an-older-film']) === JSON.stringify({ on: false }) && (await ps.placeSettingsOf('an-older-film')).on === false);
  check('a film with no entry is on (the default)', (await ps.placeSettingsOf('a-film-with-no-entry')).on === true);
  check('a film that has an entry is never turned on again by it', (await ps.placeOnForNewFilm('an-older-film')) === undefined);
  const nf = readFileSync(path.join(REPO, 'src/server/actions/newFilm.ts'), 'utf8');
  check('the New film form calls it once the folder is made', /await placeOnForNewFilm\(slug\)/.test(nf));

  // ---- 6. the master's yes: a yes card on the Sound page whose title names the master
  const { masterYesOf } = await import('../src/server/films/read/master');
  const card = (o: Record<string, unknown>) => ({ key: 'k', id: 'ASK-master-v20', title: 'The master of v20: yes?', section: 's', place: 'sound', ids: [], placed: 'card', media: [], date: '2026-01-17T10:00:00Z', ask: { kind: 'yes', options: [], answer: { option: 'yes', at: '2026-01-17T11:00:00Z' } }, ...o }) as never;
  check('the master\'s yes: "at": "sound", a yes answered, "master" in the title', masterYesOf([card({})])?.id === 'ASK-master-v20');
  check('not on another page, not a guessed place, not a no, not without "master"',
    !masterYesOf([card({ place: 'finish' })]) && !masterYesOf([card({ placed: 'guess' })]) && !masterYesOf([card({ ask: { kind: 'yes', options: [], answer: { option: 'no' } } })]) && !masterYesOf([card({ title: 'v20: yes?' })]));
}

main().then(() => console.log(`\n${checks} checks ok`)).catch((e) => { console.error(e); process.exitCode = 1; }).finally(() => {
  rmSync(root, { recursive: true, force: true });
  process.exit();
});
