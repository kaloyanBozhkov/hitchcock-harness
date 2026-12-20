// npx tsx scripts/lastpage-test.ts
// The last page of each film (lastPage.ts): what is kept (a film's page with its query, never the Idea page or a page
// outside a film), where a sidebar row goes (the film open now: its board; another: its kept page while it is still
// there, else its board), and storage that throws or is missing changes nothing.
import assert from 'node:assert/strict';
import type { FilmState } from '../src/server/types';
import { filmOfPath, keepable, keepLastPage, lastPageKey, readLastPages, stillThere, switchHref } from '../src/components/shell/lastPage';

let n = 0;
const t = (name: string, fn: () => void) => { fn(); n++; void name; };

class Mem {
  m = new Map<string, string>();
  get length() { return this.m.size; }
  key(i: number) { return [...this.m.keys()][i] ?? null; }
  getItem(k: string) { return this.m.get(k) ?? null; }
  setItem(k: string, v: string) { this.m.set(k, v); }
}
const broken = { get length(): number { throw new Error('blocked'); }, key(): string { throw new Error('blocked'); }, getItem(): string { throw new Error('blocked'); }, setItem(): void { throw new Error('blocked'); } };

const state = { film: { slug: 'f' }, characters: [{ id: 'C01' }], scenes: [{ id: 'S1' }, { id: 'S2' }], locations: [] } as unknown as FilmState;
const raw = JSON.stringify({ ...state, cast: { looks: [{ id: 'C01-L2' }] } });

t('the film of a path', () => {
  assert.equal(filmOfPath('/films/a'), 'a');
  assert.equal(filmOfPath('/films/a/character/C01'), 'a');
  assert.equal(filmOfPath('/films/new'), undefined);
  assert.equal(filmOfPath('/library'), undefined);
  assert.equal(filmOfPath('/filmsx/a'), undefined);
  assert.equal(filmOfPath(null), undefined);
});

t('what is kept: the path with its query, inside a film only', () => {
  assert.deepEqual(keepable('/films/a', ''), { slug: 'a', href: '/films/a' });
  assert.deepEqual(keepable('/films/a', 'open=cast&group=silent'), { slug: 'a', href: '/films/a?open=cast&group=silent' });
  assert.deepEqual(keepable('/films/a/edit', '?at=120'), { slug: 'a', href: '/films/a/edit?at=120' });
  assert.equal(keepable('/films/new', ''), undefined);
  assert.equal(keepable('/settings', ''), undefined);
  assert.equal(keepable('/library', 'tab=faces'), undefined);
  assert.equal(keepable('/films/a', `x=${'y'.repeat(2000)}`), undefined);
});

t('still there: a page of the same film; with the state, its scene or character', () => {
  assert.ok(stillThere('f', '/films/f/edit'));
  assert.ok(!stillThere('f', '/films/g/edit'), 'another film');
  assert.ok(!stillThere('f', '//evil.example/films/f'), 'not a path of this app');
  assert.ok(!stillThere('f', ''));
  assert.ok(stillThere('f', '/films/f/scenes/S9'), 'no state held: followed');
  assert.ok(stillThere('f', '/films/f/scenes/S2', state));
  assert.ok(!stillThere('f', '/films/f/scenes/S9', state), 'a scene that is gone');
  assert.ok(stillThere('f', '/films/f/character/C01', state, raw));
  assert.ok(stillThere('f', '/films/f/character/C01-L2', state, raw), 'a look named in the state');
  assert.ok(!stillThere('f', '/films/f/character/C07', state, raw), 'a character that is gone');
  assert.ok(stillThere('f', '/films/f/character/elements', state, raw));
  assert.ok(stillThere('f', '/films/f?open=nothing-like-this', state), 'an unknown view: the board shows its usual step');
});

t('where a row goes', () => {
  assert.equal(switchHref('f', 'f', '/films/f/edit'), '/films/f', 'the film open now: its board');
  assert.equal(switchHref('f', 'g', '/films/f/edit'), '/films/f/edit');
  assert.equal(switchHref('f', undefined, '/films/f?open=faces'), '/films/f?open=faces');
  assert.equal(switchHref('f', 'g', undefined), '/films/f', 'nothing kept');
  assert.equal(switchHref('f', 'g', '/films/f/scenes/S9', state, raw), '/films/f', 'gone: the board');
  assert.equal(switchHref('f', 'g', '/films/x/edit'), '/films/f', 'a kept page of another film is never followed');
});

t('kept and read back per film; the same page is not written twice', () => {
  const s = new Mem();
  let writes = 0;
  const set = s.setItem.bind(s);
  s.setItem = (k, v) => { writes++; set(k, v); };
  keepLastPage('/films/a/edit', '', s);
  keepLastPage('/films/a/edit', '', s);
  keepLastPage('/films/b', 'open=cast', s);
  keepLastPage('/settings', '', s);
  s.m.set('hh-sidebar-hidden', '1');
  assert.equal(writes, 2);
  assert.equal(s.getItem(lastPageKey('a')), '/films/a/edit');
  assert.deepEqual(readLastPages(s), { a: '/films/a/edit', b: '/films/b?open=cast' });
});

t('storage that throws or is missing: nothing kept, nothing thrown', () => {
  keepLastPage('/films/a/edit', '', broken as unknown as Storage);
  keepLastPage('/films/a/edit', '', undefined);
  assert.deepEqual(readLastPages(broken as unknown as Storage), {});
  assert.deepEqual(readLastPages(undefined), {});
});

console.log(`lastpage-test: ${n} groups passed`);
