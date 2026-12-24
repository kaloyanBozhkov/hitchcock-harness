// npx tsx scripts/finish-blender-test.ts
// Finishing a film with Blender in it (#27), by the one rule in src/lib/paidWork.ts: on a film with any sign of Blender,
// paid video work is offered only for a take known to be Higgsfield's by the first of its record, spend row and card that
// says what made it; on a film with no
// sign of it, the Finish page and the Edit page's 1080p view say and ask word for word what they always did.
//   - Small films in the temp folder, their takes real files made with ffmpeg, read by the real readers (buildFilmState,
//     readFinish, readFullSize), each with what is expected of every take.
//   - Every message about full size either page can put in Alma's box is walked on every film: one with a paid word in it
//     names only takes known to be Higgsfield's, and a film with no such take has no paid word in any.
// No real film is read or written.
import { execFileSync } from 'node:child_process';
import { copyFileSync, mkdirSync, mkdtempSync, rmSync, utimesSync, writeFileSync } from 'node:fs';
import os from 'node:os';
import path from 'node:path';
import type { Timeline } from '../src/server/types';
import type { FinishAsk } from '../src/components/pages/finishVideo';
import type { FullAsk } from '../src/components/edit/UpscaleCheck';

const root = mkdtempSync(path.join(os.tmpdir(), 'finish-blender-'));
process.on('exit', () => rmSync(root, { recursive: true, force: true }));
process.env.HARNESS_FILM_REPO = root;
process.env.HARNESS_DIR = path.join(root, 'harness');
process.env.HARNESS_NO_CUT_WATCH = '1';

let bad = 0;
const check = (ok: boolean, what: string, got?: unknown): void => { if (!ok) bad++; console.log(`${ok ? '✓' : '✗'} ${what}${ok || got === undefined ? '' : `: ${JSON.stringify(got)}`}`); };
const same = (a: unknown, b: unknown): boolean => JSON.stringify(a) === JSON.stringify(b);
const PAID = /seedance|higgsfield|upscal|finaliz|paid/i;
const AGO = new Date(Date.now() - 60_000);   // a full-size file counts only once it has rested

type By = 'blender' | 'higgsfield' | 'unknown';
/** A clip of the cut. `file`: not a take (a card, a previz clip, a board). `sent`: its record, a text as it is. */
interface T { id: string; n?: number; full?: boolean; sent?: object | string; job?: string; copyOf?: string; file?: string; plan?: true; ago?: number }
const B = { model: 'blender', settings: { resolution: '1080p' }, prompt: { text: 'x' }, references: [] };
const H = { model: 'seedance_2_5', settings: { resolution: '480p', draft: true }, prompt: { text: 'x' }, references: [] };
const JOB = '3f2a1b4c-9d8e-4f7a-8b6c-5d4e3f2a1b0c';
const row = (service: string, cost: string) => `# Spend\n\n| date | stage | service | job | seconds | cost | what for |\n|---|---|---|---|---|---|---|\n| 2026-12-20 | 7 Takes | ${service} | ${JOB} | 12 s | ${cost} | S1 take 1 |\n`;
const BLENDER_ROW = row('Blender (local) · EEVEE 480p', '0 cr'), SEEDANCE_ROW = row('Higgsfield seedance_2_5, 480p draft', '36 cr');
const card = (title: string, sub: string) => JSON.stringify({ sections: [{ heading: 'Takes', cards: [{ type: 'video', title, sub, text: ['x'], file: 'generations/S1/takes/take1/S1-take1-480p.mp4' }] }] });
const ON = '- Video: Blender, style cute', OFF = '- Budget: 100 credits';
const relOf = (t: T) => t.file ?? `generations/${t.id}/takes/take${t.n ?? 1}/${t.id}-take${t.n ?? 1}-480p.mp4`;

