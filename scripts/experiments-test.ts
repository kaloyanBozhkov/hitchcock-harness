// npm run experiments:test
// The Experiments pages' reading code (src/server/experiments.ts), on sample folders built in a temp folder and deleted
// after: the list newest first, a broken or title-less experiment.json as a quiet row, a missing folder as an empty list
// with a note, the costs added up, which named files are there, and the file route's path checks (no `..`, no absolute
// path, no link leading out of the experiment's folder, no linked experiment folder). One line per check; exits
// non-zero on the first failure. Never touches a real film or the drive.
// Cards tied to an experiment: read by the feed's parser with their files in the experiment's folder, a
// bad experiment name ignored with a warning, listed for their experiment only and only while they wait, counted on the
// list, and their files served through the experiment's own path checks.
import { mkdirSync, mkdtempSync, rmSync, symlinkSync, writeFileSync } from 'node:fs';
import os from 'node:os';
import path from 'node:path';
import { asksOfExperiment, byNewest, experimentMediaPath, experimentsRoot, listExperiments, parseExperiment, parseExperimentMediaPath, readExperiment, resolveExperimentFile, totalCost, validId } from '../src/server/experiments';
import { withWaiting } from '../src/server/experimentAsks';
import { cardsOf } from '../src/server/films/read/feed';
import type { FeedCard } from '../src/server/types';

const tmp = mkdtempSync(path.join(os.tmpdir(), 'experiments-test-'));
const root = path.join(tmp, 'experiments');
let checks = 0;
function check(what: string, ok: boolean, got: unknown): void {
  checks++;
  console.log(`${ok ? 'ok' : 'FAIL'} · ${what} · ${typeof got === 'string' ? got : JSON.stringify(got)}`);
  if (!ok) throw new Error(`failed: ${what}`);
}
const put = (rel: string, body: string | object): void => {
  const p = path.join(root, rel);
  mkdirSync(path.dirname(p), { recursive: true });
  writeFileSync(p, typeof body === 'string' ? body : JSON.stringify(body));
};
async function refused(id: string, rel: string | null): Promise<number | undefined> {
  try { await resolveExperimentFile(id, rel, root); return undefined; } catch (e) { return (e as { status?: number }).status; }
}

