// npx tsx scripts/release-group-test.ts
// Delivered means the release is finished: a film with a delivered final goes back up to In progress until the stages
// of releasing it are done.
// Six films in a made-up repo and a made-up final-cuts root, read by the real registry:
//   releasing    FINAL files in final cuts (a delivered final), a release file with 2 platforms, none posted, and an
//                unsent LinkedIn (not counted)
//                → in progress, at Release, "Release · 0 of 2 posted"
//   allposted    the same, both platforms posted, the LinkedIn never sent → delivered
//   ticked       one of two posted, publishing ticked done in What's next (harness/left.json) → delivered
//   norecord     delivered, no release file (a film from before the Release pages) → delivered, as before
//   noplatforms  delivered, a release file with a final and no platforms → delivered, as before
//   notyet       a release file with platforms, nothing in final cuts → in progress, not "releasing"
// Then the final-cuts root stops answering: the kept reading holds every film in its group. And the board: its
// Release step is done only when the sidebar says Delivered. Then the sidebar following a change without a reload (29
// Nov 2026): the kept registry reads a film's release again after a tick or a post (refreshReleasing) and tells the
// change (server/films/groups.ts); a rebuild tells one it finds itself. Nothing outside the temp folder is read or written.
import assert from 'node:assert/strict';
import { mkdtempSync, mkdirSync, renameSync, writeFileSync } from 'node:fs';
import os from 'node:os';
import path from 'node:path';

const root = mkdtempSync(path.join(os.tmpdir(), 'hh-relgroup-'));
const repo = path.join(root, 'repo');
const finals = path.join(root, 'final cuts');
process.env.HARNESS_PUBLISHED_LINKS = path.join(root, 'Published links.md');
process.env.HARNESS_NO_CUT_WATCH = '1';
process.env.HARNESS_DIR = path.join(root, 'harness');
// the kept registry (getRegistry) reads the made-up repo and final cuts, never the real ones
process.env.HARNESS_FILM_REPO = repo;
process.env.HARNESS_OTHER_REPOS = '';
process.env.HARNESS_FINAL_CUTS = finals;
process.env.HARNESS_DRIVE_ROOT = root;
process.chdir(root);

const put = (p: string, body = 'x') => { mkdirSync(path.dirname(p), { recursive: true }); writeFileSync(p, body); };
const film = (slug: string) => path.join(repo, 'assets', 'films', slug);
const plat = (kind: string, posted: boolean) => ({ id: kind, kind, name: kind, send: posted ? { posted: { at: '2026-11-29T10:00:00Z', link: 'https://example.com/p' } } : {} });
const release = (platforms: object[], final = true) => JSON.stringify({ ...(final ? { final: { path: 'cut/renders/v3-master.mp4', version: 'v3' } } : {}), platforms });

const FILMS: [slug: string, title: string, started: string][] = [
  ['releasing', 'Releasing Film', '2026-11-20'], ['allposted', 'All Posted', '2026-11-10'], ['ticked', 'Ticked Done', '2026-11-11'],
  ['norecord', 'No Record', '2026-10-01'], ['noplatforms', 'No Platforms', '2026-10-02'], ['notyet', 'Not Yet', '2026-11-25'],
];
for (const [slug, title, started] of FILMS) {
  put(path.join(film(slug), 'brief.md'), `# ${title}\n\nStarted: ${started}\n`);
  if (slug !== 'notyet') put(path.join(finals, `2026-11-28 ${title}`, 'Social kit', `${title} - FINAL captioned.mp4`));
}
// youtube-shorts and tiktok: platforms with one post each
// and each with an unsent LinkedIn, which is not counted (LinkedIn is no longer a place to post)
put(path.join(film('releasing'), 'social', 'release.json'), release([plat('youtube-shorts', false), plat('tiktok', false), plat('linkedin', false)]));
put(path.join(film('allposted'), 'social', 'release.json'), release([plat('youtube-shorts', true), plat('tiktok', true), plat('linkedin', false)]));
put(path.join(film('ticked'), 'social', 'release.json'), release([plat('youtube-shorts', true), plat('tiktok', false)]));
put(path.join(film('ticked'), 'harness', 'left.json'), JSON.stringify({ ticks: { posted: { at: '2026-11-29T11:00:00Z', cut: 'v3' } } }));
put(path.join(film('noplatforms'), 'social', 'release.json'), release([]));
put(path.join(film('notyet'), 'social', 'release.json'), release([plat('youtube-shorts', false)]));
put(path.join(repo, 'films.txt'), FILMS.map((f) => f[0]).join('\n') + '\n');
put(process.env.HARNESS_PUBLISHED_LINKS, '# Published links\n');

