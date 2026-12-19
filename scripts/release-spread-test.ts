// npx tsx scripts/release-spread-test.ts
// The user's first title and text, set on the other platforms (spread.ts): which fields hold each role, the first
// spread, an option with the same words selected and not added, a platform the user chose on left alone, a locked one
// left alone, a second choice elsewhere spreading nothing, the platforms still holding the spread following the first
// platform, the text going everywhere as chosen. Pure: nothing on disk. Threads like X (no title, the text in its post,
// the reply never); an unsent LinkedIn left out of it and untouched in the file. Each operation runs as the app runs it (ops.ts applyOpKeeping: on the file as shown, the
// left-out platforms put back for the write).
import assert from 'node:assert/strict';
import { shownRelease, validateRelease, type Field, type ReleaseFile } from '../src/components/release/file';
import { applyOpKeeping, type OpResult, type ReleaseOp } from '../src/components/release/ops';
import { roleFields, spreadLine, tagsFor } from '../src/components/release/spread';
import { radiosRelease, RADIO_COMMENT, THREADS_REPLY, TODAY_NOW, todayRelease } from '../src/fixtures/release';

let n = 0;
const ok = (c: unknown, what: string) => { n++; assert.ok(c, what); };
const eq = <T>(a: T, b: T, what: string) => { n++; assert.deepEqual(a, b, what); };
const now = new Date(TODAY_NOW);
/** The file the last operation wrote (with the left-out platforms back in it). */
let disk: ReleaseFile | undefined;
const run = (f: ReleaseFile, op: ReleaseOp): Extract<OpResult, { ok: true }> => {
  n++;
  const k = applyOpKeeping(f, op, now);
  if (!k.ok) assert.fail(`refused "${k.refused}"`);
  assert.deepEqual(validateRelease(k.result.file).problems, [], `${JSON.stringify(op)}: the result checks out`);
  assert.deepEqual(validateRelease(k.disk).problems, [], `${JSON.stringify(op)}: the file written checks out`);
  disk = k.disk;
  return k.result;
};
const pf = (f: ReleaseFile, id: string) => f.platforms.find((p) => p.id === id)!;
const fld = (f: ReleaseFile, pid: string, id: string): Field => pf(f, pid).fields.find((x) => x.id === id)!;
const roles = (f: ReleaseFile, role: 'title' | 'text' | 'tags') => Object.fromEntries(f.platforms.map((p) => [p.id, roleFields(p, role).map((x) => x.id)]));

// ---- which fields hold each role
const today = todayRelease();
eq(roles(shownRelease(today), 'title'), { reddit: ['title'], 'youtube-shorts': ['title'], tiktok: ['first'], 'instagram-reels': ['first'], x: [] }, 'the title: Reddit and YouTube\'s Title, TikTok\'s and Instagram\'s first line, none on X; the unsent LinkedIn is not there');
eq(roles(shownRelease(today), 'text'), { reddit: ['comment'], 'youtube-shorts': ['line1', 'credits', 'tools'], tiktok: ['credit'], 'instagram-reels': ['credit'], x: ['text'] }, 'the text: Reddit\'s first comment, YouTube\'s description (not its tags), the rest of the caption, X\'s post');
const th = radiosRelease().platforms.find((p) => p.id === 'threads')!;
eq([roleFields(th, 'title').map((x) => x.id), roleFields(th, 'text').map((x) => x.id)], [[], ['text']], 'Threads as X: no title, the text is its post, never the reply');

