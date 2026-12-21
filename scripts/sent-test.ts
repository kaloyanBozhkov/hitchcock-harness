// npm run sent:test
// The record of what was sent to the model for a take: builds a small film in the temp folder with two takes
// of S1, one with its <G>-take<N>-sent.json (in the shape tools/takes/record_sent.py writes) and one without, and
// checks that the scene reader finds the record for the first only, that the record reads with its settings, its
// references in order with their words from the media list and a mark on a file not on disk, and that a broken
// record or a path outside the takes is refused. No real film is read or written.
import { mkdtempSync, rmSync } from 'node:fs';
import { promises as fs } from 'node:fs';
import os from 'node:os';
import path from 'node:path';
import { readScenes } from '../src/server/films/read/scenes';
import { parseSent, readSent, sentPathOk } from '../src/server/films/read/sent';
import { Warnings } from '../src/server/films/util';
import type { SpendLineX } from '../src/server/films/read/spend';
import { flightRows, flightWords, trayWords } from '../src/components/shell/inFlight';
import { mockSent, SENT_S2 } from '../src/fixtures/sent';

const BLENDER_SENT = path.resolve('studio/tools/takes/fixtures/blender-sent/expected-S1-take1-sent.json');
const root = mkdtempSync(path.join(os.tmpdir(), 'sent-test-'));
process.on('exit', () => rmSync(root, { recursive: true, force: true }));
let bad = 0;
const check = (ok: boolean, what: string): void => { if (!ok) bad++; console.log(`${ok ? '✓' : '✗'} ${what}`); };

const PROMPT = 'SCENE\n[MAREN] VIDEO REFERENCE 1: the keeper.\n[LAMP ROOM] IMAGE REFERENCE 1: the lamp room. Her voice is AUDIO REFERENCE 1.';
const RECORD = {
  take: 'S1-take1', kind: 'take', id: 'S1', take_number: 1, job_id: 'abcdef12-3456', submitted: '2026-11-19T10:00:00Z', model: 'seedance_2_5',
  settings: { mode: 'omni_reference', aspect_ratio: '9:16', resolution: '480p', duration: 12, draft: true, generate_audio: true, seed: null, count: 1, use_unlim: false, folder_id: 'f-1' },
  settings_from: 'the files and step 7',
  prompt: { file: 'generations/S1/prompt/S1-prompt-v2.txt', version: 'v2', text: PROMPT, sha1: 'x', chars: PROMPT.length, same_as_file: true },
  references: [
    { order: 1, role: 'video_references', kind: 'VIDEO', n: 1, label: 'VIDEO REFERENCE 1', tag: 'MAREN', media_id: 'm1', file: 'elements/C01/E-C01.mp4', view: false },
    { order: 2, role: 'image_references', kind: 'IMAGE', n: 1, label: 'IMAGE REFERENCE 1', tag: 'HALL', media_id: 'm2', file: 'locations/L01/hall.png', view: true },
    { order: 3, role: 'audio_references', kind: 'AUDIO', n: 1, label: 'AUDIO REFERENCE 1', tag: 'HALL VOICE', media_id: 'm3', file: 'cast/C05/voice.mp3' },
  ],
  layout: { previz_take: 'previz/S1/S1-previz-take-4.json', previz_take_number: 4, storyboard: 'previz/S1/storyboard/v3', storyboard_version: 'v3' },
  lists: { media_list: 'generations/S1/prompt/S1-media-v2.json', take_medias: 'generations/S1/prompt/S1-take-medias-v2.json' },
  spend: { row: true, cost: '36' },
  differences: [],
};
const MEDIA = { media: [
  { kind: 'VIDEO', tag: 'MAREN', file: 'elements/C01/E-C01.mp4', desc: 'Maren, exactly as in this reference.' },
  { kind: 'IMAGE', tag: 'HALL', file: 'locations/L01/hall.png', desc: 'The hall. A voice is {AUDIO:HALL VOICE}.' },
  { kind: 'AUDIO', tag: 'HALL VOICE', file: 'cast/C05/voice.mp3' },
] };

