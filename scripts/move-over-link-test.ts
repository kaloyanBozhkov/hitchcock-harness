// npx tsx scripts/move-over-link-test.ts
// A shot dragged over its neighbour (model.ts moveClip, the plain move that lands on V2 and "Dialogue 2") keeps its
// picture and its sound one shot: they get one `link`, so deleting the moved shot takes its sound and that
// sound's cleaned clip with it, and a nudge moves all three by the same frame (the moved
// shot deleted left its cleaned voice playing; a nudge put the lip sync out by a frame). On the sample cut of
// sample-cleaned-dialogue and on a plain cut with no clean. The page's own steps after an edit (keepCleaned) are run as
// EditPage's `apply` runs them. One line per check.
import assert from 'node:assert/strict';
import type { Timeline, TimelineClip } from '../src/server/types';
import { filmTargetOf, validateTimeline } from '../src/server/edit/timeline';
import { deleteClips, moveClip, moveClips, partnerOf } from '../src/components/edit/model';
import { keepCleaned } from '../src/components/edit/cleaned';
import { cleanedCut } from '../src/fixtures/cleaned';

let n = 0;
const ok = (what: string, f: () => void) => { f(); n++; console.log(`ok · ${what}`); };
const where = (tl: Timeline, id: string): { t: string; c: TimelineClip } | undefined => { for (const t of tl.tracks) { const c = t.clips.find((x) => x.id === id); if (c) return { t: t.id, c }; } return undefined; };
const fr = (tl: Timeline, id: string) => Math.round(where(tl, id)!.c.at * tl.fps);
/** An edit as the page lands it: the cleaned clips follow their originals. */
const land = (before: Timeline, e: { tl: Timeline } | undefined): Timeline => { assert.ok(e, 'the edit was refused'); return keepCleaned(before, e.tl).tl; };
const film = filmTargetOf('x', '/tmp/hh-move-over-x', '/tmp/hh-move-over-x');

// ---- the cleaned sample: shot 2 (s4-2, its sound s4-2a muted on A1, its clean s4-2a-clean on A4) dragged 10 frames on,
// over shot 3
const t0 = cleanedCut();
const t1 = land(t0, moveClip(t0, { trackId: 'V1', clipId: 's4-2' }, 10, false));
const pic = where(t1, 's4-2')!, snd = where(t1, 's4-2a')!, cln = where(t1, 's4-2a-clean')!;

ok('the moved shot is over its neighbour: its picture on a picture track above V1, its sound beside A1', () => {
  assert.notEqual(pic.t, 'V1');
  assert.notEqual(snd.t, 'A1');
  assert.equal(fr(t1, 's4-2'), 10);
  assert.equal(fr(t1, 's4-2a'), 10);
});
ok('its picture and its sound share one link', () => {
  assert.ok(pic.c.link, 'the picture has a link');
  assert.equal(pic.c.link, snd.c.link);
  assert.deepEqual(partnerOf(t1, { trackId: pic.t, clipId: 's4-2' }), { trackId: snd.t, clipId: 's4-2a' });
});
ok('its cleaned clip is still over its sound, on a cleaned track of the sound\'s new track', () => {
  assert.equal(fr(t1, 's4-2a-clean'), 10);
  assert.equal(t1.tracks.find((x) => x.id === cln.t)?.cleanedFrom, snd.t);
});
ok('the server takes the moved cut', () => { validateTimeline(t1, film); });