// ---- the first title spreads
const rdB = fld(today, 'reddit', 'title').candidates[1];
const a = run(today, { op: 'pick', platform: 'reddit', field: 'title', candidate: 'b' });
for (const id of ['youtube-shorts', 'tiktok', 'instagram-reels']) {
  const f = id === 'youtube-shorts' ? fld(a.file, id, 'title') : fld(a.file, id, 'first');
  eq([f.text, f.pick, f.own, f.spread], [rdB.text, 'from-reddit', undefined, { from: 'reddit', added: true }], `${id} holds Reddit's title, selected`);
  const c = f.candidates.find((k) => k.id === 'from-reddit')!;
  eq([c.text, c.does, c.edited], [rdB.text, 'your title on Reddit', true], `${id}: one option added, the user's words, from Reddit`);
}
eq(fld(a.file, 'x', 'text').text, '', 'X has no title: untouched');
ok(!a.file.platforms.some((p) => p.id === 'linkedin'), 'the unsent LinkedIn is not in the file the page gets');
eq(disk!.platforms.find((p) => p.id === 'linkedin'), today.platforms.find((p) => p.id === 'linkedin'), 'and is in the file written, untouched');
eq(a.spread?.[0].to.map((x) => x.id), ['youtube-shorts', 'tiktok', 'instagram-reels'], 'the answer names each');
ok(a.said.endsWith('Also set on YouTube Shorts, TikTok and Instagram Reels.'), `the quiet line: ${a.said}`);
eq(fld(a.file, 'reddit', 'comment').text, '', 'a title spreads only the title');

// an option with the very same words is selected, not added again
const same = todayRelease();
fld(same, 'youtube-shorts', 'title').candidates[2].text = rdB.text;
const s1 = run(same, { op: 'pick', platform: 'reddit', field: 'title', candidate: 'b' });
const yt = fld(s1.file, 'youtube-shorts', 'title');
eq([yt.pick, yt.candidates.length, yt.spread], ['c', 3, { from: 'reddit' }], 'YouTube\'s own option c with the same words is selected');

// a platform the user already chose on is left
const chosen = todayRelease();
Object.assign(fld(chosen, 'youtube-shorts', 'title'), { text: 'My own YouTube title', own: true });
const c1 = run(chosen, { op: 'pick', platform: 'reddit', field: 'title', candidate: 'b' });
eq([fld(c1.file, 'youtube-shorts', 'title').text, fld(c1.file, 'youtube-shorts', 'title').spread], ['My own YouTube title', undefined], 'YouTube keeps the title the user wrote there');
eq(c1.spread?.[0].to.map((x) => x.id), ['tiktok', 'instagram-reels'], 'the others with no choice take it');

// a locked one is left
const locked = todayRelease();
pf(locked, 'youtube-shorts').send = { asked: { at: '2026-11-14T16:30:00.000Z', when: 'now', text: { title: '' } } };
const l1 = run(locked, { op: 'pick', platform: 'reddit', field: 'title', candidate: 'b' });
eq([fld(l1.file, 'youtube-shorts', 'title').text, l1.spread?.[0].to.map((x) => x.id)], ['', ['tiktok', 'instagram-reels']], 'YouTube is waiting for its go: left as it is');

// a second choice elsewhere spreads nothing
const b = run(a.file, { op: 'pick', platform: 'youtube-shorts', field: 'title', candidate: 'a' });
eq(b.spread, undefined, 'a change on YouTube spreads nothing');
eq([fld(b.file, 'reddit', 'title').text, fld(b.file, 'tiktok', 'first').text], [rdB.text, rdB.text], 'Reddit and TikTok keep theirs');
eq(fld(b.file, 'youtube-shorts', 'title').spread, undefined, 'YouTube\'s title is its own now');