async function main(): Promise<void> {
  const { FFMPEG } = await import('../src/server/edit/probe');
  const { buildFilmState } = await import('../src/server/films/state');
  const { readFinish } = await import('../src/server/films/read/finish');
  const { readFullSize } = await import('../src/server/edit/fullsize');
  const { filmTarget } = await import('../src/server/actions/film');
  const { finishPlan } = await import('../src/components/pages/finishVideo');
  const { picturePieces } = await import('../src/components/edit/fullsize');
  const { fullCounts, whatIsLeft } = await import('../src/components/edit/left');
  const { liveMarks } = await import('../src/components/edit/marks');
  const { checkTakes, fullAsks } = await import('../src/components/edit/UpscaleCheck');
  const { FRAMES_AS_MADE, qcSpec, runQCText } = await import('../src/components/lib/qc');
  const { hasSigns, UNKNOWN_MAKER, withSigns } = await import('../src/lib/paidWork');
  const { namesBlender } = await import('../src/lib/video');

  const small = path.join(root, 'small.mp4'), big = path.join(root, 'big.mp4');
  for (const [f, size] of [[small, '480x854'], [big, '1080x1920']]) execFileSync(FFMPEG, ['-v', 'error', '-f', 'lavfi', '-i', `color=c=gray:s=${size}:r=24:d=0.5`, '-pix_fmt', 'yuv420p', '-y', f]);
  const tc = (s: number) => String(s);

  /** A film of these clips, read as the app reads it. `also`: takes on disk that are not in the cut; `cut: false`: no cut. */
  const film = async (slug: string, brief: string, clips: T[], o: { files?: Record<string, string>; also?: T[]; cut?: false } = {}) => {
    const dir = path.join(root, 'assets/films', slug);
    const put = (rel: string, body: string) => { const p = path.join(dir, rel); mkdirSync(path.dirname(p), { recursive: true }); writeFileSync(p, body); };
    put('brief.md', `# ${slug}\n\n${brief}\n`);
    for (const [rel, body] of Object.entries(o.files ?? {})) put(rel, body);
    for (const t of [...clips, ...(o.also ?? [])]) {
      const rel = relOf(t), at = path.posix.dirname(rel), name = `${t.id}-take${t.n ?? 1}`;
      if (!t.file) put(`generations/${t.id}/${t.id}-scene.md`, `# ${t.id} · A scene\n\n**Length:** 1 s\n**Shots:** 1\n`);
      if (t.sent) put(`${at}/${name}-sent.json`, typeof t.sent === 'string' ? t.sent : JSON.stringify(t.sent));
      if (t.job) put(`${at}/${name}.jobid`, `${t.job}\n`);
      if (t.copyOf) put(`${at}/variation.json`, JSON.stringify({ from: `assets/films/${slug}/${t.copyOf}`, note: 'copy', startedAt: '2026-12-24T10:00:00Z', copyOf: `assets/films/${slug}/${t.copyOf}` }));
      const p = path.join(dir, rel);
      mkdirSync(path.dirname(p), { recursive: true });
      copyFileSync(t.full ? big : small, p);
      const when = t.ago ? new Date(Date.now() - t.ago) : AGO;
      utimesSync(p, when, when);
    }
    const src = (t: T) => `assets/films/${slug}/${relOf(t)}`;
    const tl = { version: 'v1', fps: 24, width: 1080, height: 1920, at: '2026-12-24T10:00:00.000Z', by: 'user', note: 'v1', markers: [],
      tracks: [{ id: 'V1', kind: 'video', name: 'Picture', clips: clips.map((t, i) => ({ id: `c${i}`, src: src(t), at: i * 0.5, in: 0, out: 0.5, ...(t.plan ? { plan: 'board', text: 'She looks up', scene: t.id, shot: 1 } : t.file ? {} : { takeRef: { scene: t.id, take: `take ${t.n ?? 1}` } }) })) }] } as unknown as Timeline;
    if (o.cut !== false) put('cut/v1.json', JSON.stringify(tl));
    const video = (await readFinish(await buildFilmState({ slug, title: slug, folder: dir, repo: root, flow: 'video-driven', status: 'in-progress', stage: 9 } as never))).video;
    const info = await readFullSize((await filmTarget(slug, root))!);
    const pieces = picturePieces(tl, info);
    const rows = checkTakes(tl, pieces, new Map(), new Map(), info).takes;
    const plan = finishPlan(video, 'cut v1');
    // every message about full size: the Finish page's, and the Edit page's for the whole cut and for each shot, with
    // every take marked for Seedance that may be
    const marks = new Set(liveMarks(clips.map((t) => ({ src: src(t), take: '', markedAt: '', cut: 'v1', shots: [] })), info).map((m) => m.src));
    const finishAsks = [plan.make, plan.again, plan.record, plan.master].filter((a): a is FinishAsk => !!a);
    const editAsks: FullAsk[] = [undefined, ...rows.map((t) => t.src)].flatMap((one) => Object.values(fullAsks({ takes: rows, marks, version: 'v1', tc, fps: 24, src: one })));
    const qc = runQCText('recipes/qc-critic.md', plan.kind === 'blender' ? FRAMES_AS_MADE : qcSpec('frames'), 'film', 'frames');
    return { slug, tl, src, video, info, pieces, rows, plan, marks, finishAsks, editAsks, qc };
  };
  type Film = Awaited<ReturnType<typeof film>>;

  /** The walk: `known` are the takes (by name, "S2 take 1") known to be Higgsfield's. */
  const walk = (f: Film, known: string[]): void => {
    const wrong: string[] = [];
    for (const a of f.finishAsks) {
      if (!PAID.test(`${a.label} ${a.button} ${a.text}`)) continue;
      const named = /^Make the 1080p of (.+?) with Seedance 2\.5 for cut v1:/.exec(a.text)?.[1].split(/, | and /) ?? ['?'];
      if (!named.length || named.some((n) => !known.includes(n))) wrong.push(a.text);
    }
    const ok = known.map((n) => `/${n.replace(' take ', '-take')}-480p.mp4`);
    for (const a of f.editAsks) {
      if (!PAID.test(`${a.label} ${a.text}`)) continue;
      const files = [...a.text.matchAll(/\((assets\/films\/[^)]+)\)/g)].map((m) => m[1]);
      if (!files.length || files.some((x) => !ok.some((e) => x.endsWith(e)))) wrong.push(a.text);
    }
    if (PAID.test(f.qc)) wrong.push(f.qc);
    if ([...f.marks].some((m) => !ok.some((e) => m.endsWith(e)))) wrong.push(`marks ${[...f.marks].join()}`);
    // with nothing known to be Higgsfield's, no word of paid work anywhere the card, the shots or the check speak
    if (!known.length) {
      const said = [JSON.stringify(f.plan), JSON.stringify(f.finishAsks), JSON.stringify(f.editAsks), f.pieces.map((p) => p.label).join(), JSON.stringify(FRAMES_AS_MADE.checks), FRAMES_AS_MADE.reads];
      for (const x of said) if (PAID.test(x.replaceAll(UNKNOWN_MAKER, ''))) wrong.push(x);
    }
    check(!wrong.length, `${f.slug}: every message names only takes known to be Higgsfield's (${known.join(', ') || 'none'})`, wrong);
  };

  // ---- no sign of Blender: as it always was
  const PREVIZ = '\n| 2026-12-20 | 5 Previz | Higgsfield nano_banana, for the Blender previz | 55a2b3c4-5555-4aaa-8bbb-000000000005 | 4 images | 8 cr | boards |\n';
  const hf = await film('hf', OFF, [{ id: 'S1', sent: H }, { id: 'S2' }, { id: 'T', file: 'cut/cards/title-480x854.mp4' }], { files: { 'spend.md': SEEDANCE_ROW.trimEnd() + PREVIZ } });
  check(hf.video === undefined && !('makers' in hf.info), 'no sign of Blender (a row about the previz is none): nothing new in what the pages read', hf.video);
  check(same(hf.finishAsks, [{ id: 'finish:1080', button: 'Render the 1080p master of cut v1', label: 'Make the 1080p · cut v1', text: 'Make the 1080p of cut v1 with Seedance 2.5: finalize each take at 1080p, then render the master.' }])
    && hf.plan.sub === 'Seedance 2.5 · per take, on your word' && !hf.plan.intro && !hf.plan.waits, 'no sign: the Finish page\'s words and its ask are unchanged', hf.plan);
  check(finishPlan(undefined, 'cut v1', { settled: true }).sub === 'Seedance 2.5' && finishPlan(undefined, 'cut v1', { hasMaster: true }).make?.button === 'Render cut v1 again', 'no sign: delivered, and with a master, as before');
  const lines = (id: string, i: number) => `- ${id === 'T' ? 'title-480x854.mp4' : 'take 1'} (${hf.tl.tracks[0].clips[i].src}): ${id === 'T' ? '' : `${id} `}at 0:0${Math.floor(i / 2)} at ${i * 0.5}`;
  const all = [lines('S1', 0), lines('S2', 1), lines('T', 2)].join('\n');
  const whole = fullAsks({ takes: hf.rows, marks: hf.marks, version: 'v1', tc, fps: 24 });
  check(same(Object.keys(whole), ['seedance', 'upscale', 'first'])
    && same(whole.upscale, { id: 'upscaled:v1', label: 'Upscale · 3 takes', text: `Upscale these takes on Higgsfield for cut v1, each whole take so later trims stay covered; these shots play at 480p in the 1080p view:\n${all}\n` })
    && same(whole.first, { id: 'upscaled:v1', label: 'Seedance 2.5 · 3 takes', text: `Finalize these takes at 1080p with Seedance 2.5 for cut v1, each as its …-1080p.mp4 beside its 480p. Every shot of a take finalized this way is replaced in the cut by the new full-size take:\n${all}\n` })
    && whole.seedance?.id === 'seedance:v1' && whole.seedance.label === 'Redo in Seedance · 3 takes', 'no sign: the Edit page\'s asks are word for word what they were, the title card in them too', whole);
  check(hf.pieces.every((p) => p.label === 'not upscaled' && !('offer' in p)) && same(fullCounts(hf.pieces, new Set()), { shots: 3, full: 0, takes: 0, markedShots: 0 }), 'no sign: the shots\' labels and What\'s next\'s counts are unchanged', hf.pieces);

  // ---- a sign of Blender: what made each take in the cut, and the walk
  interface Case { slug: string; brief: string; clips: T[]; by: (By | 'none')[]; o?: Parameters<typeof film>[3] }
  const s1 = (o: Partial<T> = {}): T => ({ id: 'S1', ...o }), s2 = (o: Partial<T> = {}): T => ({ id: 'S2', ...o });
  const cases: Case[] = [
    { slug: 'blender', brief: ON, clips: [s1({ full: true, sent: B }), s2({ full: true, sent: B })], by: ['blender', 'blender'] },
    { slug: 'blender-small', brief: ON, clips: [s1({ full: true, sent: B }), s2({ sent: B })], by: ['blender', 'blender'] },
    { slug: 'mixed', brief: `${ON}\n- Video for S2: Higgsfield`, clips: [s1({ full: true, sent: B }), s2({ sent: H }), { id: 'S3', sent: B }], by: ['blender', 'higgsfield', 'blender'] },
    { slug: 'mixed-ready', brief: ON, clips: [s1({ full: true, sent: B }), s2({ sent: H })], by: ['blender', 'higgsfield'] },
    // 1. not takes: a storyboard picture, a title card, a previz clip
    { slug: 'half-made', brief: ON, clips: [s1({ full: true, sent: B }), { id: 'S2', file: 'previz/S2/boards/p1.png', plan: true }], by: ['blender', 'none'] },
    { slug: 'cards', brief: ON, clips: [s1({ full: true, sent: B }), { id: 'T', file: 'cut/cards/title-480x854.mp4' }, { id: 'P', file: 'previz/S2/S2-previz-take-1.mp4' }], by: ['blender', 'none', 'none'] },
    // 2. the brief names no Blender: a spend row, a card, a record cut off or with no prompt, a hand copy
    { slug: 'by-row', brief: OFF, clips: [s1({ job: JOB })], by: ['blender'], o: { files: { 'spend.md': BLENDER_ROW } } },
    { slug: 'by-card', brief: OFF, clips: [s1()], by: ['blender'], o: { files: { 'review/cards.json': card('S1 take 1 (Blender)', 'Blender · 12.0 s · 480x854 · 0 credits') } } },
    { slug: 'cut-off', brief: OFF, clips: [s1({ sent: '{"take":"S1-take1","model":"blender","sett' })], by: ['blender'] },
    { slug: 'cut-off-row', brief: OFF, clips: [s1({ sent: '{"take":"S1-ta', job: JOB })], by: ['blender'], o: { files: { 'spend.md': BLENDER_ROW } } },
    { slug: 'no-prompt', brief: OFF, clips: [s1({ sent: { model: 'blender', settings: { resolution: '480p' } } })], by: ['blender'] },
    { slug: 'hand-copy', brief: OFF, clips: [s1({ n: 2, copyOf: relOf(s1()) })], by: ['blender'], o: { also: [s1({ sent: B })] } },
    { slug: 'capital', brief: OFF, clips: [s1({ sent: { ...B, model: 'Blender' } })], by: ['blender'] },
    { slug: 'model-name', brief: OFF, clips: [s1({ sent: { ...B, model: 'blender_cycles' } })], by: ['blender'] },
    // the first source that says it: the record, then the row, then the card; a copy goes by its take's record before its card
    { slug: 'record-over-card', brief: ON, clips: [s1({ sent: H })], by: ['higgsfield'], o: { files: { 'review/cards.json': card('S1 take 1 (Blender previz, same framing)', 'Blender previz left, the take right') } } },
    { slug: 'record-over-row', brief: ON, clips: [s1({ sent: B, job: JOB })], by: ['blender'], o: { files: { 'spend.md': SEEDANCE_ROW } } },
    { slug: 'row-over-card', brief: ON, clips: [s1({ job: JOB })], by: ['higgsfield'], o: { files: { 'spend.md': SEEDANCE_ROW, 'review/cards.json': card('S1 take 1 (Blender)', 'Blender · 12.0 s') } } },
    { slug: 'copy-over-card', brief: ON, clips: [s1({ copyOf: relOf(s1({ n: 2 })) })], by: ['higgsfield'], o: { also: [s1({ n: 2, sent: H })], files: { 'review/cards.json': card('S1 take 1 (Blender)', 'Blender · 12.0 s') } } },
    { slug: 'bad-style', brief: '- Video: Blender, style Cute Style', clips: [s1()], by: ['unknown'] },
    { slug: 'scene-line', brief: '- Video for S2: Blender', clips: [s1(), s2({ sent: H })], by: ['unknown', 'higgsfield'] },
    // a Blender take not in the cut is a sign for the whole film
    { slug: 'elsewhere', brief: OFF, clips: [s1(), s2({ sent: H })], by: ['unknown', 'higgsfield'], o: { also: [{ id: 'S3', sent: B }] } },
    // Higgsfield's on a film now on Blender: known by its record, row, card or the take it copies; another service is not it
    { slug: 'was-row', brief: ON, clips: [s1({ job: JOB })], by: ['higgsfield'], o: { files: { 'spend.md': SEEDANCE_ROW } } },
    { slug: 'was-card', brief: ON, clips: [s1()], by: ['higgsfield'], o: { files: { 'review/cards.json': card('S1 take 1 (Seedance draft)', '12.0 s · 480x854 draft') } } },
    { slug: 'was-copy', brief: ON, clips: [s1({ n: 2, copyOf: relOf(s1()) })], by: ['higgsfield'], o: { also: [s1({ sent: H })] } },
    { slug: 'was-nothing', brief: ON, clips: [s1({ job: JOB }), s2({ full: true, sent: B })], by: ['unknown', 'blender'] },
    { slug: 'was-cut-off', brief: ON, clips: [s1({ sent: '{"model":"seedance_2_5",' })], by: ['unknown'] },
    { slug: 'on-fal', brief: ON, clips: [s1({ job: JOB })], by: ['unknown'], o: { files: { 'spend.md': row('fal.ai · kling_2_6', 'about $0.30') } } },
  ];
  const films = new Map<string, Film>();
  for (const c of cases) {
    const f = await film(c.slug, c.brief, c.clips, c.o);
    films.set(c.slug, f);
    check(same(c.clips.map((t) => f.info.makers?.[f.src(t)] ?? 'none'), c.by), `${c.slug}: what made each clip's take is ${c.by.join(', ')}`, f.info.makers);
    walk(f, c.clips.filter((_, i) => c.by[i] === 'higgsfield').map((t) => `${t.id} take ${t.n ?? 1}`));
    // and what is known to be Higgsfield's keeps its paid step
    const known = c.by.includes('higgsfield');
    check(known === !!f.plan.make && known === f.editAsks.some((a) => /Upscale these takes on Higgsfield/.test(a.text)), `${c.slug}: the paid step is ${known ? 'there for the take known to be Higgsfield\'s' : 'not offered'}`, f.plan);
  }
  const of = (slug: string) => films.get(slug)!;

  // ---- no sign of Blender: a word of it somewhere, on takes whose record or spend row says Seedance
  const PV: T = { id: 'P', file: 'previz/S1/S1-previz-take-1.mp4' };
  const twoFiles = JSON.stringify({ sections: [{ heading: 'Takes', cards: [{ type: 'video', title: 'S1 take 1 beside its previz', sub: 'Blender previz left, Seedance take right', files: ['generations/S1/takes/take1/S1-take1-480p.mp4', PV.file] }] }] });
  for (const [slug, clips, files] of [
    ['card-line', [s1({ sent: H, job: JOB })], { 'spend.md': SEEDANCE_ROW, 'review/cards.json': card('S1 take 1', 'Blender previz left, the take right') }],
    ['card-title', [s1({ sent: H, job: JOB })], { 'spend.md': SEEDANCE_ROW, 'review/cards.json': card('S1 take 1 (Blender previz, same framing)', '15 credits') }],
    ['card-two-files', [s1({ sent: H, job: JOB })], { 'spend.md': SEEDANCE_ROW, 'review/cards.json': twoFiles }],
    ['card-record-only', [s1({ sent: H })], { 'review/cards.json': card('S1 take 1 (Blender)', 'Blender · 12.0 s') }],
    ['card-row-only', [s1({ job: JOB })], { 'spend.md': SEEDANCE_ROW, 'review/cards.json': card('S1 take 1 (Blender)', 'Blender · 12.0 s') }],
    ['row-of-another', [s1({ sent: H, job: JOB })], { 'spend.md': BLENDER_ROW }],
    ['row-of-previz', [s1({ sent: H })], { 'spend.md': BLENDER_ROW }],
  ] as [string, T[], Record<string, string>][]) {
    const f = await film(slug, OFF, clips, { files, also: [PV] });
    check(f.video === undefined && !('makers' in f.info) && f.finishAsks.length === 1 && f.plan.make?.text === hf.plan.make?.text && f.editAsks.some((a) => /Upscale these takes on Higgsfield/.test(a.text)), `${slug}: a word of Blender beside a Seedance take is no sign: its paid 1080p is offered as ever`, [f.info.makers, f.plan]);
  }

  // ---- what each says in place of the paid step
  check(of('blender').plan.kind === 'blender' && !!of('blender').plan.master && !of('blender').plan.open.length && !of('blender').editAsks.length, 'Blender, full size: Render master next, nothing to ask', of('blender').plan);
  check(same(of('blender-small').plan.open, [{ name: 'S2 take 1', why: 'render again in Blender' }]) && !!of('blender-small').plan.again && !of('blender-small').plan.master
    && of('blender-small').editAsks.every((a) => /^Render these takes again in Blender/.test(a.text) && a.text.includes('S2-take1') && !a.text.includes('S1-take1')) && fullCounts(of('blender-small').pieces, new Set()).rest === 'blender',
  'a 480p Blender take is rendered again in Blender, on both pages and in What\'s next', of('blender-small').editAsks);
  const cards = of('cards'), copies = fullAsks({ takes: cards.rows, version: 'v1', tc, fps: 24, size: cards.tl });
  check(same(Object.keys(copies), ['copy']) && copies.copy?.label === 'Make it full size · 2 files' && ['title-480x854.mp4', 'S2-previz-take-1.mp4', '-1080x1920.mp4', 'no credits and no video job'].every((x) => copies.copy!.text.includes(x)) && !copies.copy.text.includes('S1-take1'), 'a title card and an added clip: a full-size copy of each is asked for, nothing paid', copies);
  const next = { ...fullCounts(cards.pieces, new Set()), has: true };
  const step = whatIsLeft({ cut: 'v1', versions: ['v1'], ready: true, approved: { version: 'v1' }, full: next, sound: { music: 0, effects: 0 }, subs: { lines: 0, srt: 0, unread: 0 }, master: {}, ticks: {} }).steps.find((x) => x.id === 'full');
  check(next.rest === 'copy' && step?.action?.label === 'Ask Alma to make them full size' && step.action.do.kind === 'upscaled', 'only cards left at 480p: What\'s next asks for them, so the step can be done', [next, step]);
  const { copyFileSync: cp } = await import('node:fs');
  cp(big, path.join(root, 'assets/films/cards/cut/cards/title-1080x1920.mp4'));
  utimesSync(path.join(root, 'assets/films/cards/cut/cards/title-1080x1920.mp4'), AGO, AGO);
  const done = await readFullSize((await filmTarget('cards', root))!);
  check(fullAsks({ takes: checkTakes(cards.tl, picturePieces(cards.tl, done), new Map(), new Map(), done).takes, version: 'v1', tc, fps: 24 }).copy?.label === 'Make it full size · 1 file', 'the copy beside the card makes it full size, and it is asked for no more');
  check(!of('half-made').editAsks.length && of('half-made').rows[1]?.offer === 'none' && !of('half-made').plan.master && fullCounts(of('half-made').pieces, new Set()).rest === 'none', 'a half-made film: nothing is asked for a storyboard picture, and the master waits for its take', [of('half-made').rows, of('half-made').editAsks, fullCounts(of('half-made').pieces, new Set())]);
  check(same(of('was-nothing').plan.open, [{ name: 'S1 take 1', why: UNKNOWN_MAKER }]) && !!of('was-nothing').plan.record && !of('was-nothing').plan.master && of('was-nothing').editAsks.every((a) => /^Nothing on record says what made these takes/.test(a.text)) && of('was-nothing').pieces[0].label === 'not known what made it',
    'a take with nothing on record: said beside it, with a way to ask Alma', of('was-nothing').plan);
  const unsure = [of('was-nothing').plan, of('bad-style').plan, of('scene-line').plan, finishPlan({ blender: [], higgsfield: [], unknown: [{ name: 'S1 take 1', full: true }], cut: true }, 'cut v1')];
  check(same(unsure.map((p) => [p.kind, p.intro]), [['unknown', 'unknown'], ['unknown', 'unknown'], ['mixed', 'unknown'], ['unknown', 'full']]) && unsure.every((p) => !/Blender · on this computer/.test(p.sub)) && !!unsure[3].master, 'a take nobody knows the maker of: the page does not say Blender makes your takes', unsure);
  // 6. the master is not asked for while another take is left to do
  const mixed = of('mixed').plan, ready = of('mixed-ready').plan;
  check(mixed.make?.button === 'Make the 1080p of S2 take 1' && !/then render the master/.test(mixed.make.text) && /nothing else yet/.test(mixed.make.text) && /Leave S1 take 1 and S3 take 1 out of every paid job\.$/.test(mixed.make.text), 'mixed, a Blender take left to redo: only the 1080p of the named take is asked', mixed.make);
  check(ready.make?.button === 'Render the 1080p master of cut v1' && /finalize that take at 1080p, then render the master\. Leave S1 take 1 out/.test(ready.make.text), 'mixed, nothing else left: the 1080p, then the master', ready.make);
  check(!finishPlan({ blender: [{ name: 'S1 take 1', full: true }], higgsfield: [{ name: 'S2 take 1', full: true }], unknown: [], cut: true }, 'cut v1').make, 'mixed, all full size: nothing left to pay for');

  // ---- 3. before a take is in the cut: the takes already made, whatever the brief says
  const back = await film('back-nocut', OFF, [s1({ full: true, sent: B }), s2({ full: true, sent: B })], { cut: false });
  check(same(back.video, { blender: [{ name: 'S1 take 1', full: true }, { name: 'S2 take 1', full: true }], higgsfield: [], unknown: [] }) && !back.plan.make && !back.plan.master, 'no cut, the brief names no Blender: its Blender takes are known', back.video);
  walk(back, []);
  const scene = await film('scene-nocut', `${ON}\n- Video for S2: Higgsfield`, [s1({ full: true, sent: B }), s2({ full: true, sent: B })], { cut: false });
  check(!scene.plan.make && scene.video?.blender.length === 2, 'no cut, S2 set to Higgsfield but made in Blender: no paid ask', scene.video);
  walk(scene, []);
  const newest = await film('newest-nocut', ON, [s1({ sent: H, ago: 9e6 }), s1({ n: 2, full: true, sent: B }), s2({ sent: H })], { cut: false });
  check(same([newest.video?.blender.map((t) => t.name), newest.video?.higgsfield.map((t) => t.name)], [['S1 take 2'], ['S2 take 1']]), 'no cut: the newest take of each scene counts', newest.video);
  walk({ ...newest, editAsks: [] }, ['S1 take 1', 'S2 take 1']);
  const none = await film('none-nocut', ON, [], { cut: false });
  check(none.plan.kind === 'blender' && !none.finishAsks.length && !none.plan.waits?.includes('as it is'), 'no take yet on a Blender film: nothing to ask', none.plan);
  walk(none, []);

  // ---- 5. what the page knows before the server's facts say it
  const land = of('mixed').src({ id: 'S9' }), takes = [{ src: land, madeBy: { model: 'Blender' } }];
  const stale = withSigns(of('mixed').info, { takes })!, first = withSigns(hf.info, { takes })!, now = withSigns(hf.info, { brief: `# x\n\n${ON}\n`, takes: [] })!;
  const offered = (info: typeof stale, f: Film, src: string) => { const tl = { ...f.tl, tracks: [{ ...f.tl.tracks[0], clips: [{ id: 'z', src, at: 0, in: 0, out: 0.5 }] }] } as Timeline; const rows = checkTakes(tl, picturePieces(tl, info), new Map(), new Map(), info).takes; return Object.keys(fullAsks({ takes: rows, marks: new Set([src]), version: 'v1', tc, fps: 24 })); };
  check(same(offered(of('mixed').info, of('mixed'), land), []) && same(offered(stale, of('mixed'), land), ['blender']), 'a take the facts do not have yet is offered nothing, or Blender once the page knows it');
  check(same(offered(first, hf, land), ['blender']) && same(offered(now, hf, hf.src(s1())), []), 'the first Blender take of a film, or its brief just changed: the older facts offer nothing paid');
  check(withSigns(hf.info, { brief: OFF, takes: [{ src: 'x', madeBy: { model: 'Seedance 2.5' } }] }) === hf.info && !hasSigns({ brief: OFF, takes: [] }), 'no sign on the page either: the facts as they are');

  // ---- the brief's line
  for (const [line, yes] of [['- Video: Blender', true], ['**Video:** **Blender**, style blocky', true], ['- Video: blender, style Bad One', true], ['Video — Blender', true], ['- Video for S2.1: Blender', true], ['- Video: Higgsfield', false], ['- Video elements: Blender previz', false], ['The Blender previz comes first.', false], ['- Video: Higgsfield, from the Blender previz', false], ['- Video: BlenderBottle ad, 30 s', false]] as const) {
    check(namesBlender(`# x\n\n${line}\n`) === yes, `"${line}" ${yes ? 'names' : 'does not name'} Blender`);
  }
}

void main().then(() => { console.log(bad ? `${bad} failed` : 'all passed'); process.exit(bad ? 1 : 0); }, (e: unknown) => { console.error(e); process.exit(1); });