async function main(): Promise<void> {
  // the root: HARNESS_EXPERIMENTS_DIR, else beside the films folder
  const before = process.env.HARNESS_EXPERIMENTS_DIR;
  delete process.env.HARNESS_EXPERIMENTS_DIR;
  process.env.HARNESS_FILM_REPO = '/x/film-repo';
  check('the root sits beside the films folder', experimentsRoot() === '/x/film-repo/assets/experiments', experimentsRoot());
  process.env.HARNESS_EXPERIMENTS_DIR = root;
  check('HARNESS_EXPERIMENTS_DIR wins', experimentsRoot() === root, experimentsRoot());
  if (before === undefined) delete process.env.HARNESS_EXPERIMENTS_DIR; else process.env.HARNESS_EXPERIMENTS_DIR = before;

  // missing folder: empty list with a note, at once
  const t0 = Date.now();
  const none = await listExperiments(root);
  check('a missing folder gives an empty list with a note', none.items.length === 0 && none.note === 'No experiments yet.' && none.root === root, none);
  check('… without waiting', Date.now() - t0 < 1000, `${Date.now() - t0} ms`);

  put('2026-12-06-a/experiment.json', { title: 'A', date: '2026-12-06', status: 'done', original: 'o.mp4', winner: 'b',
    variants: [{ key: 'a', name: 'Box', result: 'a.mp4', cost: '15 credits', sent: [{ kind: 'image', file: 'pic.png' }, { kind: 'text', text: 'hi' }, { kind: 'video' }] },
      { key: 'b', name: 'Stand-in', result: 'missing.mp4', cost: '30 credits' }] });
  put('2026-12-06-a/o.mp4', 'x');
  put('2026-12-06-a/a.mp4', 'x');
  put('2026-12-06-a/pic.png', 'x');
  put('2026-12-08-b/experiment.json', { title: 'B', date: '2026-12-08', status: 'PLANNED', variants: 'not a list' });
  put('2026-12-01-c/experiment.json', '{ "title": "C", ');
  put('2026-12-02-d/experiment.json', { question: 'no title' });
  mkdirSync(path.join(root, 'no-json'));
  put('zz-undated/experiment.json', { title: 'Undated' });
  put('.hidden/experiment.json', { title: 'Hidden' });
  writeFileSync(path.join(tmp, 'secret.mp4'), 'secret');
  symlinkSync(path.join(tmp, 'secret.mp4'), path.join(root, '2026-12-06-a', 'out.mp4'));
  mkdirSync(path.join(tmp, 'elsewhere'));
  writeFileSync(path.join(tmp, 'elsewhere', 'experiment.json'), JSON.stringify({ title: 'Linked', original: 'secret.mp4' }));
  writeFileSync(path.join(tmp, 'elsewhere', 'secret.mp4'), 'secret');
  symlinkSync(path.join(tmp, 'elsewhere'), path.join(root, '2026-12-09-linked'));

  writeFileSync(path.join(root, 'a-file'), 'x');
  put('2026-12-07-half/experiment.json', { title: 'Half', date: '2026-12-07', variants: [{ key: 'a', result: 'a.mp4', cost: '15 credits' }, { key: 'b', cost: '30 credits' }] });
  const list = await listExperiments(root);
  const ids = list.items.map((i) => i.id);
  check('newest first, undated last', ids.join() === '2026-12-08-b,2026-12-07-half,2026-12-06-a,2026-12-02-d,2026-12-01-c,zz-undated,no-json', ids);
  check('hidden and linked folders are left out', !ids.includes('.hidden') && !ids.includes('2026-12-09-linked'), ids);
  const c = list.items.find((i) => i.id === '2026-12-01-c')!;
  check('broken json: a row with a reason', c.broken === 'its file is broken or incomplete' && /experiment\.json: /.test(c.detail ?? '') && c.title === c.id && c.date === '2026-12-01', c);
  check('no title: a row with a reason', /its file has no title/.test(list.items.find((i) => i.id === '2026-12-02-d')!.broken ?? ''), list.items.find((i) => i.id === '2026-12-02-d'));
  check('no json: a row with a reason', list.items.find((i) => i.id === 'no-json')!.broken === 'its file is not there', list.items.find((i) => i.id === 'no-json'));
  const a = list.items.find((i) => i.id === '2026-12-06-a')!;
  check('a row: total cost and winner', a.cost === '45 credits' && a.winnerName === 'Stand-in' && a.status === 'done' && a.variants === 2 && a.made === 2, a);
  const b = list.items.find((i) => i.id === '2026-12-08-b')!;
  check('status read whatever its case; a wrong variants field is no variants', b.status === 'planned' && b.variants === 0, b);

  const half = list.items.find((i) => i.id === '2026-12-07-half')!;
  check('some ways made: the cost of those, the rest as expected', half.cost === '15 credits' && half.expected === '30 credits' && half.winnerName === undefined, half);
  check('none made: all of it expected', b.made === 0, b);
  check('a file where a folder should be', (await readExperiment('a-file', root)).broken === 'it is not a folder', '');
  const fileRoot = path.join(tmp, 'root-file');
  writeFileSync(fileRoot, 'x');
  check('an experiments root that is a file says so', (await listExperiments(fileRoot)).note === 'The experiments folder is a file, not a folder.', (await listExperiments(fileRoot)).note ?? '');
  const view = await readExperiment('2026-12-06-a', root);
  check('which named files are there', view.present['o.mp4'] && view.present['a.mp4'] && view.present['pic.png'] && view.present['missing.mp4'] === false, view.present);
  check('a sent item with neither file nor text is dropped', view.experiment!.variants[0].sent.length === 2, view.experiment!.variants[0].sent);
  check('the total on the page', view.total === '45 credits', view.total);
  check('a broken one reads as broken', !!(await readExperiment('2026-12-01-c', root)).broken, '');
  check('a linked experiment folder is not read', (await readExperiment('2026-12-09-linked', root)).broken === 'it is a link, not a folder', '');
  check('a name with a path in it is refused', !!(await readExperiment('../x', root)).broken && !validId('a/b') && !validId('..') && !validId(''), '');

  // the file route's checks
  check('a file inside is served', (await resolveExperimentFile('2026-12-06-a', 'a.mp4', root)).stat.size === 1, 'a.mp4');
  check('.. is refused', (await refused('2026-12-06-a', '../2026-12-08-b/experiment.json')) === 403, '403');
  check('.. hidden in the middle is refused', (await refused('2026-12-06-a', 'x/../../secret.mp4')) === 403, '403');
  check('an absolute path is refused', (await refused('2026-12-06-a', path.join(tmp, 'secret.mp4'))) === 403, '403');
  check('a link leading out is refused', (await refused('2026-12-06-a', 'out.mp4')) === 403, '403');
  check('a file in a linked experiment folder is refused', (await refused('2026-12-09-linked', 'secret.mp4')) === 403, '403');
  check('a bad experiment name is refused', (await refused('..', 'secret.mp4')) === 400, '400');
  check('no path, a NUL, a backslash are refused', (await refused('2026-12-06-a', null)) === 400 && (await refused('2026-12-06-a', 'a\0.mp4')) === 400 && (await refused('2026-12-06-a', '..\\x.mp4')) === 400, '400');
  check('a json is not served', (await refused('2026-12-06-a', 'experiment.json')) === 415, '415');
  check('a missing file is a 404', (await refused('2026-12-06-a', 'missing.mp4')) === 404, '404');

  // reading the json and adding the costs
  check('a list is not an experiment', !!parseExperiment('x', '[]').broken, '');
  check('costs with units', totalCost(['15 credits', '30 credits', '$1.20', '$0.30']) === '45 credits + $1.50', totalCost(['15 credits', '30 credits', '$1.20', '$0.30']));
  check('an unreadable cost makes it "at least"', totalCost(['15 credits', 'free?']) === 'at least 15 credits', totalCost(['15 credits', 'free?']));
  check('a thousands comma', totalCost(['1,200 credits', '15 credits']) === '1215 credits', totalCost(['1,200 credits', '15 credits']));
  check('a decimal comma', totalCost(['1,5 credits', '1 credits']) === '2.5 credits', totalCost(['1,5 credits', '1 credits']));
  check('a date written another way still sorts', ['2026-12-01', '6 Dec 2026'].map((date, i) => ({ id: String(i), date })).sort(byNewest)[0].id === '1', '');
  check('no costs, no total', totalCost([undefined, undefined]) === undefined, 'undefined');

  // cards tied to an experiment, read by the feed's own parser
  const warned: string[] = [];
  const cards = cardsOf({ sections: [{ heading: 'Experiments', cards: [
    { type: 'card', id: 'YES-a-still', title: 'Still a: approve', at: 'scenes', ask: 'yes', experiment: '2026-12-06-a', way: 'a', items: [{ label: 'the still', file: 'pic.png' }] },
    { type: 'card', id: 'GO-b', title: 'Way b: go', ask: 'go', cost: '30 credits', experiment: '2026-12-06-a', way: 'b', items: [{ file: 'a.mp4' }] },
    { type: 'card', id: 'GO-done', title: 'Answered', ask: 'go', experiment: '2026-12-06-a', answer: true },
    { type: 'card', id: 'GO-working', title: 'In progress', ask: 'go', experiment: '2026-12-06-a', progress: 'pricing it' },
    { type: 'card', id: 'YES-other', title: 'Another experiment', ask: 'yes', experiment: '2026-12-08-b' },
    { type: 'card', id: 'YES-film', title: 'A card of the film', ask: 'yes', items: [{ file: 'cast/C01/pick.png' }] },
    { type: 'card', id: 'YES-bad', title: 'A bad name', ask: 'yes', experiment: '../2026-12-06-a', items: [{ file: 'cast/C01/pick.png' }] },
  ] }] }, (m) => warned.push(m));
  const by = (id: string) => cards.find((x) => x.id === id)!;
  check('a tied card says its experiment and way', by('YES-a-still').experiment === '2026-12-06-a' && by('YES-a-still').way === 'a', by('YES-a-still'));
  check('… and its files are the experiment\'s', by('YES-a-still').media[0].path === 'assets/experiments/2026-12-06-a/pic.png' && by('GO-b').ask!.options.every((o) => !o.path || o.path.startsWith('assets/experiments/2026-12-06-a/')), by('YES-a-still').media);
  check('a card of the film keeps its film files', by('YES-film').media[0].path === 'cast/C01/pick.png' && !by('YES-film').experiment, by('YES-film').media);
  check('a bad experiment name is ignored, with a warning, and its files stay the film\'s', !by('YES-bad').experiment && by('YES-bad').media[0].path === 'cast/C01/pick.png' && warned.some((w) => /YES-bad|A bad name/.test(w) && /not an experiment's folder name/.test(w)), warned);
  const waitingA = asksOfExperiment(cards, '2026-12-06-a').map((x) => x.id);
  check('listed for its experiment: the waiting ones only (not answered, not in progress)', waitingA.join() === 'YES-a-still,GO-b', waitingA);
  check('not listed for another experiment', asksOfExperiment(cards, '2026-12-08-b').map((x) => x.id).join() === 'YES-other' && !asksOfExperiment(cards, '2026-12-01-c').length, '');
  check('no experiment is listed for a bad name', !asksOfExperiment(cards, '../2026-12-06-a').length, '');
  const answered = cards.map((x) => (x.id === 'YES-a-still' ? { ...x, ask: { ...x.ask!, answer: { by: 'harness' as const, option: 'yes' } } } : x));
  check('an answered card is no longer listed', asksOfExperiment(answered, '2026-12-06-a').map((x) => x.id).join() === 'GO-b', '');

  // the list's mark: counted per experiment from its film's cards; a film that cannot be read counts none
  const rows = [{ id: '2026-12-06-a', title: 'A', film: 'x', variants: 0, made: 0 }, { id: '2026-12-08-b', title: 'B', film: 'y', variants: 0, made: 0 }, { id: '2026-12-01-c', title: 'C', film: 'x', variants: 0, made: 0 }];
  const marked = await withWaiting(rows, async (f): Promise<FeedCard[]> => (f === 'x' ? cards : Promise.reject(new Error('no film'))));
  check('the list counts the waiting cards of its film', marked[0].waiting === 2 && marked[1].waiting === undefined && marked[2].waiting === undefined, marked);
  check('… counted from the film the experiment names; no film, no mark', (await withWaiting([{ ...rows[1], film: 'z' }], async () => cards))[0].waiting === 1 && (await withWaiting([{ ...rows[0], film: undefined }], async () => cards))[0].waiting === undefined, '');

  // the media route's form of an experiment's file, and its checks
  check('the media path of an experiment\'s file, both ways', experimentMediaPath('2026-12-06-a', './pic.png') === 'assets/experiments/2026-12-06-a/pic.png' && JSON.stringify(parseExperimentMediaPath('assets/experiments/2026-12-06-a/sub/pic.png')) === '{"id":"2026-12-06-a","file":"sub/pic.png"}', '');
  check('a film\'s path is not an experiment\'s', parseExperimentMediaPath('assets/films/x/pic.png') === undefined && parseExperimentMediaPath('assets/experiments/') === undefined && parseExperimentMediaPath('assets/experiments/x') === undefined, '');
  const via = async (p: string): Promise<number | undefined> => { const e = parseExperimentMediaPath(p)!; return refused(e.id, e.file); };
  check('a card\'s experiment file is served from its folder', (await resolveExperimentFile('2026-12-06-a', parseExperimentMediaPath(by('YES-a-still').media[0].path)!.file, root)).stat.size === 1, '');
  check('… and its .. or a bad name is refused', (await via('assets/experiments/2026-12-06-a/../2026-12-08-b/experiment.json')) === 403 && (await via('assets/experiments/../x/secret.mp4')) === 400, '');

  console.log(`${checks} checks passed`);
}

main().catch((e) => { console.error(e); process.exitCode = 1; }).finally(() => rmSync(tmp, { recursive: true, force: true }));