// the platforms still holding it follow the first platform; YouTube, changed, does not
const c = run(b.file, { op: 'pick', platform: 'reddit', field: 'title', candidate: 'c' });
const rdC = fld(today, 'reddit', 'title').candidates[2].text;
eq([fld(c.file, 'tiktok', 'first').text, fld(c.file, 'instagram-reels', 'first').text, fld(c.file, 'youtube-shorts', 'title').pick], [rdC, rdC, 'a'], 'TikTok and Instagram follow; YouTube keeps its pick');
eq(fld(c.file, 'tiktok', 'first').candidates.filter((k) => k.edited).map((k) => k.text), [rdC], 'the option added before is replaced, not piled up');
ok(c.said.endsWith('Also changed on TikTok and Instagram Reels.'), c.said);
// typing on Reddit, saved after each pause: the holders follow to the last words
let t = run(today, { op: 'setText', platform: 'reddit', field: 'title', text: 'The' }).file;
t = run(t, { op: 'setText', platform: 'reddit', field: 'title', text: 'The keeper rows out' }).file;
eq([fld(t, 'youtube-shorts', 'title').text, fld(t, 'youtube-shorts', 'title').candidates.filter((k) => k.edited).length], ['The keeper rows out', 1], 'the typing\'s last words, one option');
// an edit on TikTok makes it TikTok's own (and Instagram's, which shares it)
const e = run(a.file, { op: 'setText', platform: 'tiktok', field: 'first', text: `${rdB.text}!` });
const e2 = run(e.file, { op: 'pick', platform: 'reddit', field: 'title', candidate: 'a' });
eq([fld(e2.file, 'tiktok', 'first').text, fld(e2.file, 'instagram-reels', 'first').text], [`${rdB.text}!`, `${rdB.text}!`], 'an edited platform is not overwritten');

// ---- the text
const radios = radiosRelease();
const r = run(radios, { op: 'pick', platform: 'reddit', field: 'comment', candidate: 'a' });
for (const [pid, fid] of [['tiktok', 'credit'], ['instagram-reels', 'credit'], ['threads', 'text'], ['x', 'text']]) {
  const f = fld(r.file, pid, fid);
  eq([f.text, f.candidates.find((k) => k.id === f.pick)?.does], [RADIO_COMMENT, 'your first comment on Reddit'], `${pid}: the comment as chosen`);
}
eq(fld(r.file, 'youtube-shorts', 'line1').pick, 'a', 'YouTube\'s description, already picked, is left');
eq(fld(r.file, 'tiktok', 'first').text, '', 'a text spreads only the text');
ok(r.said.endsWith('Also set on TikTok, Instagram Reels, Threads and X.'), r.said);
eq([fld(r.file, 'threads', 'reply').text, fld(r.file, 'threads', 'reply').spread], [THREADS_REPLY, undefined], 'Threads\' reply: never spread');
eq(disk!.platforms.find((p) => p.id === 'linkedin'), radios.platforms.find((p) => p.id === 'linkedin'), 'the unsent LinkedIn: not a target, its text on disk as it was');
// a Threads text over its 500 is spread whole (the page marks it red)
const longR = radiosRelease();
fld(longR, 'reddit', 'comment').candidates[2].text = 'x '.repeat(400).trim();
eq(fld(run(longR, { op: 'pick', platform: 'reddit', field: 'comment', candidate: 'c' }).file, 'threads', 'text').text.length, 799, 'no limit applied: Threads takes all 799 characters');
// a title chosen on Reddit: Threads, with no title, is left
eq(fld(run(radiosRelease(), { op: 'pick', platform: 'reddit', field: 'title', candidate: 'b' }).file, 'threads', 'text').text, '', 'a title never reaches Threads');
// from X into Reddit, as chosen; into YouTube's description of three fields, written whole
const fromX = todayRelease();
delete fld(fromX, 'youtube-shorts', 'line1').pick;
const x = run(fromX, { op: 'pick', platform: 'x', field: 'text', candidate: 'a' });
const xa = fld(today, 'x', 'text').candidates[0].text;
eq(fld(x.file, 'reddit', 'comment').text, xa, 'Reddit gets X\'s text as chosen');
eq(['line1', 'credits', 'tools'].map((id) => [fld(x.file, 'youtube-shorts', id).text, !!fld(x.file, 'youtube-shorts', id).own]), [[xa, false], ['', true], ['', true]], 'YouTube\'s description: the first field holds it, the others emptied as the user\'s');

