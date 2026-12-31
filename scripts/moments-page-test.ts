// npx tsx scripts/moments-page-test.ts
// The library's moments as the page gets them (src/server/library/moments.ts, GET /api/library/moments) on a temp studio and library: the shipped
// cards and the owner's own, which win by name, and may be only for one universe; a clip that is there, missing, empty or a link; every kind of broken card left out and named.
// And finding one by what it says (src/lib/momentSearch.ts), on the cards that ship and the cases the studio's moment.py is tested with, too
// (studio/moments/search-cases.json). The temp folder is deleted after.
import { AsyncLocalStorage } from 'node:async_hooks';
import { mkdirSync, mkdtempSync, readdirSync, readFileSync, realpathSync, rmSync, symlinkSync, writeFileSync } from 'node:fs';
import os from 'node:os';
import path from 'node:path';
import { createElement, type ReactElement } from 'react';
import { renderToStaticMarkup } from 'react-dom/server';
import { Beats, OnlyFor, WayTile } from '../src/components/library/Beats';
import { secondOf } from '../src/components/library/Loop';
import { shelfWalk, type Browser } from '../src/components/library/shelfWalk';
import { findMoments, findTyped, shelvesOf, wordsOf } from '../src/lib/momentSearch';
import type { Moment, MomentShelf } from '../src/server/library/moments';

(globalThis as { AsyncLocalStorage?: unknown }).AsyncLocalStorage = AsyncLocalStorage;
const root = realpathSync(mkdtempSync(path.join(os.tmpdir(), 'moments-test-')));
const library = path.join(root, 'assets', 'library');
Object.assign(process.env, { HARNESS_FILM_REPO: root, HARNESS_LIBRARY: library, HARNESS_DIR: path.join(root, 'harness') });

let checks = 0;
function check(what: string, ok: boolean, got?: unknown): void {
  checks++;
  if (!ok) { console.log(`FAIL · ${what}${got === undefined ? '' : ` · ${JSON.stringify(got).slice(0, 700)}`}`); throw new Error(`failed: ${what}`); }
  console.log(`ok · ${what}`);
}
const put = (file: string, text: string | object) => { mkdirSync(path.dirname(file), { recursive: true }); writeFileSync(file, typeof text === 'string' ? text : JSON.stringify(text)); };
const card = (id: string, more: object = {}) => ({ format: 1, id, name: `The ${id}`, kind: 'effect', means: 'Something falls.', says: ['it falls down'], when: 'At the end.', ...more });
const ours = (id: string, ...rel: string[]) => path.join(root, 'moments', id, ...rel);
const own = (id: string, ...rel: string[]) => path.join(library, 'moments', id, ...rel);