ok('the moved shot deleted (only its picture selected, as the page selects it): its sound and its clean go too', () => {
  const t2 = land(t1, deleteClips(t1, [{ trackId: pic.t, clipId: 's4-2' }], true));
  assert.equal(where(t2, 's4-2'), undefined);
  assert.equal(where(t2, 's4-2a'), undefined, 'its sound is still in the cut');
  assert.equal(where(t2, 's4-2a-clean'), undefined, 'its cleaned voice is still in the cut');
  // the neighbour stays where it was
  assert.equal(fr(t2, 's4-3'), fr(t1, 's4-3'));
});
ok('the moved shot nudged a frame on (only its picture selected): picture, sound and clean all at frame 11', () => {
  const t3 = land(t1, moveClips(t1, [{ trackId: pic.t, clipId: 's4-2' }], 1));
  assert.equal(fr(t3, 's4-2'), 11);
  assert.equal(fr(t3, 's4-2a'), 11, 'the sound stayed behind');
  assert.equal(fr(t3, 's4-2a-clean'), 11, 'the clean stayed behind');
});
ok('the moved sound nudged back a frame (only the sound selected): the picture and the clean go with it', () => {
  const t3 = land(t1, moveClips(t1, [{ trackId: snd.t, clipId: 's4-2a' }], -1));
  assert.equal(fr(t3, 's4-2'), 9);
  assert.equal(fr(t3, 's4-2a-clean'), 9);
});
ok('dragged back 10 frames: picture, sound and clean all back at frame 0, and the server takes it', () => {
  const t4 = land(t1, moveClip(t1, { trackId: pic.t, clipId: 's4-2' }, -10, false));
  assert.equal(fr(t4, 's4-2'), 0);
  assert.equal(fr(t4, 's4-2a'), 0);
  assert.equal(fr(t4, 's4-2a-clean'), 0);
  validateTimeline(t4, film);
});

// ---- a plain cut (no clean): two shots and their sounds; the first dragged over the second
const shot = (id: string, at: number): TimelineClip => ({ id, src: `assets/films/x/${id.replace(/a$/, '')}.mp4`, in: 0, out: 2, at });
const p0: Timeline = {
  version: 'v1', fps: 24, width: 1080, height: 1920, at: '2026-11-29T00:00:00Z', markers: [],
  tracks: [
    { id: 'V1', kind: 'video', name: 'Picture', clips: [shot('c1', 0), shot('c2', 2)] },
    { id: 'A1', kind: 'audio', name: 'Dialogue', clips: [shot('c1a', 0), shot('c2a', 2)] },
  ],
};
const p1 = land(p0, moveClip(p0, { trackId: 'V1', clipId: 'c1' }, 12, false));
ok('a plain cut: the moved shot and its sound share a link; deleting the shot takes its sound', () => {
  const a = where(p1, 'c1')!, b = where(p1, 'c1a')!;
  assert.notEqual(a.t, 'V1');
  assert.ok(a.c.link && a.c.link === b.c.link);
  const p2 = land(p1, deleteClips(p1, [{ trackId: a.t, clipId: 'c1' }], true));
  assert.equal(where(p2, 'c1a'), undefined);
  assert.equal(fr(p2, 'c2'), 48);
});
ok('a move that stays clear of its neighbour adds no link', () => {
  const q = land(p0, moveClip(p0, { trackId: 'V1', clipId: 'c2' }, 5, false));
  assert.equal(where(q, 'c2')!.t, 'V1');
  assert.equal(where(q, 'c2')!.c.link, undefined);
});
ok('a shot already kept by a link keeps the same link when moved over its neighbour', () => {
  const l0: Timeline = JSON.parse(JSON.stringify(p0));
  l0.tracks[0].clips[0].link = 'lx'; l0.tracks[1].clips[0].link = 'lx';
  const l1 = land(l0, moveClip(l0, { trackId: 'V1', clipId: 'c1' }, 12, false));
  assert.equal(where(l1, 'c1')!.c.link, 'lx');
  assert.equal(where(l1, 'c1a')!.c.link, 'lx');
});
ok('an unlinked shot moved over its neighbour stays unlinked: its sound is not taken along and gets no link', () => {
  const u0: Timeline = JSON.parse(JSON.stringify(p0));
  u0.tracks[0].clips[0].unlinked = true; u0.tracks[1].clips[0].unlinked = true;
  const u1 = land(u0, moveClip(u0, { trackId: 'V1', clipId: 'c1' }, 12, false));
  assert.equal(where(u1, 'c1')!.c.link, undefined);
  assert.equal(where(u1, 'c1a')!.t, 'A1');
  assert.equal(fr(u1, 'c1a'), 0);
});

console.log(`\n${n} checks passed`);