async function main(): Promise<void> {
  const dir = path.join(root, 'film');
  const w = async (rel: string, body: string) => { await fs.mkdir(path.dirname(path.join(dir, rel)), { recursive: true }); await fs.writeFile(path.join(dir, rel), body); };
  await w('generations/S1/takes/take1/S1-take1.jobid', 'abcdef12-3456\n');
  await w('generations/S1/takes/take1/S1-take1-sent.json', JSON.stringify(RECORD));
  await w('generations/S1/takes/take2/S1-take2.jobid', 'abcdef12-9999\n');
  await w('generations/S1/prompt/S1-media-v2.json', JSON.stringify(MEDIA));
  await w('elements/C01/E-C01.mp4', 'x');
  await w('locations/L01/hall.png', 'x');
  // cast/C05/voice.mp3 is left out: the record marks it missing

  const ctx = { dir, warn: new Warnings() };
  const { scenes } = await readScenes(ctx, [], []);
  const takes = scenes.find((s) => s.id === 'S1')?.takes ?? [];
  check(takes.find((t) => t.id === 'take1')?.sent === 'generations/S1/takes/take1/S1-take1-sent.json', 'the scene reader finds take 1’s record beside it');
  check(takes.some((t) => t.id === 'take2') && takes.find((t) => t.id === 'take2')?.sent === undefined, 'take 2 has none, and says so by having no path');

  const rec = await readSent(ctx, 'generations/S1/takes/take1/S1-take1-sent.json');
  check(!!rec && rec.prompt.text === PROMPT && rec.prompt.version === 'v2' && rec.jobId === 'abcdef12-3456', 'the record reads with the prompt exactly as sent');
  check(!!rec && rec.model === 'seedance_2_5' && rec.settings.duration === 12 && rec.settings.draft === true && rec.settings.audio === true && rec.settings.seed === null && rec.settings.aspect === '9:16', 'the model and every setting read');
  check(!!rec && rec.settings.more.some(([k, v]) => k === 'folder_id' && v === 'f-1'), 'a setting the view has no place for is kept as text');
  check(rec?.refs.map((r) => r.name).join(',') === 'Video 1,Image 1,Audio 1', 'the references, in the order sent, named as the prompt numbers them');
  check(rec?.refs[0].what === 'C01 element' && rec?.refs[1].view === true && rec?.refs[0].desc === 'Maren, exactly as in this reference.', 'each with what it is and the media list’s words');
  check(rec?.refs[1].desc === 'The hall. A voice is AUDIO REFERENCE 1.', 'the media list’s {AUDIO:…} reads as the prompt sent it');
  check(rec?.refs[2].missing === true && !rec?.refs[0].missing, 'a file no longer on disk is marked missing');
  check(rec?.layout?.previzTakeNumber === 4 && rec?.layout?.storyboardVersion === 'v3' && rec?.spend?.cost === '36', 'the layout and the spend row read');

  // a Blender take's record, as record_sent.py --backend blender wrote it (studio/tools/takes/test_blender_sent.py checks
  // the tool still writes it): no references, the render's settings, the previz it came from
  const blender = parseSent(JSON.parse(await fs.readFile(BLENDER_SENT, 'utf8')), 'generations/S1/takes/take1/S1-take1-sent.json');
  const more = new Map(blender?.settings.more);
  check(blender?.model === 'blender' && blender.refs.length === 0 && blender.prompt.text === 'Anna sets the loaf down and looks at the door.' && blender.prompt.version === undefined && blender.settings.resolution === '480p', 'a Blender take’s record reads: model blender, no references, its action text as the prompt');
  check(more.get('engine') === 'eevee' && more.get('samples') === '16' && more.get('fps') === '24' && !more.has('style'), `its render settings show as more (${JSON.stringify(blender?.settings.more)})`);
  check(blender?.layout?.previzTakeNumber === 4 && blender.layout.storyboard === undefined, 'its layout is the previz take it came from');
  check(JSON.stringify(blender?.blender) === JSON.stringify({ style: { id: 'blocky', version: 1 }, cast: [{ tag: 'ANNA', cid: 'C01', version: 2, rig: 'auto_weights' }], set: 'blender/sets/L01-bakery.blend', lipsync: { mode: 'shapes', cues: 1 }, final: false, blend: 'blender/S1/S1-take1.blend', script: 'previz/S1/S1.py' }),
    `what it was rendered with reads: style, cast, set, lip-sync, final, the .blend and script (${JSON.stringify(blender?.blender)})`);
  check(rec?.blender === undefined, 'a Seedance take\'s record has none');
  const mock = mockSent('sample-day1-takes', SENT_S2);
  check(mock?.model === 'blender' && mock.take === 'S2-take1' && mock.blender?.style?.id === 'blocky' && mock.blender.set === 'blender/sets/L01-bakery.blend', 'the sample\'s Blender record (S2 take 1) reads, its render with it');
  check(parseSent({ model: 'blender', prompt: { text: 'x' }, settings: { set: '' } }, SENT_S2)?.blender?.set === undefined, 'an empty set is left out, not "Set "');

  check(parseSent({ take: 'x' }, 'generations/S1/takes/take1/S1-take1-sent.json') === undefined, 'a file with no prompt text is not a record');
  await w('generations/S1/takes/take1/S1-take3-sent.json', '{ broken');
  check((await readSent(ctx, 'generations/S1/takes/take1/S1-take3-sent.json')) === undefined, 'a broken file reads as no record');
  check(!sentPathOk('generations/../../etc/S1-take1-sent.json') && !sentPathOk('/etc/x-sent.json') && !sentPathOk('generations/S1/takes/take1/S1-take1.jobid') && sentPathOk('generations/FIX-door-S4/takes/take2/FIX-door-S4-take2-sent.json'), 'only a -sent.json under the film’s takes is read');

  // takes in flight: a job id with no video beside it, not blocked or failed, no refund row
  await w('generations/S2/takes/take1/S2-take1.jobid', 'aaaa1111-0001\n');
  await w('generations/S2/takes/take1/S2-take1-480p.mp4', 'x');
  await w('generations/S2/takes/take2/S2-take2.jobid', 'aaaa1111-0002\n');
  await w('generations/S2/takes/take2/failed.txt', 'status: failed\n');
  await w('generations/S2/takes/take3/S2-take3.jobid', 'aaaa1111-0003\n');
  await w('generations/S2/takes/take4/S2-take4.jobid', 'aaaa1111-0004\n');
  const row = (job: string, service: string, costText: string, refund = false): SpendLineX =>
    ({ date: '2026-12-02', what: 'S2 take', service, jobId: job, cost: { credits: 1 }, more: { costText, line: 1, ...(refund ? { refund } : {}) } }) as SpendLineX;
  const spend = [
    row('abcdef12-9999', 'Higgsfield magi_2 1080p, 26 s', '120 cr'),
    row('aaaa1111-0003', 'Higgsfield seedance_2_5 480p draft', '0 credits (failed, not charged)'),
    row('aaaa1111-0004', 'Higgsfield seedance_2_5 720p', '40 cr'),
    row('aaaa1111-0004', 'Higgsfield seedance_2_5 (refund)', '+40 cr', true),
  ];
  const st = (await readScenes({ dir, warn: new Warnings() }, spend, [])).scenes;
  const of = (sc: string, id: string) => st.find((s) => s.id === sc)?.takes.find((t) => t.id === id);
  const t1 = (await readScenes({ dir, warn: new Warnings() }, [], [])).scenes.find((s) => s.id === 'S1')?.takes.find((t) => t.id === 'take1')?.flight;
  check(t1?.at === '2026-11-19T10:00:00.000Z' && t1?.model === 'Seedance draft' && t1?.on === 'Higgsfield', `in flight: the sent record gives when it went out and on what model (${JSON.stringify(t1)})`);
  const t2 = of('S1', 'take2')?.flight;
  check(!!t2 && Math.abs(Date.parse(t2.at) - Date.now()) < 60_000 && t2.model === 'MAGI-2' && t2.on === 'Higgsfield', 'in flight with no record: the job id file’s time, the model and service from its spend row');
  check(!of('S2', 'take1')?.flight, 'landed: a video beside the job id is not in flight');
  check(!of('S2', 'take2')?.flight && of('S2', 'take2')?.stopped === 'failed', 'failed: failed.txt beside it is not in flight');
  check(!of('S2', 'take3')?.flight && !of('S2', 'take4')?.flight, 'failed: a "failed" or refund spend row for its job is not in flight');

  // the panel's rule: rendering under 3 h, a quiet "no video yet" to 24 h, gone after
  const now = Date.parse('2026-12-02T21:00:00Z');
  const at = (min: number) => new Date(now - min * 60_000).toISOString();
  const state = { scenes: [{ id: 'S3', takes: [
    { id: 'take3', kind: 'take', flight: { at: at(27), model: 'MAGI-2', on: 'Higgsfield' } },
    { id: 'take2', kind: 'take', flight: { at: at(200) } },
    { id: 'take1', kind: 'take', flight: { at: at(25 * 60) } },
    { id: 'take4', kind: 'take', path: 'x.mp4', flight: { at: at(1) } },
    { id: 'FIX-door-S3 · take 1', kind: 'pickup', flight: { at: at(2), model: 'Seedance 2.5' } },
  ] }] } as never;
  const rows = flightRows(state, now);
  check(rows.map((r) => `${r.label}:${r.stale}`).join(',') === 'FIX-door-S3 · take 1:false,S3 take 3:false,S3 take 2:true', 'rows: newest first, the 3 h one quiet, the 24 h one and the landed one gone');
  const words = flightWords(rows[1], now);
  check(words.what === 'S3 take 3 · MAGI-2 · rendering on Higgsfield' && /^sent \d\d:\d\d · 27 min ago$/.test(words.when), `a rendering row's words: ${words.what} · ${words.when}`);
  const quiet = flightWords(rows[2], now);
  check(quiet.what === 'S3 take 2 · no video yet' && quiet.when === 'sent 3 h ago', `a quiet row's words: ${quiet.what} · ${quiet.when}`);
  check(trayWords(0, 0, 0, 0) === 'Nothing running' && trayWords(1, 0, 2, 1) === '3 running · 1 take with no video yet' && trayWords(0, 0, 0, 2) === '2 takes with no video yet', 'the tray heading: nothing running only when nothing is');

  console.log(bad ? `\n${bad} failed` : '\nall passed');
  process.exit(bad ? 1 : 0);
}
main().catch((e) => { console.error(e); process.exit(1); });
