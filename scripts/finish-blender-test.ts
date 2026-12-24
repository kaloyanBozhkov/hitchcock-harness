// npx tsx scripts/finish-blender-test.ts
// Finishing a Blender film (#27): no take Blender made is ever offered a paid full-size job, on the Finish page or in the
// Edit page's 1080p view, and a Higgsfield film's page and asks are word for word what they were.
//   - Five small films in the temp folder, their takes real files made with ffmpeg, read by the real readers
//     (buildFilmState, readFinish, readFullSize): all Higgsfield; all Blender at full size; Blender with a 480p take;
//     both kinds in one cut; and one whose brief changed its mind (what made a take is its record's word, not the brief's).
//   - What the page says and asks (pages/finishVideo.ts) and what the 1080p view does (edit/UpscaleCheck.tsx).
// No real film is read or written.
import { execFileSync } from 'node:child_process';
import { mkdirSync, mkdtempSync, rmSync, utimesSync, writeFileSync } from 'node:fs';
import os from 'node:os';
import path from 'node:path';
import type { Timeline } from '../src/server/types';

const root = mkdtempSync(path.join(os.tmpdir(), 'finish-blender-'));
process.on('exit', () => rmSync(root, { recursive: true, force: true }));
process.env.HARNESS_FILM_REPO = root;
process.env.HARNESS_DIR = path.join(root, 'harness');
process.env.HARNESS_NO_CUT_WATCH = '1';

let bad = 0;
const check = (ok: boolean, what: string, got?: unknown): void => { if (!ok) bad++; console.log(`${ok ? '✓' : '✗'} ${what}${ok || got === undefined ? '' : `: ${JSON.stringify(got)}`}`); };
const PAID = /seedance|higgsfield|upscale/i;

type Take = { id: string; full: boolean; model?: 'blender' | 'seedance_2_5' };
const fileOf = (slug: string, id: string) => `assets/films/${slug}/generations/${id}/takes/take1/${id}-take1-480p.mp4`;
const AGO = new Date(Date.now() - 60_000);   // a full-size file counts only once it has rested

