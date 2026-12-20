// npx tsx scripts/notesforalma-test.ts
// The phone's notes at a stop (notesForAlma.ts): a note is a marker of the cut for Alma at a whole frame,
// in time order; the waiting ones in timeline order; marked sent once they went (and never offered again); one id for
// one pass; the message Alma reads, word for word; the cut the server's own check takes; and the 480p kept while the cut
// differs from its version only in markers.
import assert from 'node:assert/strict';
import type { Timeline } from '../src/server/types';
import { filmTargetOf, validateTimeline } from '../src/server/edit/timeline';
import { markSent, noteKey, passId, passLabel, passText, pictureEquals, sentNote, waitingNote, waitingNotes, withNote } from '../src/components/edit/notesForAlma';

const base = (): Timeline => ({
  version: 'v12', fps: 24, width: 1080, height: 1920, at: '2026-12-04T00:00:00Z',
  tracks: [{ id: 'V1', kind: 'video', name: 'Picture', clips: [{ id: 's1', src: 'assets/films/x/s1.mp4', in: 0, out: 40, at: 0 }] }],
  markers: [{ at: 2, text: 'hold this beat', by: 'user' }, { at: 10, text: 'To confirm: music', by: 'alma' }],
});
let n = 0;
const t = (name: string, fn: () => void) => { fn(); n++; void name; };
const film = filmTargetOf('x', '/tmp/hh-notesforalma-x', '/tmp/hh-notesforalma-x');
const checks: Promise<void>[] = [];
const valid = (tl: Timeline) => { checks.push(validateTimeline(JSON.parse(JSON.stringify(tl)), film, { files: false }).then((r) => assert.deepEqual(r.problems, [], 'the server takes the cut'))); };

const tl = base();
const frozen = JSON.stringify(tl);

t('a note is a marker by the user for Alma, at a whole frame, after the ones at its time', () => {
  const ms = withNote(tl.markers, 293, 24, '  the cut here\n is a beat late ');
  assert.deepEqual(ms[2], { at: 12.208333, text: 'the cut here is a beat late', by: 'user', forAlma: true });
  assert.deepEqual(ms.map((m) => m.at), [2, 10, 12.208333]);
  const same = withNote(ms, 48, 24, 'second at two seconds');
  assert.deepEqual(same.slice(0, 2).map((m) => m.text), ['hold this beat', 'second at two seconds'], 'after the marker already at 2 s');
  assert.equal(withNote(tl.markers, 48, 24, '   '), tl.markers, 'empty words: nothing');
  assert.equal(JSON.stringify(tl), frozen, 'the cut it was made from is untouched');
  valid({ ...tl, markers: same });
});

t('the waiting notes in timeline order; the desktop\'s markers and bookmarks are not notes for Alma', () => {
  let ms = withNote(tl.markers, 480, 24, 'later');
  ms = withNote(ms, 24, 24, 'earlier');
  ms = [...ms, { at: 5, text: '', by: 'user' }];
  const w = waitingNotes(ms);
  assert.deepEqual(w.map((m) => m.text), ['earlier', 'later']);
  assert.ok(!waitingNote(tl.markers[0]) && !waitingNote(tl.markers[1]));
});

t('sent: the notes of the pass carry the time they went, the rest as they were, nothing waits twice', () => {
  let ms = withNote(withNote(tl.markers, 24, 24, 'one'), 48, 24, 'two');
  const pass = waitingNotes(ms);
  ms = withNote(ms, 72, 24, 'added while it went');
  const out = markSent(ms, new Set(pass.map(noteKey)), '2026-12-04T10:00:00.000Z');
  assert.deepEqual(waitingNotes(out).map((m) => m.text), ['added while it went']);
  assert.equal(out.filter(sentNote).length, 2);
  assert.equal(out.find((m) => m.text === 'one')!.sent, '2026-12-04T10:00:00.000Z');
  assert.equal(out.find((m) => m.text === 'hold this beat'), ms.find((m) => m.text === 'hold this beat'), 'a marker not sent is the same object');
  assert.deepEqual(markSent(out, new Set(pass.map(noteKey)), 'later').filter(sentNote).map((m) => m.sent), ['2026-12-04T10:00:00.000Z', '2026-12-04T10:00:00.000Z'], 'sent once: the time stays');
  valid({ ...tl, markers: out });
});

t('one id for one pass: the same notes the same id (the thread\'s "Not sent" copy is found again), others another', () => {
  const a = waitingNotes(withNote(withNote([], 24, 24, 'one'), 48, 24, 'two'));
  const b = waitingNotes(withNote(withNote([], 48, 24, 'two'), 24, 24, 'one'));
  assert.equal(passId(a), passId(b));
  assert.match(passId(a), /^phone-notes:2-[0-9a-z]+$/);
  assert.notEqual(passId(a), passId(a.slice(0, 1)));
  assert.equal(passLabel(1), 'A note at timecodes');
  assert.equal(passLabel(3), '3 notes at timecodes');
});

t('what Alma reads: each note with its timecode and what is under the playhead there, in timeline order', () => {
  const notes = waitingNotes(withNote(withNote(withNote([], 1490, 24, 'too long'), 293, 24, 'the cut here is a beat late'), 600, 24, 'no picture?'));
  const where = (f: number) => (f === 293 ? 'S2 shot 3 · Short C · take 1' : f === 1490 ? 'S5 shot 1 · FIX call S5 · take 3' : 'no picture there');
  assert.equal(passText(notes, { fps: 24, cut: 'v12', where }), [
    'Notes on cut v12, left on the phone while watching, in timeline order (3):',
    '1. 00:00:12:05 (S2 shot 3 · Short C · take 1): the cut here is a beat late',
    '2. 00:00:25:00 (no picture there): no picture?',
    '3. 00:01:02:02 (S5 shot 1 · FIX call S5 · take 3): too long',
    'Each is the user\'s own note about that moment. They are markers on the cut ("forAlma": true, "sent" now set); answer them together.',
  ].join('\n'));
  assert.equal(passText(notes.slice(0, 1), { fps: 24, cut: 'working (cut/working.json)', where: () => undefined }), [
    'A note on cut working (cut/working.json), left on the phone while watching:',
    '1. 00:00:12:05: the cut here is a beat late',
    'It is the user\'s own note about that moment. It is a marker on the cut ("forAlma": true, "sent" now set).',
  ].join('\n'));
});

t('the phone keeps its 480p while the cut differs from its version only in markers', () => {
  const now = { ...tl, version: 'w7', markers: withNote(tl.markers, 24, 24, 'a note') };
  assert.equal(pictureEquals({ equals: 'v12' }), 'v12');
  assert.equal(pictureEquals({ ref: 'v12', refTimeline: tl, current: now }), 'v12');
  const trimmed = { ...now, tracks: [{ ...now.tracks[0], clips: [{ ...now.tracks[0].clips[0], out: 39 }] }] };
  assert.equal(pictureEquals({ ref: 'v12', refTimeline: tl, current: trimmed }), undefined, 'a real edit: no file of this cut');
  assert.equal(pictureEquals({ ref: 'v11', refTimeline: tl, current: now }), undefined, 'the timeline known is of another version');
  assert.equal(pictureEquals({ ref: 'v12', current: now }), undefined, 'not read yet');
});

void Promise.all(checks).then(() => console.log(`notesforalma: ${n} checks passed`), (e) => { console.error(e); process.exit(1); });