// a box written whole spreads only when its fields are the role's: TikTok's caption (first line and the rest) does not
const box = run(todayRelease(), { op: 'setPartText', platform: 'tiktok', part: 'caption', text: 'All of it in one.' });
eq(box.spread, undefined, 'TikTok\'s whole caption spreads nothing');
const one = run(todayRelease(), { op: 'setPartText', platform: 'x', part: 'text', text: 'One post.' });
eq(one.spread?.[0].role, 'text', 'X\'s post, a box of one field, does');

// ---- the tags: copied like the title and the text, at most 5, in each platform's own form
eq(roles(shownRelease(today), 'tags'), { reddit: [], 'youtube-shorts': ['tags'], tiktok: ['tags'], 'instagram-reels': ['tags'], x: [] }, 'the tags: YouTube\'s Tags, the tags in TikTok\'s and Instagram\'s caption, none on Reddit or X');
const g1 = run(todayRelease(), { op: 'pick', platform: 'youtube-shorts', field: 'tags', candidate: 'a' });
for (const id of ['tiktok', 'instagram-reels']) {
  const f = fld(g1.file, id, 'tags');
  eq([f.text, f.pick, f.own, f.spread, f.tags], ['#lighthouse #keeper #letter #bottle #sea', 'from-youtube-shorts', undefined, { from: 'youtube-shorts', added: true }, true], `${id}: YouTube's first 5 of 9 tags, as hashtags, selected`);
  eq(f.candidates.find((k) => k.id === f.pick)!.does, 'your tags on YouTube Shorts, the first 5', `${id}: the added option says where from`);
}
eq([g1.spread?.[0].role, g1.spread?.[0].to.map((x) => x.id)], ['tags', ['tiktok', 'instagram-reels']], 'the answer names the tags and each platform');
ok(g1.said.endsWith('Also set on TikTok and Instagram Reels. The first 5 of your 9 tags.'), g1.said);
eq([fld(g1.file, 'tiktok', 'first').text, fld(g1.file, 'x', 'text').text], ['', ''], 'tags spread only the tags');
// from TikTok's hashtags into YouTube's list: no "#", commas, the first 5 of 6
const g2 = run(todayRelease(), { op: 'pick', platform: 'tiktok', field: 'tags', candidate: 'b' });
eq([fld(g2.file, 'youtube-shorts', 'tags').text, g2.spread?.[0].to.map((x) => x.id)], ['aifilm, drama, lighthouse, sea, shortfilm', ['youtube-shorts']], 'YouTube takes TikTok\'s first 5, in its own form; Instagram shares TikTok\'s field and has them already');
// 5 or fewer go whole, with no words about a cut
const few = todayRelease();
fld(few, 'youtube-shorts', 'tags').candidates[0].text = 'lighthouse, comedy';
const g3 = run(few, { op: 'pick', platform: 'youtube-shorts', field: 'tags', candidate: 'a' });
eq([fld(g3.file, 'tiktok', 'tags').text, g3.said.endsWith('Also set on TikTok and Instagram Reels.')], ['#lighthouse #comedy', true], 'two tags go as two');
// never over tags the user picked or wrote there
const mineT = todayRelease();
for (const id of ['tiktok', 'instagram-reels']) Object.assign(fld(mineT, id, 'tags'), { text: '#mine', own: true });
const g4 = run(mineT, { op: 'pick', platform: 'youtube-shorts', field: 'tags', candidate: 'a' });
eq([fld(g4.file, 'tiktok', 'tags').text, fld(g4.file, 'instagram-reels', 'tags').text, g4.spread], ['#mine', '#mine', undefined], 'TikTok\'s and Instagram\'s own tags are kept; nothing spreads');
// a locked platform is skipped (TikTok and Instagram not sharing here, so each goes on its own)
const lockT = todayRelease();
for (const id of ['tiktok', 'instagram-reels']) for (const f of pf(lockT, id).fields) delete f.sharedWith;
pf(lockT, 'instagram-reels').send = { asked: { at: '2026-11-14T16:30:00.000Z', when: 'now', text: { tags: '' } } };
const g5 = run(lockT, { op: 'pick', platform: 'youtube-shorts', field: 'tags', candidate: 'a' });
eq([fld(g5.file, 'instagram-reels', 'tags').text, fld(g5.file, 'tiktok', 'tags').text, g5.spread?.[0].to.map((x) => x.id)], ['', '#lighthouse #keeper #letter #bottle #sea', ['tiktok']], 'Instagram, waiting for its go, is left; TikTok takes them');
// a second choice elsewhere spreads nothing
const g6 = run(g1.file, { op: 'pick', platform: 'tiktok', field: 'tags', candidate: 'a' });
eq([g6.spread, fld(g6.file, 'youtube-shorts', 'tags').text], [undefined, fld(today, 'youtube-shorts', 'tags').candidates[0].text], 'a change on TikTok spreads nothing; YouTube keeps its 9');
// a later choice on YouTube: the untouched holders follow; written in the Tags box (setText tags) as the page does
const g7 = run(g1.file, { op: 'setText', platform: 'youtube-shorts', field: 'tags', text: 'lighthouse, storm', tags: true });
eq([fld(g7.file, 'tiktok', 'tags').text, g7.spread?.[0].follow], ['#lighthouse #storm', true], 'TikTok and Instagram follow YouTube\'s typing');
const g8 = run(g6.file, { op: 'setText', platform: 'youtube-shorts', field: 'tags', text: 'lighthouse, storm', tags: true });
eq([g8.spread, fld(g8.file, 'tiktok', 'tags').pick], [undefined, 'a'], 'once picked on TikTok, YouTube\'s typing reaches it no more');
// a title or text choice spreads no tags
const g9 = run(todayRelease(), { op: 'pick', platform: 'reddit', field: 'title', candidate: 'b' });
eq(fld(g9.file, 'tiktok', 'tags').text, '', 'a title does not bring tags');
// the form and the cap: the same tag twice goes once; a platform that takes fewer gets fewer
const tt = pf(todayRelease(), 'tiktok');
eq(tagsFor(['ai film', 'aifilm', 'Comedy', 'comedy', 'a.b'], tt), { text: '#aifilm #Comedy #ab', n: 3, of: 3 }, 'one word each, as hashtagsIn reads one; no twin');
eq(tagsFor(['a', 'b', 'c', 'd'], tt, 2), { text: '#a #b', n: 2, of: 4 }, 'a cap of 2 takes 2');
eq(tagsFor(['#a', 'b c'], pf(todayRelease(), 'youtube-shorts')), { text: 'a, b c', n: 2, of: 2 }, 'YouTube: no "#", spaces kept, commas');
// a stopgap note with a "set" button on TikTok's tags (as one film's Alma wrote) still answers, and spreads nothing
const noteT = todayRelease();
for (const id of ['tiktok', 'instagram-reels']) for (const f of pf(noteT, id).fields) delete f.sharedWith;
fld(noteT, 'tiktok', 'tags').notes = [{ id: 'stopgap', at: '2026-11-14T16:00:00.000Z', text: 'TikTok has no tags yet. Set YouTube\'s here?', actions: [{ id: 'set', label: 'Set', effect: [{ kind: 'set', field: 'tags', platforms: ['tiktok'], text: '#lighthouse #comedy' }] }] }];
const g10 = run(noteT, { op: 'answer', platform: 'tiktok', field: 'tags', note: 'stopgap', action: 'set' });
eq([fld(g10.file, 'tiktok', 'tags').text, g10.spread, fld(g10.file, 'youtube-shorts', 'tags').text], ['#lighthouse #comedy', undefined, ''], 'the note\'s button sets TikTok\'s tags; nothing else moves');
const g11 = run(g10.file, { op: 'pick', platform: 'youtube-shorts', field: 'tags', candidate: 'a' });
eq([fld(g11.file, 'tiktok', 'tags').text, g11.spread?.[0].to.map((x) => x.id)], ['#lighthouse #comedy', ['instagram-reels']], 'after the note, TikTok keeps what it set; Instagram, with none, takes YouTube\'s');

console.log(`release-spread-test: ${n} checks passed`);