async function main(): Promise<void> {
  const { FFMPEG } = await import('../src/server/edit/probe');
  const { buildFilmState } = await import('../src/server/films/state');
  const { readFinish } = await import('../src/server/films/read/finish');
  const { readFullSize } = await import('../src/server/edit/fullsize');
  const { filmTarget } = await import('../src/server/actions/film');
  const { finishPlan } = await import('../src/components/pages/finishVideo');
  const { picturePieces } = await import('../src/components/edit/fullsize');
  const { fullCounts } = await import('../src/components/edit/left');
  const { liveMarks } = await import('../src/components/edit/marks');
  const { allBlender, blenderAsk, blenderLeft, checkTakes, paidTakes, seedanceAsk, upscaleAsk } = await import('../src/components/edit/UpscaleCheck');

  const film = async (slug: string, brief: string, takes: Take[], cut = true) => {
    const dir = path.join(root, 'assets/films', slug);
    const put = (rel: string, body: string) => { const p = path.join(dir, rel); mkdirSync(path.dirname(p), { recursive: true }); writeFileSync(p, body); };
    put('brief.md', `# ${slug}\n\n${brief}\n`);
    for (const t of takes) {
      const rel = `generations/${t.id}/takes/take1/${t.id}-take1`;
      put(`generations/${t.id}/${t.id}-scene.md`, `# ${t.id} · A scene\n\n**Length:** 1 s\n**Shots:** 1\n`);
      if (t.model) put(`${rel}-sent.json`, JSON.stringify({ take: `${t.id}-take1`, model: t.model, settings: { resolution: t.full ? '1080p' : '480p' }, prompt: { text: 'x' }, references: [] }));
      const p = path.join(dir, `${rel}-480p.mp4`);
      mkdirSync(path.dirname(p), { recursive: true });
      execFileSync(FFMPEG, ['-v', 'error', '-f', 'lavfi', '-i', `color=c=gray:s=${t.full ? '1080x1920' : '480x854'}:r=24:d=0.5`, '-pix_fmt', 'yuv420p', '-y', p]);
      utimesSync(p, AGO, AGO);
    }
    const tl = { version: 'v1', fps: 24, width: 1080, height: 1920, at: '2026-12-24T10:00:00.000Z', by: 'user', note: 'v1', markers: [],
      tracks: [{ id: 'V1', kind: 'video', name: 'Picture', clips: takes.map((t, i) => ({ id: `c${i}`, src: fileOf(slug, t.id), at: i * 0.5, in: 0, out: 0.5, takeRef: { scene: t.id, take: 'take 1' } })) }] } as unknown as Timeline;
    if (cut) put('cut/v1.json', JSON.stringify(tl));
    const state = await buildFilmState({ slug, title: slug, folder: dir, repo: root, flow: 'video-driven', status: 'in-progress', stage: 9 } as never);
    const video = (await readFinish(state)).video;
    const info = await readFullSize((await filmTarget(slug, root))!);
    const pieces = picturePieces(tl, info);
    return { tl, video, info, pieces, plan: finishPlan(video, 'cut v1'), rows: checkTakes(tl, pieces, new Map(), new Map(), info).takes };
  };
  const tc = (s: number) => String(s);
  const said = (x: unknown) => JSON.stringify(x);

  // ---- a Higgsfield film: as it always was
  const hf = await film('hf', '- Budget: 100 credits', [{ id: 'S1', full: false, model: 'seedance_2_5' }, { id: 'S2', full: false }]);
  check(hf.video === undefined && !('blender' in hf.info), 'Higgsfield: nothing new in what the pages read', [hf.video, hf.info]);
  check(hf.plan.make?.text === 'Make the 1080p of cut v1 with Seedance 2.5: finalize each take at 1080p, then render the master.' && hf.plan.make.label === 'Make the 1080p · cut v1' && hf.plan.sub === 'Seedance 2.5 · per take, on your word' && !hf.plan.again && !hf.plan.master && !hf.plan.blender, 'Higgsfield: the page\'s words and its ask are unchanged', hf.plan);
  check(finishPlan(undefined, 'cut v1', true).sub === 'Seedance 2.5', 'Higgsfield, delivered: the card says Seedance 2.5');
  check(paidTakes(hf.rows).length === 2 && !blenderLeft(hf.rows).length && hf.pieces.every((p) => p.label === 'not upscaled' && !('blender' in p)), 'Higgsfield: the 1080p view offers both takes, its labels unchanged', hf.pieces);
  check(said(fullCounts(hf.pieces, new Set())) === said({ shots: 2, full: 0, takes: 0, markedShots: 0 }), 'Higgsfield: What\'s next counts as before');

  // ---- a Blender film, its takes at 1080p under their -480p names
  const bl = await film('bl', '- Video: Blender, style cute', [{ id: 'S1', full: true, model: 'blender' }, { id: 'S2', full: true }]);
  check(said(bl.video) === said({ blender: [{ name: 'S1 take 1', full: true }, { name: 'S2 take 1', full: true }], higgsfield: [] }), 'Blender: both takes full size (the one with no record goes by its scene)', bl.video);
  check(bl.plan.kind === 'blender' && !bl.plan.make && !bl.plan.again && !!bl.plan.master && !PAID.test(said(bl.plan)), 'Blender: no paid ask, no word of one, Render master next', bl.plan);
  check(!PAID.test(said(finishPlan(bl.video, 'cut v1', true))), 'Blender, delivered: no word of a paid job');
  check(allBlender(bl.rows) && bl.rows.every((t) => t.own && t.full) && !paidTakes(bl.rows).length && !blenderLeft(bl.rows).length, 'Blender: the 1080p view offers nothing', bl.rows);

  // ---- a Blender film with a take that came out at 480p
  const small = await film('small', '- Video: Blender, style cute', [{ id: 'S1', full: true, model: 'blender' }, { id: 'S2', full: false, model: 'blender' }]);
  check(said(small.plan.redo) === said(['S2 take 1']) && !small.plan.make && !small.plan.master && !!small.plan.again && !PAID.test(said(small.plan)), 'a 480p Blender take is rendered again in Blender, never paid for', small.plan);
  const left = blenderLeft(small.rows);
  check(left.length === 1 && left[0].src === fileOf('small', 'S2') && !paidTakes(small.rows).length && !PAID.test(blenderAsk(left, 'v1', tc, 24)), 'the 1080p view asks Blender for that take only', blenderAsk(left, 'v1', tc, 24));
  check(small.pieces.some((p) => p.kind === 'small' && p.label === 'render again in Blender') && fullCounts(small.pieces, new Set()).blender === true, 'its shot reads "render again in Blender", in What\'s next too', small.pieces);
  const mark = (src: string) => ({ src, take: 'x', markedAt: '', cut: 'v1', shots: [] });
  check(!liveMarks([mark(fileOf('small', 'S2'))], small.info).length, 'a Seedance mark on a Blender take goes');

  // ---- both kinds in one cut
  const mix = await film('mix', '- Video: Blender, style cute\n- Video for S2: Higgsfield', [{ id: 'S1', full: true, model: 'blender' }, { id: 'S2', full: false, model: 'seedance_2_5' }, { id: 'S3', full: false, model: 'blender' }]);
  check(mix.plan.kind === 'mixed' && said(mix.plan.paid) === said(['S2 take 1']) && said(mix.plan.redo) === said(['S3 take 1']), 'mixed: only the Higgsfield take is to pay for, only the small Blender one to render again', mix.plan);
  check(/for S2 take 1 only: .*Blender made S1 take 1 and S3 take 1: leave them out of every paid job\.$/.test(mix.plan.make?.text ?? ''), 'mixed: the paid ask names its take and keeps Blender\'s out', mix.plan.make?.text);
  const paid = paidTakes(mix.rows);
  check(paid.length === 1 && [seedanceAsk(paid, 'v1', tc, 24), upscaleAsk(paid, 'v1', tc, 24)].every((t) => t.includes(fileOf('mix', 'S2')) && !/S[13]-take1/.test(t)), 'mixed: the 1080p view\'s paid asks hold the Higgsfield take alone', paid);
  check(liveMarks([mark(fileOf('mix', 'S2')), mark(fileOf('mix', 'S3'))], mix.info).map((m) => m.src).join() === fileOf('mix', 'S2'), 'mixed: a Seedance mark stays on the Higgsfield take only');
  const paidDone = finishPlan({ blender: [{ name: 'S1 take 1', full: true }], higgsfield: [{ name: 'S2 take 1', full: true }] }, 'cut v1');
  check(!paidDone.make && !!paidDone.master, 'mixed, all full size: nothing left to pay for');

  // ---- the record wins over the brief
  const was = await film('was', '- Budget: 100 credits', [{ id: 'S1', full: false, model: 'blender' }, { id: 'S2', full: false, model: 'seedance_2_5' }]);
  check(said(was.plan.paid) === said(['S2 take 1']) && said(was.info.blender) === said([fileOf('was', 'S1')]), 'a Blender take on a film whose brief names no Blender is still Blender\'s', was.plan);
  const now = await film('now', '- Video: Blender, style cute', [{ id: 'S1', full: false, model: 'seedance_2_5' }]);
  check(now.video === undefined && !now.info.blender, 'a Seedance take on a film now on Blender still has its 1080p', now.video);

  // ---- before a cut: by the scenes' routes
  const early = await film('early', '- Video: Blender, style cute', [{ id: 'S1', full: true, model: 'blender' }], false);
  check(early.plan.kind === 'blender' && !early.plan.make && !early.plan.master && !PAID.test(said(early.plan)), 'no cut yet: no paid ask on a Blender film', early.plan);
  const early2 = await film('early2', '- Video: Blender, style cute\n- Video for S2: Higgsfield', [{ id: 'S1', full: true }, { id: 'S2', full: false }], false);
  check(said(early2.plan.paid) === said(['S2']) && /for S2 only/.test(early2.plan.make?.text ?? ''), 'no cut yet, both kinds: the paid ask names the Higgsfield scene only', early2.plan);
}

void main().then(() => { console.log(bad ? `${bad} failed` : 'all passed'); process.exit(bad ? 1 : 0); }, (e: unknown) => { console.error(e); process.exit(1); });