async function main() {
  const { buildRegistry } = await import('../src/server/films/registry');
  const { releaseFinished } = await import('../src/server/types');
  const { listSubtitle } = await import('../src/components/lib/derive');
  const { flowOf, releaseWords } = await import('../src/components/lib/flow');
  const { castSampleState } = await import('../src/fixtures/cast');
  const { publishingDone } = await import('../src/components/edit/left');

  const cfg = { filmRepo: repo, otherRepos: [], finalCuts: [finals], harnessDir: path.join(root, 'harness'), driveRoot: root, port: 0 } as never;
  const read = async () => {
    const reg = await buildRegistry(cfg);
    return { reg, by: Object.fromEntries(reg.films.map((f) => [f.slug, f])) };
  };
  const { reg, by } = await read();
  const group = (s: string) => (releaseFinished(by[s]) ? 'Delivered' : 'In progress');
  for (const [s] of FILMS) console.log(`${s.padEnd(12)} ${group(s).padEnd(11)} status ${by[s].status} · stage ${by[s].stage} · releasing ${JSON.stringify(by[s].releasing ?? null)} · "${listSubtitle(by[s])}"`);

  // a delivered final with the release under way: in progress, at Release, with the Release page's words
  assert.equal(by.releasing.status, 'delivered', 'its final went out: the "has a delivered final" meaning stays');
  assert.deepEqual(by.releasing.releasing, { platforms: 2, posted: 0 }, 'the unsent LinkedIn is not counted');
  assert.equal(group('releasing'), 'In progress');
  assert.equal(by.releasing.stage, 12);
  assert.equal(listSubtitle(by.releasing), 'Release · 0 of 2 posted');
  assert.equal(releaseWords(by.releasing), '0 of 2 posted');
  // the release finished: delivered
  assert.equal(group('allposted'), 'Delivered', 'posted on every platform (the unsent LinkedIn not one of them)');
  assert.equal(by.allposted.releasing, undefined);
  assert.equal(group('ticked'), 'Delivered', 'publishing ticked done in What\'s next');
  // no release record in the app: delivered as before
  assert.equal(group('norecord'), 'Delivered');
  assert.equal(group('noplatforms'), 'Delivered');
  // not delivered: in progress as before, and not "releasing"
  assert.equal(by.notyet.status, 'in-progress');
  assert.equal(by.notyet.releasing, undefined);
  assert.equal(group('notyet'), 'In progress');
  // the registry's order: every film in progress before every delivered one, latest start first within each
  const order = reg.films.map((f) => f.slug);
  assert.deepEqual(order, ['notyet', 'releasing', 'ticked', 'allposted', 'noplatforms', 'norecord'], order.join());
  // the same test as What's next's last step
  assert.equal(publishingDone({ platforms: 2, posted: 2 }, undefined), true);
  assert.equal(publishingDone({ platforms: 2, posted: 1 }, '2026-11-29T11:00:00Z'), true);
  assert.equal(publishingDone({ platforms: 2, posted: 1 }, undefined), false);
  assert.equal(publishingDone({ platforms: 0, posted: 0 }, undefined), false);

  // a missed read of the final-cuts folder: the root does not answer, the kept reading is used, nothing changes group
  const before = Object.fromEntries(FILMS.map(([s]) => [s, group(s)]));
  renameSync(finals, `${finals} away`);
  const missed = await read();
  const after = Object.fromEntries(FILMS.map(([s]) => [s, releaseFinished(missed.by[s]) ? 'Delivered' : 'In progress']));
  assert.deepEqual(after, before, 'a missed read of the final-cuts folder changes no group');
  assert.deepEqual(missed.by.releasing.releasing, { platforms: 2, posted: 0 });
  assert.ok(missed.reg.warnings.some((w) => /showing the last reading/.test(w)), 'the kept reading was used, with a warning');
  renameSync(`${finals} away`, finals);

  // the board: the Release step is done, and the board reads as a record, only when the sidebar says Delivered
  const base = castSampleState('sample-cast');
  if (!base) throw new Error('no sample-cast state');
  const st = (f: typeof by.releasing, release?: { platforms: number; posted: number }) => {
    const s = JSON.parse(JSON.stringify(base)) as typeof base;
    s.film = { ...s.film, status: f.status, delivered: f.delivered, released: f.released, releasing: f.releasing, stage: f.stage };
    s.post = { cuts: [], masters: [], captions: [], ...(release ? { release: { path: 'social/release.json', final: { path: 'cut/renders/v3-master.mp4', version: 'v3' }, ...release } } : {}) };
    return s;
  };
  const under = flowOf(st(by.releasing, { platforms: 2, posted: 0 }), []);
  assert.equal(under.nodes.release.state, 'running', 'release under way: the step is in work');
  assert.equal(under.nodes.release.short, '0 of 2 posted');
  assert.equal(under.done, false, 'the board does not read "Delivered · every step done"');
  // the state's own release file is newer than the registry's count: the board says what the file says now
  assert.equal(flowOf(st(by.releasing, { platforms: 2, posted: 1 }), []).nodes.release.short, '1 of 2 posted');
  const fin = flowOf(st(by.allposted, { platforms: 2, posted: 2 }), []);
  assert.equal(fin.nodes.release.state, 'done');
  assert.equal(fin.done, true);
  const old = flowOf(st(by.norecord), []);
  assert.equal(old.nodes.release.state, 'done', 'a film from before the Release pages: done as before');
  assert.equal(old.done, true);

  // the sidebar follows a tick without a reload: the first build is only the baseline, nothing told
  const { getRegistry, refreshReleasing } = await import('../src/server/films/registry');
  const { onFilmGroups, filmGroupsNow } = await import('../src/server/films/groups');
  const heard: Record<string, unknown>[] = [];
  const off = onFilmGroups((c) => heard.push(c));
  const keptOf = async (s: string) => (await getRegistry()).films.find((f) => f.slug === s)!;
  assert.equal(releaseFinished(await keptOf('releasing')), false);
  assert.equal(heard.length, 0, 'the first build is the baseline');
  // "Publish on every platform" ticked done: Delivered at once in the kept registry, and told
  const leftOf = path.join(film('releasing'), 'harness', 'left.json');
  put(leftOf, JSON.stringify({ ticks: { posted: { at: '2026-11-29T12:00:00Z', cut: 'v3' } } }));
  assert.equal(await refreshReleasing('releasing'), true);
  assert.equal(releaseFinished(await keptOf('releasing')), true, 'ticked: Delivered without a rebuild');
  assert.deepEqual(heard, [{ releasing: { status: 'delivered', releasing: null } }]);
  assert.equal(await refreshReleasing('releasing'), false, 'read again, unchanged: nothing told');
  assert.equal(heard.length, 1);
  // the tick taken back: back in progress, with its count
  put(leftOf, JSON.stringify({ ticks: {} }));
  assert.equal(await refreshReleasing('releasing'), true);
  assert.deepEqual(heard[1], { releasing: { status: 'delivered', releasing: { platforms: 2, posted: 0 } } });
  assert.equal(releaseFinished(await keptOf('releasing')), false);
  // a platform posted on the Release page: the count follows
  const relOf = path.join(film('releasing'), 'social', 'release.json');
  put(relOf, release([plat('youtube-shorts', true), plat('tiktok', false), plat('linkedin', false)]));
  assert.equal(await refreshReleasing('releasing'), true);
  assert.deepEqual(heard[2], { releasing: { status: 'delivered', releasing: { platforms: 2, posted: 1 } } });
  assert.deepEqual(filmGroupsNow(), { releasing: { status: 'delivered', releasing: { platforms: 2, posted: 1 } } }, 'a page connecting now is given it');
  // a film not delivered has no release under way to read
  assert.equal(await refreshReleasing('notyet'), false);
  // a rebuild finds a change itself (Alma's write to a film no page has open): told too
  put(relOf, release([plat('youtube-shorts', true), plat('tiktok', true), plat('linkedin', false)]));
  await getRegistry(0);
  assert.deepEqual(heard[3], { releasing: { status: 'delivered', releasing: null } });
  assert.equal(heard.length, 4, 'only the film that changed is told');
  off();
  console.log('release-group-test: ok');
}

main().catch((e) => { console.error(e); process.exit(1); });