async function main(): Promise<void> {
  const { workAsyncStorage } = await import('next/dist/server/app-render/work-async-storage.external');
  const { GET } = await import('../src/app/api/library/moments/route');
  const { resolveMedia } = await import('../src/server/media');
  const shelf = async (): Promise<MomentShelf> => { const r = await (workAsyncStorage.run({ route: '/api/library/moments', forceStatic: true } as never, GET) as Promise<Response>); if (r.status !== 200) throw new Error(String(r.status)); return (await r.json()) as MomentShelf; };

  check('no folder at all: an empty shelf', JSON.stringify(await shelf()) === '{"moments":[],"broken":[]}');
  put(ours('a-spoon-falls', 'card.json'), card('a-spoon-falls', { not: 'Not twice.', use: 'fall(t=1)\nR.fade()', knobs: [{ name: 't', does: 'when' }], seconds: [0.8, 2], sound: 'a clink', build: 'Take fall().', needs: ['a spoon'], goes_with: ['the-jar', 'nobody'] }));
  put(ours('the-jar', 'card.json'), card('the-jar', { kind: 'story', beats: [{ what: 'a jar', seconds: [1, 2], moment: 'a-spoon-falls' }, { what: 'no lid' }] }));
  let s = await shelf();
  const spoon = s.moments[0];
  check('a card as it is, and without a clip', s.moments.length === 2 && spoon.use === 'fall(t=1)\nR.fade()' && spoon.build === 'Take fall().' && spoon.knobs[0].does === 'when' && spoon.seconds?.[0] === 0.8 && !spoon.clip && !spoon.own && s.moments[1].beats[0].moment === 'a-spoon-falls' && s.moments[1].beats.length === 2, s);

  put(own('a-spoon-falls', 'clip.mp4'), 'a clip'); put(own('a-spoon-falls', 'clip.json'), { format: 1, video: 'My private title.mp4', sound: false });
  s = await shelf();
  const clip = s.moments[0].clip!;
  check('its clip lies in the library: where the media route finds it, with the file’s own time', clip.path === 'assets/library/moments/a-spoon-falls/clip.mp4' && clip.v > 0 && clip.bytes === 6 && clip.silent === true && !s.moments[0].own && (await resolveMedia(clip.path)).real === own('a-spoon-falls', 'clip.mp4'), clip);
  put(own('a-spoon-falls', 'clip.json'), { format: 1, video: 'My private title.mp4', sound: true, seconds: 4 });
  s = await shelf();
  check('…with how long it is', s.moments[0].clip?.seconds === 4 && s.moments[0].clip.silent === undefined && clip.seconds === undefined, s.moments[0].clip);
  check('…and nothing of where it was cut from', !JSON.stringify(s).includes('private'));
  put(own('the-jar', 'clip.mp4'), '');
  check('an empty clip is none', !(await shelf()).moments[1].clip);
  rmSync(own('the-jar', 'clip.mp4')); put(path.join(root, 'secret.mp4'), 'secret'); symlinkSync(path.join(root, 'secret.mp4'), own('the-jar', 'clip.mp4'));
  check('…nor is a link to another file', !(await shelf()).moments[1].clip);

  put(own('the-jar', 'card.json'), card('the-jar', { name: 'My jar' })); put(own('my-hat', 'card.json'), card('my-hat'));
  s = await shelf();
  check('the owner’s own card wins by name, and theirs alone is there, too', s.moments.map((m) => `${m.name}${m.own ? ' own' : ''}`).join() === 'The a-spoon-falls,The my-hat own,My jar own', s.moments);
  const universe = (id: string, name: string, moments: string[]) => put(path.join(library, 'universes', id, 'universe.json'), { format: 1, id, name, moments });
  universe('sunny-bakery', 'Sunny Bakery', ['my-hat', 'a-spoon-falls', 'long-gone']); universe('moon-radio', 'Moon Radio', []);
  s = await shelf();
  check('one on a universe’s list says so, and is there all the same; a shipped one is for everybody, whatever a list says', s.moments.map((m) => m.universe ?? '-').join() === '-,Sunny Bakery,-' && !s.broken.length, s.moments);
  put(path.join(library, 'universes', 'sunny-bakery', 'universe.json'), '{');
  check('…and a universe that can’t be read takes no moment away', (await shelf()).moments.map((m) => m.universe ?? '-').join() === '-,-,-');
  rmSync(path.join(library, 'universes'), { recursive: true });
  put(own('the-jar', 'card.json'), '{"format": 1');
  s = await shelf();
  check('…a broken one of theirs doesn’t bring the other back by stealth: it is named', s.moments.length === 2 && s.broken[0].id === 'the-jar', s);
  rmSync(own('the-jar'), { recursive: true });

  const bad: Record<string, [string | object, RegExp]> = {
    'no-json': ['{', /JSON/], 'a-list': ['[]', /JSON/], 'next-format': [card('next-format', { format: 2 }), /format/], 'other-id': [card('../a-spoon-falls'), /folder/], 'next-door': [card('a-spoon-falls'), /folder/], 'no-name': [card('no-name', { name: ' ' }), /name is missing/],
    'odd-kind': [card('odd-kind', { kind: 'film' }), /kind/], 'odd-says': [card('odd-says', { says: 'one' }), /says/], 'odd-seconds': [card('odd-seconds', { seconds: ['1'] }), /seconds/], 'odd-beats': [card('odd-beats', { beats: ['x'] }), /beats/], 'far-too-long': [card('far-too-long', { when: 'x'.repeat(70_000) }), /large/],
  };
  for (const [id, [text]] of Object.entries(bad)) put(ours(id, 'card.json'), text);
  symlinkSync(path.join(root, 'secret.mp4'), path.join(root, 'moments', 'linked')); mkdirSync(ours('by-link')); symlinkSync(ours('a-spoon-falls', 'card.json'), ours('by-link', 'card.json')); mkdirSync(ours('empty')); put(path.join(root, 'moments', 'Bad Name', 'card.json'), card('Bad Name')); put(path.join(root, 'moments', 'search-cases.json'), '{}');
  s = await shelf();
  check('every broken card is left out and named, with why, and the good ones stay', s.moments.map((m) => m.id).join() === 'a-spoon-falls,my-hat,the-jar' && Object.entries(bad).every(([id, [, why]]) => why.test(s.broken.find((b) => b.id === id)?.why ?? '')) && s.broken.length === Object.keys(bad).length + 1 && s.broken.some((b) => b.id === 'by-link'), s.broken);
  check('no path of the Mac in it', !JSON.stringify(s).includes(root), s.broken);

  // ---- finding one by what it says, on the cards that ship
  const dir = path.resolve('studio/moments');
  const real = readdirSync(dir, { withFileTypes: true }).filter((d) => d.isDirectory()).map((d) => JSON.parse(readFileSync(path.join(dir, d.name, 'card.json'), 'utf8')) as Moment);
  const { cases } = JSON.parse(readFileSync(path.join(dir, 'search-cases.json'), 'utf8')) as { cases: { find: string; first: string | null }[] };
  for (const c of cases) { const got = findMoments(real, c.find); check(`“${c.find}”: ${c.first ?? 'nothing'}`, (got[0]?.id ?? null) === c.first, got.map((m) => m.id)); }
  const typed = (text: string) => findTyped(real, text).map((m) => m.id);
  for (const [text, id] of [['mess', 'letters-pour-in'], ['mes', 'letters-pour-in'], ['emai', 'letters-pour-in'], ['chap', 'title-in-a-frame'], ['commun', 'letters-pour-in'], ['imagin', 'thought-bubble'], ['too many ema', 'letters-pour-in'], ['MÉSS', 'letters-pour-in']]) check(`half typed, “${text}”: ${id}`, typed(text)[0] === id, typed(text));
  for (const text of ['', 'm', 'me', 'so', 'something ', '  ']) check(`nothing yet that could be found, “${text}”: all of them stay`, typed(text).length === real.length, typed(text));
  check('…two letters more change nothing about what is found', typed('messages po').join() === typed('messages ').join() && typed('messages ')[0] === 'letters-pour-in');
  check('a space ends a word: then it is a whole one', !typed('mess ').length && typed('messages ').length > 0 && !typed('xylophone').length);
  for (const c of cases.filter((x) => x.first)) if (typed(c.find)[0] !== c.first) check(`typed to its end, “${c.find}”: ${c.first}`, false, typed(c.find));
  // two shelves, the best find in the first one
  const firstOf = (text: string) => shelvesOf(findTyped(real, text), real)[0]?.moments[0].id;
  check('the best find is the first one on the page, whichever shelf it stands on', cases.filter((c) => c.first).every((c) => firstOf(c.find) === c.first), cases.map((c) => [c.find, firstOf(c.find)]));
  check('nothing asked: the effects, then the ways to tell it', shelvesOf(findTyped(real, ''), real).map((x) => x.kind).join() === 'effect,story');
  const two = [{ kind: 'story' as const }, { kind: 'effect' as const }];
  check('…also when a way to tell it is the first by its name, and nothing found is no shelf', shelvesOf(two, two).map((x) => x.kind).join() === 'effect,story' && !shelvesOf([], real).length);
  const jar = [card('jam-jar', { means: 'Nobody admits it.', says: ['who ate the jam'] }) as unknown as Moment];
  check('half of the words are enough, and less is not', findMoments(jar, 'ate the last jam yesterday').length === 1 && !findMoments(jar, 'ate the very last yesterday').length && !findTyped(jar, 'ate very last yesterday ').length);
  // 3 in what it means or says, 2 in its name, 1 in when, as test_moment.py has it: 4, 3, 3 and 2 for these
  const hat = { name: 'The hat', means: 'A hat.', says: ['a hat'], when: 'Always.' };
  const four = [{ ...hat, id: 'a-both-in-when', when: 'A jam jar.' }, { ...hat, id: 'b-name-and-when', name: 'The jam', when: 'A jar.' }, { ...hat, id: 'c-one-in-says', says: ['jam'] }, { ...hat, id: 'd-both-in-name', name: 'The jam jar' }];
  check('what a word counts, by the place it is found in', findMoments(four, 'jam jar').map((m) => m.id[0]).join() === 'd,b,c,a' && findTyped(four, 'jam jar').map((m) => m.id[0]).join() === 'd,b,c,a', findMoments(four, 'jam jar').map((m) => m.id));
  check('one word, half typed or whole', findMoments(real, 'messages')[0]?.id === 'letters-pour-in' && findMoments(real, '  ').length === real.length);
  check('endings are cut the same way on both sides', JSON.stringify(wordsOf('Pouring poured pours, hopping HOPPED; pieces piece boxes glass café')) === JSON.stringify(['pour', 'hop', 'piec', 'box', 'glass', 'caf']), wordsOf('Pouring poured pours, hopping HOPPED; pieces piece boxes glass café'));
  check('small words alone find nothing', !findMoments(real, 'something with the').length);

  // ---- a way to tell something: its shots, each with its moment's clip, further on in it each time
  const jam: Moment = { ...(card('jam', { name: 'Jam' }) as unknown as Moment), knobs: [], beats: [], needs: [], goes_with: [], clip: { path: 'assets/library/moments/jam/clip.mp4', v: 7, bytes: 9, seconds: 4 } };
  const way: Moment = { ...jam, id: 'way', name: 'A way', kind: 'story', clip: undefined, seconds: [3, 5], beats: [{ what: 'the jar', seconds: [1, 1.5], moment: 'jam' }, { what: 'nobody' }, { what: 'the jar again', moment: 'jam' }, { what: 'a lid', moment: 'gone' }] };
  check('the still of a shot is further on each time the same moment comes', way.beats.map((_, i) => secondOf(way.beats, i, jam.clip!)).slice(0, 3).join() === '1,2,3' && secondOf(way.beats, 0, { ...jam.clip!, seconds: undefined }) === undefined);
  const drawn = (el: ReactElement) => renderToStaticMarkup(el).replaceAll('&amp;', '&');
  const tile = drawn(createElement(WayTile, { m: way, all: [jam, way], onOpen: () => undefined }));
  check('on the shelf: a small picture for each shot that has one, a number for the others, and how long it all is', (tile.match(/<img/g) ?? []).length === 2 && /t=1&/.test(tile) && /t=3&/.test(tile) && !tile.includes('<video') && tile.includes('4 shots, 3 to 5 seconds'), tile);
  const only = drawn(createElement(WayTile, { m: { ...way, universe: 'Sunny Bakery' }, all: [], onOpen: () => undefined }));
  check('only for one universe: said on the shelf, and nothing where it is for all', only.includes('>Only for Sunny Bakery<') && !tile.includes('Only for') && drawn(createElement(OnlyFor, { m: way })) === '', only);
  const beats = drawn(createElement(Beats, { m: way, all: [jam, way], stills: false, onRefused: () => undefined, onShow: () => undefined }));
  check('open: each shot in its order, and only one with a moment that is there leads on', (beats.match(/<li/g) ?? []).length === 4 && (beats.match(/<button/g) ?? []).length === 2 && ['The jar<', 'Nobody<', 'The jar again<', 'A lid<'].every((t, i, all) => beats.indexOf(t) > (i ? beats.indexOf(all[i - 1]) : 0)) && beats.includes('1 to 1.5 seconds'), beats);
  const real_ = real.filter((m) => m.kind === 'story');
  check('what ships: every shot of a way to tell it names a moment that is there, or none', real_.length >= 4 && real_.every((m) => m.beats.length > 2 && m.beats.every((b) => !b.moment || real.some((x) => x.id === b.moment && x.kind === 'effect'))));

  // ---- in and out of the moments: the browser's history, as the phone's back button uses it
  const browser = (first: string) => {
    const at = [{ url: '/elsewhere', state: null as unknown }, { url: first, state: null as unknown }];
    let i = 1, asked = 0;
    const b: Browser = {
      history: {
        get state() { return at[i].state; },
        pushState: (state, _, url) => { at.splice(++i, at.length, { url: String(url), state }); },
        replaceState: (state, _, url) => { at[i] = { url: String(url), state }; },
        go: (n = 0) => { asked += n; },   // a browser goes only after the tap
      },
      location: { get search() { return at[i].url.replace(/^[^?]*/, ''); } },
    };
    return { b, url: () => at[i].url, steps: () => i - 1, back: () => { i--; }, goes: () => { i = Math.max(0, i + asked); asked = 0; } };
  };
  const SHELF = '/library?tab=moments';
  {
    const { b, url, back, goes, steps } = browser(SHELF); const w = shelfWalk(b);
    w.to('way'); w.to('jam');
    check('a moment opened from another: the address names it', url() === `${SHELF}&m=jam` && w.arrived() === 'jam', url());
    back(); check('the back button goes one back', w.arrived() === 'way');
    w.to('jam'); const again = shelfWalk(b);   // the page read again in between
    check('All moments goes all of the way, also after a reload', !again.toShelf() && (goes(), again.arrived()) === undefined && url() === SHELF && steps() === 0, [url(), steps()]);
    check('…and once there, it is there at once', again.toShelf() && url() === SHELF, url());
    w.to('way'); w.to('jam'); w.toShelf(); w.toShelf(); goes();
    check('two quick taps do not leave the library', w.arrived() === undefined && url() === SHELF && steps() === 0, [url(), steps()]);
    w.to('jam'); check('…and the next one opens as ever', w.arrived() === 'jam');
  }
  {
    const { b, url, goes } = browser(`${SHELF}&m=way`); const w = shelfWalk(b);
    w.to('jam');
    check('begun with a link to a moment: All moments leads to the shelf, too', !w.toShelf() && (goes(), w.arrived()) === undefined && url() === SHELF, url());
    const one = browser(`${SHELF}&m=way`); check('…and straight from it', shelfWalk(one.b).toShelf() && one.url() === SHELF, one.url());
  }

  // ---- the cards that ship can all be read, as the page reads them
  process.env.HARNESS_FILM_REPO = path.resolve('studio'); process.env.HARNESS_LIBRARY = path.join(root, 'none');
  s = await shelf();
  check('every card that ships can be read', s.moments.length === real.length && real.length >= 6 && !s.broken.length, s.broken);
  console.log(`\n${checks} checks passed`);
}
main().then(() => { rmSync(root, { recursive: true, force: true }); process.exit(0); }, (e: unknown) => { rmSync(root, { recursive: true, force: true }); console.error(e); process.exit(1); });
