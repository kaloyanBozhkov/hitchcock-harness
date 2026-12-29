// npx tsx scripts/talk-page-test.ts
// How a talk's recording gets from the page to the Mac (#247, src/components/talk/sending.ts), with a Mac stood in that answers as
// src/lib/talk.ts says: in order and byte for byte, a lost answer, a gap, a recording closed meanwhile (410), more of it after the end, the Mac away for minutes, no
// room, one it refuses, several one after the other. And what the page says about it (say.ts). The microphone is record-mic-test.ts's.
import { mock } from 'node:test';
import type { BeginBody, EndBody, Seen, TalkPart, TalkRecording, TalkView } from '../src/lib/talk';
import { allOnMac, askWhich, beforeDone, countWords, doneWords, farOf, givenUp, lastWords, gapWords, holeWords, onMac, screenWords, troubleWords, unsentWords } from '../src/components/talk/say';
import { darkWorks, goesOnAlone, lockGiven } from '../src/components/talk/dark';
import { createKept, leftTalks, type Kept, type Lock, type Shelf } from '../src/components/talk/kept';
import { kindOf, piecesOf } from '../src/components/talk/picked';
import { createSending, SLICE, SMALLEST, type Reply, type Sending } from '../src/components/talk/sending';

let checks = 0;
function check(what: string, ok: boolean, got?: unknown): void {
  checks++;
  if (!ok) { console.log(`FAIL · ${what}${got === undefined ? '' : ` · ${JSON.stringify(got)}`}`); throw new Error(`failed: ${what}`); }
  console.log(`ok · ${what}`);
}
mock.timers.enable({ apis: ['setTimeout'] });
// reading a Blob takes real turns of the loop, not only promises
const settle = async () => { for (let i = 0; i < 60; i++) await new Promise((r) => setImmediate(r)); };
const pass = async (s: number) => { for (let i = 0; i < s; i++) { mock.timers.tick(1000); await settle(); } };

const recording = (id: string, p: Partial<TalkRecording> = {}): TalkRecording => ({ id, take: id, seconds: 60, at: '2026-12-29T10:00:00Z', sound: `/api/talks/a/sound/${id}`, ...p });
const part = (n: number, p: Partial<TalkPart> = {}): TalkPart => ({ ...recording(`P0${n}-1`), part: `P0${n}`, n, language: 'en', state: 'kept', ...p });
const talk = (p: Partial<TalkView> = {}): TalkView => ({ slug: 'a', title: 'The jam jar', prompts: [], language: 'en', rev: 1, parts: [], coming: [], done: false, complete: false, room: true, ...p });

/** A Mac: it keeps bytes in order and says how many it has. */
function mac(kept?: Kept) {
  const here = new Map<string, { bytes: string; ext: string; part?: string }>();
  const landed: { take: string; bytes: string; how: string }[] = [];
  const on = { asleep: false, full: false, /** Does what it is asked, and the answer gets lost, so many times. */ deaf: 0, refuse: undefined as string | undefined, busy: false, calls: [] as string[] };
  const answer = (what: string, run: () => Reply | Promise<Reply>) => async (): Promise<Reply> => {
    on.calls.push(what);
    if (on.asleep) throw new Error('no answer');
    const r = await run();
    if (on.deaf > 0) { on.deaf--; throw new Error('the answer got lost'); }
    return r;
  };
  const road = {
    begin: (b: BeginBody) => answer(`begin ${b.take}${b.part ? ` ${b.part}` : ''}${b.file ? ` file ${b.ext}` : ''}`, () => {
      if (on.full) return { status: 507, error: 'no room' };
      if (on.busy) return { status: 409, error: 'Four recordings are on their way already.' };
      // an ended one is opened again, with what it has
      if (!here.has(b.take)) here.set(b.take, { bytes: landed.findLast((x) => x.take === b.take)?.bytes ?? '', ext: b.ext, part: b.part });
      return { status: 200, have: here.get(b.take)!.bytes.length };
    })(),
    piece: (take: string, offset: number, bytes: Blob) => answer(`piece ${take} ${offset}`, async () => {
      const h = here.get(take);
      if (!h || self.shut === take) return { status: 410, error: 'closed' };
      if (on.full) return { status: 507, error: 'no room' };
      if (offset > h.bytes.length) return { status: 409, have: h.bytes.length };
      if (offset === h.bytes.length) h.bytes += await bytes.text();
      return { status: 200, have: h.bytes.length };
    })(),
    end: (b: EndBody) => answer(`end ${b.take} ${b.bytes} ${b.how}`, () => {
      const was = landed.find((x) => x.take === b.take);
      const h = here.get(b.take);
      if (!h) return was ? { status: 200, view: talk({ parts: [part(1, { take: b.take })] }) } : { status: 410 };
      if (h.bytes.length !== b.bytes) return { status: 409, have: h.bytes.length };
      if (on.refuse) { here.delete(b.take); return { status: 422, error: on.refuse }; }              // set aside: it is to come whole again
      here.delete(b.take);
      landed.push({ take: b.take, bytes: h.bytes, how: b.how });
      return { status: 200, view: talk({ parts: [part(1, { take: b.take })] }) };
    })(),
  };
  const freed: string[] = [];
  const seen: TalkView[] = [];
  let n = 0;
  const s = createSending(road, { make: () => `blob:${++n}`, letGo: (url) => freed.push(url) }, kept);
  s.onLanded((v) => seen.push(v));
  void s.look();
  const T = (take: string, more: Partial<BeginBody> = {}) => s.begin({ take, ext: 'm4a', language: 'en', ...more });
  const say = (take: string, text: string, upTo: number) => s.piece(take, new Blob([text]), upTo);
  const over = (take: string, how: EndBody['how'] = 'stop') => s.end(take, { how, seconds: 60, blob: new Blob(['']) });
  const self = { shut: '', s, on, road, here, landed, freed, seen, T, say, over };
  return self;
}

async function main(): Promise<void> {
  // ---- as it should be
  let m = mac();
  m.T('t1'); await settle();
  check('a recording is begun at once, before there is any sound', m.on.calls.join() === 'begin t1' && m.s.get().length === 1);
  m.say('t1', 'one ', 0); await settle(); m.say('t1', 'two ', 10); await settle();
  check('its pieces go up as they come', m.here.get('t1')!.bytes === 'one two ' && m.on.calls.join() === 'begin t1,piece t1 0,piece t1 4');
  check('…and the page knows up to where it is saved', m.s.get()[0].saved === 10);
  m.say('t1', 'three', 20); m.over('t1'); await settle();
  check('it ends: the last piece first, then the end with its size', m.on.calls.slice(-2).join() === 'piece t1 8,end t1 13 stop');
  check('…landed, byte for byte, and the page lets go of it', m.landed[0].bytes === 'one two three' && !m.s.get().length && m.freed.join() === 'blob:1' && m.seen.length === 1);
  m = mac();
  m.T('t1', { part: 'P02', language: 'bg' }); m.over('t1', 'cut'); await settle();
  check('recorded again: the Mac is told which part, and that it was cut off', m.on.calls.join() === 'begin t1 P02,end t1 0 cut');

  // ---- a large one, behind
  m = mac(); m.on.asleep = true;
  const big = 'abcdefgh'.repeat(SLICE / 8);
  m.T('t1'); m.say('t1', big, 60); m.say('t1', big, 120); m.say('t1', 'end', 121); m.over('t1');
  await pass(600);
  check('the Mac away for ten minutes: it is asked again, not all the time, and nothing is let go', m.on.calls.length > 60 && m.on.calls.length < 90 && m.s.get().length === 1 && m.s.get()[0].trouble === 'away' && m.on.calls.every((c) => c === 'begin t1'), m.on.calls.length);
  m.on.asleep = false; m.on.calls.length = 0; await pass(9);
  check('…it is back: all of it goes up in slices, in order', m.on.calls.join() === `begin t1,piece t1 0,piece t1 ${SLICE},piece t1 ${2 * SLICE},end t1 ${2 * SLICE + 3} stop` && m.landed[0].bytes === `${big}${big}end`, m.on.calls);

  m = mac();
  const sizes: number[] = []; const all = m.road.piece; let most = 40 * 1024;
  m.road.piece = async (take, at, bytes) => { sizes.push(bytes.size); if (bytes.size > most) throw new Error('given up'); return all(take, at, bytes); };
  m.T('t1'); m.say('t1', big, 60); m.over('t1'); await settle(); await pass(60);
  check('a slow line: what does not get through is halved until it does, and all of it lands', m.landed[0]?.bytes === big && sizes.slice(0, 4).join() === [SLICE, SLICE / 2, SLICE / 4, SLICE / 8].join(), sizes);
  sizes.length = 0; most = 0; m.T('t2'); m.say('t2', big, 60); await settle(); await pass(60);
  check('…never under the smallest', Math.min(...sizes) === SMALLEST);
  sizes.length = 0; most = SLICE; m.over('t2'); await settle(); await pass(9);
  check('…and the line is good again: larger each time', m.landed[1]?.bytes === big && sizes.includes(SLICE / 2) && sizes.length < 7, sizes);

  // ---- going on from what the Mac has
  m = mac();
  m.T('t1'); await settle(); m.on.deaf = 1; m.say('t1', 'one ', 5); await settle();
  check('one lost answer: not said yet', !m.s.get()[0].trouble && m.here.get('t1')!.bytes === 'one ');
  await pass(2);
  check('…the same piece again changes nothing, and it goes on', m.on.calls.join() === 'begin t1,piece t1 0,piece t1 0' && m.here.get('t1')!.bytes === 'one ' && m.s.get()[0].saved === 5);
  m.say('t1', 'two', 9); m.on.deaf = 1; m.over('t1'); await settle(); await pass(2);
  check('…and the answer to a later piece', m.here.get('t1') === undefined && m.landed[0].bytes === 'one two');
  m = mac();
  m.T('t1'); m.say('t1', 'one', 5); await settle(); m.on.deaf = 1; m.over('t1'); await settle(); await pass(2);
  check('the answer to the end is lost: asked again, landed once', m.landed.length === 1 && !m.s.get().length && m.seen.length === 1);
  m = mac();
  m.T('t1'); m.say('t1', 'one ', 5); await settle(); m.say('t1', 'two ', 9); await settle();
  m.here.get('t1')!.bytes = 'on'; m.say('t1', 'three', 14); await settle();
  check('a gap: on from what the Mac has', m.here.get('t1')!.bytes === 'one two three' && m.on.calls.at(-1) === 'piece t1 2' && m.s.get()[0].saved === 14, m.on.calls);
  m.here.get('t1')!.bytes = 'one t'; m.over('t1'); await settle();
  check('…also when only the end finds it', m.landed[0].bytes === 'one two three');
  m = mac(); m.here.set('t1', { bytes: 'one ', ext: 'm4a' });
  m.T('t1'); m.say('t1', 'one ', 5); m.say('t1', 'two', 9); await settle();
  check('begun, and some of it is there already: on from there', m.on.calls.join() === 'begin t1,piece t1 4' && m.here.get('t1')!.bytes === 'one two');

  // ---- closed meanwhile
  m = mac();
  m.T('t1', { part: 'P02' }); m.say('t1', 'one ', 5); await settle();
  m.here.delete('t1'); m.on.calls.length = 0; m.say('t1', 'two', 9); await settle();
  check('410: begun again under its own id, and all of it from the first byte', m.on.calls.join() === 'piece t1 4,begin t1 P02,piece t1 0' && m.here.get('t1')!.bytes === 'one two', m.on.calls);
  m.here.delete('t1'); m.on.full = true; m.say('t1', '!', 12); await settle();
  check('…a recording the Mac does not know is not called saved', m.s.get()[0].saved === 0);
  m.on.full = false;
  await pass(11); m.over('t1'); await settle();
  check('…and it lands whole', m.landed[0].bytes === 'one two!');
  m = mac(); m.T('t1'); await settle(); m.say('t1', 'one', 5); m.over('t1'); m.here.delete('t1'); await settle(); m.here.delete('t1');
  await pass(3);
  check('closed before the first piece: the same', m.landed.length === 1 && m.landed[0].bytes === 'one', m.on.calls);
  m = mac(); m.T('t1'); m.say('t1', 'one ', 5); await settle();
  m.here.get('t1')!.bytes = 'one '; m.shut = 't1'; m.say('t1', 'two', 9); await settle();
  check('closed again and again: not asked for ever at once', m.on.calls.length < 9, m.on.calls);

  // ---- more of it after the end (a phone that was locked)
  m = mac(); m.T('t1'); m.say('t1', 'one ', 5); m.over('t1', 'cut'); await settle();
  check('it landed', m.landed.length === 1 && !m.s.get().length);
  m.T('t2'); m.say('t2', 'x', 5); await settle(); m.on.calls.length = 0;
  m.say('t1', 'late', 9); m.over('t1', 'cut'); await settle();
  check('a late piece: begun again, on from what is there, and ended, while the next one records', m.on.calls.join() === 'piece t1 4,begin t1,piece t1 4,end t1 8 cut' && m.landed[1].bytes === 'one late' && m.s.get().map((x) => x.take).join() === 't2', m.on.calls);
  check('…and its addresses are given back', m.freed.join() === 'blob:1,blob:2');
  m = mac(); m.T('t1'); m.say('t1', 'one ', 5); await settle();
  const end = m.road.end; m.road.end = async (b) => { m.road.end = end; const r = await end(b); m.say('t1', 'late', 9); return r; };
  m.over('t1', 'cut'); await settle();
  check('one that comes while the end is being answered is not let go of', m.landed.at(-1)!.bytes === 'one late' && !m.s.get().length, m.landed);
  m = mac(); const real = m.road.end; m.road.end = async (b) => { m.road.end = real; await real(b); return { status: 200, view: talk() }; };
  m.T('t1'); m.say('t1', 'one', 5); m.over('t1'); await settle();
  check('an end whose answer does not have the part: held on to', m.s.get().length === 1 && !m.freed.length);
  await pass(3); check('…and asked again', !m.s.get().length && m.freed.length === 1);
  m = mac(); m.T('t1'); await settle(); m.s.drop('t1');
  check('nothing in it: let go of', !m.s.get().length);
  m.say('t1', 'late', 4); m.over('t1', 'cut'); await settle();
  check('…and there again when a piece comes after all', m.landed[0].bytes === 'late' && !m.s.get().length, m.on.calls);

  // ---- not now, and not at all
  m = mac(); m.on.full = true;
  m.T('t1'); m.say('t1', 'one', 5); await settle();
  check('no room: said, and kept in the page', m.s.get()[0].trouble === 'room');
  m.on.full = false; m.over('t1'); await pass(11);
  check('…tried again later', m.landed[0]?.bytes === 'one');
  m = mac(); m.on.busy = true; m.T('t1'); await settle();
  check('too many on their way: said in the Mac’s words', m.s.get()[0].trouble === 'busy' && /Four/.test(m.s.get()[0].why!));
  m.on.busy = false; m.s.nudge(); await settle();
  check('…a nudge (the page comes back into view) waits no longer', m.on.calls.length === 2 && !m.s.get()[0].trouble);
  m = mac(); m.on.refuse = 'There is no sound in it.';
  m.T('t1'); m.say('t1', 'one', 5); m.over('t1'); m.T('t2'); m.say('t2', 'two', 5); await settle();
  check('one the Mac refuses is held, with why, and never asked again by itself', m.s.get()[0].trouble === 'refused' && m.s.get()[0].why === m.on.refuse && !m.freed.length);
  m.on.refuse = undefined; m.over('t2'); await settle(); await pass(30);
  check('…it stands in nobody’s way', m.landed.map((x) => x.take).join() === 't2' && m.s.get().length === 1);
  m.s.again('t1'); await settle();
  check('…and a press tries it again', m.landed.map((x) => x.take).join() === 't2,t1' && !m.s.get().length);

  m = mac(); m.on.refuse = 'There is no sound in it.';
  m.T('t1'); m.say('t1', 'head ', 0); m.over('t1', 'cut'); await settle();
  check('locked in the first seconds: only the head of the file is there, and refused', m.s.get()[0].trouble === 'refused');
  m.on.refuse = undefined; m.say('t1', 'sound', 8); m.over('t1', 'cut'); await settle();
  check('…the last piece comes late: tried again by itself, and all of it lands', m.landed[0]?.bytes === 'head sound' && !m.s.get().length, m.on.calls);
  m = mac(); m.on.refuse = 'There is no sound in it.'; const ends = m.road.end;
  m.road.end = async (b) => { m.road.end = ends; const r = await ends(b); m.on.refuse = undefined; m.say('t1', 'sound', 8); return r; };
  m.T('t1'); m.say('t1', 'head ', 0); m.over('t1', 'cut'); await settle(); await pass(11);
  check('…also when it comes while the Mac still looks at the head', m.landed[0]?.bytes === 'head sound' && !m.s.get().length, m.on.calls);
  for (const at of ['begin', 'piece'] as const) {
    m = mac(); const was = m.road[at]; m.road[at] = async () => ({ status: 400, error: 'That is not a recording of this page.' });
    m.T('t1'); m.say('t1', 'one', 5); m.over('t1'); m.T('t2'); await settle(); await pass(3);
    check(`turned away at ${at}, before the Mac had it all: not final`, m.s.get()[0].trouble === 'busy' && !!m.s.get()[0].why);
    (m.road as Record<string, unknown>)[at] = was; await pass(12);
    check('…it goes on trying by itself', m.landed.map((x) => x.bytes).join() === 'one', m.on.calls);
  }
  m = mac(); m.on.refuse = 'There is no sound in it.'; m.T('t1'); m.say('t1', 'one', 5); m.over('t1'); await settle(); m.s.remove('t1');
  check('the owner removes one that was refused: gone, with its address', !m.s.get().length && m.freed.join() === 'blob:1');

  m = mac(); m.on.refuse = 'There is no sound in it.'; m.T('t1'); m.say('t1', 'head ', 0); m.over('t1', 'cut'); await settle();
  check('refused, and the phone may have more of it: not given up', !givenUp(m.s.get()[0]));
  m.s.last('t1'); check('…given up once it has not', givenUp(m.s.get()[0]));
  m.s.remove('t1'); m.T('t2'); m.say('t2', 'next', 5); m.over('t2'); m.on.refuse = undefined; await settle();
  m.say('t1', 'sound', 8); m.over('t1', 'cut'); await settle();
  check('removed, and its last piece comes after all, with another one landed meanwhile: it is back, whole', m.landed.map((x) => x.bytes).join() === 'next,head sound' && !m.s.get().length, m.landed);

  // ---- recorded again, and called off
  m = mac(); m.T('t1', { part: 'P01' }); m.say('t1', 'one ', 5); await settle();
  const told: BeginBody[] = []; const hears = m.road.begin; m.road.begin = async (b) => { told.push(b); return hears(b); };
  m.on.calls.length = 0; m.s.spare('t1'); m.say('t1', 'two', 9); m.over('t1'); await settle();
  check('called off: the Mac hears of it before anything else, once, and all of it is kept', m.on.calls.join() === 'begin t1 P01,piece t1 4,end t1 7 stop' && told.length === 1 && told[0].spare === true && m.landed[0].bytes === 'one two', m.on.calls);
  m = mac(); m.on.asleep = true; m.T('t1', { part: 'P01' }); m.say('t1', 'one', 5); m.s.spare('t1'); m.over('t1');
  const late: BeginBody[] = []; const all_ = m.road.begin; m.road.begin = async (b) => { const r = await all_(b); late.push(b); return r; };
  await pass(3); m.on.asleep = false; await pass(9);
  check('…with the Mac away: with the first word it hears', late.length === 1 && late[0].spare === true && m.landed.length === 1, late);

  // ---- several
  m = mac(); m.on.asleep = true;
  m.T('t1'); m.say('t1', 'a', 5); m.over('t1'); m.T('t2'); m.say('t2', 'b', 5); m.over('t2', 'cut'); m.T('t3'); m.say('t3', 'c', 5);
  await pass(60); m.on.asleep = false; await pass(9);
  check('three while the Mac was away: they land in the order they were said', m.landed.map((x) => `${x.take} ${x.bytes} ${x.how}`).join() === 't1 a stop,t2 b cut' && m.here.get('t3')!.bytes === 'c' && m.s.get().length === 1, m.landed);
  m = mac(); m.here.set = () => m.here;                                                          // a Mac that says yes and keeps nothing
  m.T('t1'); m.say('t1', 'one', 5); await settle();
  check('an answer that makes no sense is not asked for ever at once', m.on.calls.length < 4, m.on.calls.length);

  // ---- a page that is closed
  /** A phone's storage and locks, for any number of tabs. */
  const phone = () => {
    const rows = new Map<string, unknown>(); const queues = new Map<string, Promise<void>>();
    const on = { refuses: false, room: Infinity, hangs: false };
    const shelf: Shelf = {
      read: async <T>(p: string) => { if (on.refuses) throw new Error('no storage'); return [...rows].filter(([k]) => k.startsWith(p)).sort(([a], [b]) => a.localeCompare(b)).map(([, v]) => structuredClone(v) as T); },
      keys: async (p) => { if (on.refuses) throw new Error('no storage'); return [...rows.keys()].filter((k) => k.startsWith(p)).sort(); },
      write: async (k, v) => { if (on.hangs) await new Promise(() => undefined); if (on.refuses || rows.size >= on.room) throw new Error('full'); rows.set(k, structuredClone(v)); },
      clear: async (p) => { for (const k of [...rows.keys()]) if (k.startsWith(p)) rows.delete(k); },
    };
    /** A tab: closed, it lets go of its locks and nothing of it goes on. */
    const tab = () => {
      let close = () => undefined as void;
      const closed = new Promise<void>((r) => { close = r; });
      const lock: Lock = (name, run) => { const mine = (queues.get(name) ?? Promise.resolve()).then(() => Promise.race([run(), closed])); queues.set(name, mine.catch(() => undefined)); return mine; };
      return { kept: () => createKept('a', shelf, lock), close };
    };
    return { on, rows, shelf, tab };
  };
  let ph = phone(); let one = ph.tab();
  m = mac(one.kept()); m.on.asleep = true;
  m.T('t1', { part: 'P02', language: 'bg' }); m.say('t1', 'one ', 5); m.say('t1', 'two ', 15); await settle();
  check('the Mac away: every piece is in the phone', ph.rows.size === 3 && !m.s.get()[0].loose, [...ph.rows.keys()]);
  one.close(); let two = mac(ph.tab().kept()); await settle();
  check('…the page closed in the middle, and opened again: it goes up by itself, as what it was, cut off', two.on.calls.join() === 'begin t1 P02,piece t1 0,end t1 8 cut' && two.landed[0].bytes === 'one two ' && two.freed.length === 1, two.on.calls);
  check('…and nothing of it stays in the phone', ph.rows.size === 0, [...ph.rows.keys()]);
  ph = phone(); one = ph.tab(); m = mac(one.kept()); m.on.asleep = true;
  m.T('t1'); m.say('t1', 'a', 5); m.over('t1'); m.T('t2'); m.say('t2', 'b', 5); m.over('t2', 'full'); await settle();
  check('two talks’ worth: which ones are left', (await leftTalks(ph.shelf)).join() === 'a');
  one.close(); two = mac(ph.tab().kept()); await settle();
  check('two that had ended: in their order, and as they ended', two.landed.map((x) => `${x.take} ${x.bytes} ${x.how}`).join() === 't1 a stop,t2 b full' && ph.rows.size === 0, two.landed);
  ph = phone(); one = ph.tab(); m = mac(one.kept()); m.T('t1'); m.say('t1', 'one ', 5); await settle(); m.on.asleep = true; m.say('t1', 'two', 9); await settle();
  one.close(); two = mac(ph.tab().kept()); two.on.calls.length = 0; two.here.set('t1', { bytes: 'one ', ext: 'm4a' }); await settle();
  check('half of it is on the Mac already: on from there', two.on.calls.join() === 'begin t1,piece t1 4,end t1 7 cut' && two.landed[0].bytes === 'one two', two.on.calls);
  ph = phone(); one = ph.tab(); m = mac(one.kept()); m.T('t1'); m.say('t1', 'one ', 5); await settle();
  two = mac(ph.tab().kept()); await settle();
  check('two tabs: the one that records keeps it', !two.on.calls.length && !two.s.get().length);
  m.say('t1', 'two', 9); m.over('t1'); await settle();
  check('…it lands from there, once', m.landed[0].bytes === 'one two' && !two.on.calls.length && !two.s.get().length && ph.rows.size === 0);
  m.on.asleep = true; m.T('t2'); m.say('t2', 'x', 5); await settle(); const three = mac(ph.tab().kept()); await settle(); one.close(); await settle();
  check('…closed with sound in it: the tab that is still open takes over', three.landed.map((x) => x.bytes).join() === 'x' && ph.rows.size === 0, three.on.calls);
  ph = phone(); one = ph.tab(); m = mac(one.kept()); m.T('t1', { part: 'P01' }); m.say('t1', 'one', 5); await settle(); m.on.asleep = true; m.s.spare('t1'); m.over('t1'); await settle();
  one.close(); two = mac(ph.tab().kept()); const heard: BeginBody[] = []; const was_ = two.road.begin; two.road.begin = async (b) => { heard.push(b); return was_(b); }; await settle();
  check('called off, the Mac away and the page closed: the next page still says so', heard[0]?.spare === true && two.landed[0]?.how === 'stop', heard);
  ph = phone(); ph.on.refuses = true; m = mac(ph.tab().kept()); m.T('t1'); m.say('t1', 'one', 5); await settle();
  check('the browser stores nothing: said, and it is sent all the same', m.s.get()[0].loose === true && m.here.get('t1')!.bytes === 'one');
  m.over('t1'); await settle(); check('…and lands', m.landed[0].bytes === 'one' && !m.s.get().length);
  ph = phone(); ph.on.room = 2; one = ph.tab(); m = mac(one.kept()); m.on.asleep = true; m.T('t1'); m.say('t1', 'one ', 5); await settle();
  check('room for the beginning', !m.s.get()[0].loose);
  m.say('t1', 'two ', 15); await settle(); ph.on.room = 9; m.say('t1', 'three', 25); m.over('t1'); await settle();
  check('…full in the middle: said, and nothing after the hole is stored', m.s.get()[0].loose === true && ph.rows.size === 2);
  one.close(); two = mac(ph.tab().kept()); await settle();
  check('…what is there goes up as a beginning that was cut off', two.landed[0].bytes === 'one ' && two.landed[0].how === 'cut' && ph.rows.size === 0, two.landed);
  ph = phone(); ph.on.hangs = true; m = mac(ph.tab().kept()); m.T('t1'); m.say('t1', 'one', 5); await settle();
  check('a storage that never answers holds nothing up', m.here.get('t1')!.bytes === 'one' && !m.s.get()[0].loose);
  await pass(6); check('…and is taken for none', m.s.get()[0].loose === true); m.over('t1'); await settle(); check('…it lands', m.landed.length === 1);
  ph = phone(); m = mac(ph.tab().kept()); m.T('t1'); m.say('t1', 'one ', 5); m.over('t1', 'cut'); await settle(); m.on.asleep = true; m.say('t1', 'late', 9); m.over('t1', 'cut'); await settle();
  check('a late piece after it landed: all of it is in the phone again', ph.rows.size === 3 && !m.s.get()[0].loose, [...ph.rows.keys()]);
  ph = phone(); one = ph.tab(); m = mac(one.kept()); m.on.refuse = 'There is no sound in it.'; m.T('t1'); m.say('t1', 'one', 5); m.over('t1'); await settle();
  check('one the Mac refuses stays in the phone', m.s.get()[0].trouble === 'refused' && ph.rows.size === 2);
  one.close(); two = mac(ph.tab().kept()); two.on.refuse = 'There is no sound in it.'; await settle();
  check('…a page opened later has it, and nothing more is to come: the owner decides', givenUp(two.s.get()[0]));
  two.s.remove('t1'); await settle(); check('…until they remove it', ph.rows.size === 0);
  two.on.refuse = undefined; two.on.asleep = true; two.say('t1', 'late', 9); two.over('t1'); await settle();
  check('…and a piece that comes after that is in the phone with all before it', ph.rows.size === 3);

  // ---- another tab of this phone
  ph = phone(); one = ph.tab(); m = mac(one.kept()); m.on.asleep = true; m.T('t1'); m.say('t1', 'one', 5); m.over('t1'); await settle();
  two = mac(ph.tab().kept()); check('before the first look nothing is known', two.s.elsewhere() === undefined);
  await settle(); await pass(1);
  check('a tab that sleeps has a recording: the new one knows, and asks the Mac nothing', two.s.elsewhere() === 1 && !two.s.get().length && !two.on.calls.length, two.s.elsewhere());
  one.close(); await settle(); await two.s.look();
  check('…closed: the new one has it', two.landed[0]?.bytes === 'one' && two.s.elsewhere() === 0 && ph.rows.size === 0);
  ph = phone(); two = mac(ph.tab().kept()); await settle(); one = ph.tab(); m = mac(one.kept()); await settle(); m.on.asleep = true; m.T('t1'); m.say('t1', 'later', 5); await settle();
  void two.s.look(); await settle(); await pass(1);
  check('recorded in another tab after this one was opened: seen at the next look', two.s.elsewhere() === 1);
  one.close(); await settle();
  check('…and taken over when that tab is closed', two.landed[0]?.bytes === 'later' && ph.rows.size === 0, two.on.calls);
  ph = phone(); m = mac(ph.tab().kept()); await settle(); m.T('t1'); m.say('t1', 'one', 5); m.over('t1'); await settle(); await pass(1); void m.s.look(); await settle(); await pass(1);
  check('nothing anywhere: nothing elsewhere', m.s.elsewhere() === 0);
  ph = phone(); ph.on.refuses = true; m = mac(ph.tab().kept()); await settle();
  check('a browser that stores nothing holds nothing elsewhere', m.s.elsewhere() === 0);

  // ---- the browser's data is cleared
  ph = phone(); one = ph.tab(); m = mac(one.kept()); m.on.asleep = true; m.T('t1'); m.say('t1', 'one ', 5); await settle();
  ph.rows.clear(); m.say('t1', 'two', 9); await settle(); void m.s.look(); await settle(); await pass(1);
  check('in the middle: the page knows that it has the only one', m.s.get()[0].loose === true, m.s.get());
  m.say('t1', '!', 12); await settle(); one.close(); two = mac(ph.tab().kept()); await settle(); await pass(1);
  check('…pieces that lost their beginning are cleared away by the next page', ph.rows.size === 0 && !two.s.get().length, [...ph.rows.keys()]);

  // ---- the talk is not on the Mac any more
  ph = phone(); one = ph.tab(); m = mac(one.kept()); await settle();
  const none404 = async (): Promise<Reply> => { m.on.calls.push('404'); return { status: 404, error: 'There is no talk at this link.' }; };
  m.road.begin = none404; m.T('t1', { part: 'P02', spare: true }); m.say('t1', 'one ', 5); m.say('t1', 'two', 9); m.over('t1'); await settle(); await pass(60);
  check('asked once, and not for ever', m.on.calls.length === 1 && m.s.get()[0].trouble === 'gone' && givenUp(m.s.get()[0]) && ph.rows.size === 3, m.on.calls);
  const fresh = mac(createKept('b', ph.shelf, async (_, run) => run())); await settle();
  await fresh.s.bring({ take: 'n1', ...m.s.whole('t1')! }); m.s.remove('t1'); await settle();
  check('put into a new talk: all of it, as a part of its own', fresh.landed[0]?.bytes === 'one two' && fresh.landed[0].how === 'stop' && fresh.on.calls[0] === 'begin n1', fresh.on.calls);
  check('…and nothing of it stays on the phone', ph.rows.size === 0 && !m.s.get().length, [...ph.rows.keys()]);
  m = mac(); m.road.begin = async () => { m.on.calls.push('html'); return { status: 404 }; }; m.T('t1'); await settle();
  check('a 404 that is not the app’s own says nothing about the talk: tried again', m.s.get()[0].trouble === 'busy');

  // ---- a recording made elsewhere, picked on the page
  const kind = (name: string, type = '', size = 9) => { const k = kindOf({ name, type, size }); return 'ext' in k ? k.ext : k.error; };
  check('a file is what its name says, or else its type', ['New Recording 7.m4a', 'A.MP3', 'b.wav', 'c.m4a.mp4'].map((n) => kind(n)).join() === 'm4a,mp3,wav,m4a' && kind('memo', 'audio/x-m4a') === 'm4a' && kind('memo', 'audio/mpeg') === 'mp3');
  check('…refused before it is sent, with what to do: a video, another kind, an empty one, one that is too large', /^That is a video/.test(kind('IMG_1.MOV', 'video/quicktime')) && /m4a, mp3 and wav work/.test(kind('a.ogg', 'audio/ogg')) && /nothing in that file\. Save it/.test(kind('a.m4a', '', 0)) && /no ending.*Give it its own/.test(kind('memo 1.5 of July')) && /has 201 MB.*200 at most.*Cut it in two/.test(kind('a.wav', '', 200 * 1024 * 1024 + 1)));
  const memo = 'x'.repeat(1024 * 1024) + 'the end';
  const cuts = await piecesOf(new Blob([memo], { type: 'audio/mpeg' }), 80);
  check('…read in pieces, all of it, each with how far it goes', cuts.length === 2 && (await new Blob(cuts.map((p) => p.blob)).text()) === memo && cuts[0].upTo < 80 && cuts[1].upTo === 80 && cuts[1].blob.type === 'audio/mpeg', cuts.map((p) => p.upTo));
  ph = phone(); one = ph.tab(); m = mac(one.kept()); m.on.asleep = true; await settle();
  void m.s.bring({ take: 'f1', ext: 'mp3', language: 'en', file: true, ended: { how: 'stop', seconds: 80 }, pieces: cuts }); await settle(); one.close();
  two = mac(ph.tab().kept()); await settle(); await pass(1);
  check('…its page was closed before the Mac had it: the next one sends all of it, and says that it is a file', two.landed[0]?.bytes === memo && two.landed[0].how === 'stop' && two.on.calls[0] === 'begin f1 file mp3', two.on.calls);
  const half: Sending = { take: 'f', ext: 'mp3', language: 'en', saved: 40, file: true, ended: { how: 'stop', seconds: 80, url: '' } };
  check('…how far it is: said of a file, where it is known', farOf(half) === ' 50%' && farOf({ ...half, file: undefined }) === '' && farOf({ ...half, ended: { ...half.ended!, seconds: 0 } }) === '' && [0, 91].every((seconds) => lastWords({ take: 'P01-1', seconds, how: 'stop', file: true }, { phase: 'idle' } as never, talk({ parts: [part(1)] }), [])?.text === 'Part 1 is saved, 1:00.'));

  // ---- the answer to "which one counts"
  ph = phone(); const chooses = ph.tab().kept(); await chooses.wish({ part: 'P01', id: 'P01-4' }); await chooses.wish({ part: 'P01', id: 'P01-5' });
  check('kept on the phone until the Mac has heard it, the last one of a part', JSON.stringify(await ph.tab().kept().wishes()) === JSON.stringify([{ part: 'P01', id: 'P01-5' }]));
  await ph.tab().kept().unwish('P01'); check('…and then gone', ph.rows.size === 0);

  // ---- what the page says
  const s = (p: Partial<Sending>): Sending => ({ take: 'x', ext: 'm4a', language: 'en', saved: 0, ...p });
  const ended = { how: 'stop' as const, seconds: 5, url: 'blob:x' };
  check('the count: what counts, with what is on its way', countWords(talk({ parts: [part(1, { seconds: 185 }), part(2, { out: true }), part(3, { seconds: 335 })] }), [s({ ended }), s({ take: 'P01-1', ended }), s({ take: 'y', part: 'P03', ended })]) === '3 parts, 8:45', countWords(talk({ parts: [part(1)] }), []));
  check('…and with nothing', countWords(talk(), [s({})]) === 'Nothing recorded yet');
const away = s({ trouble: 'away' });
  check('trouble while it records: it goes on, and where the sound is', troubleWords([away], true) === 'Recording goes on. Your Mac doesn’t answer. What you say is kept on this phone.' && troubleWords([{ ...away, loose: true }], true) === 'Recording goes on. Your Mac doesn’t answer. Keep this page open until it’s saved.');
  check('…and after', /kept on this phone, and goes up when this page is open/.test(troubleWords([away], false)!) && /Keep this page open/.test(troubleWords([{ ...away, loose: true }], false)!) && troubleWords([s({ trouble: 'refused' }), s({})], true) === undefined);
  check('the browser stores nothing: the page has to stay open, also with the Mac there', troubleWords([s({ loose: true })], true) === 'Keep this page open until it’s saved.');
  const idle = { phase: 'idle' as const };
  const none: Sending[] = [];
  const says = (last: Parameters<typeof lastWords>[0], view = talk(), sending = none) => lastWords(last, idle, view, sending)?.text;
  const cut = { take: 'P01-1', seconds: 252.4, how: 'cut' as const };
  check('cut off, and not on the Mac yet: when, and nothing about kept', says(cut, talk(), [s({ take: 'P01-1', ended })]) === 'Your phone stopped the recording at 4:12.' && says(cut) === 'Your phone stopped the recording at 4:12.');
  check('…the Mac has an earlier end of it, and the rest is still here: the same', says(cut, talk({ parts: [part(1, { seconds: 252 })] }), [s({ take: 'P01-1', ended })]) === 'Your phone stopped the recording at 4:12.');
  check('…on the Mac: kept', says(cut, talk({ parts: [part(1, { seconds: 252.2 })] })) === 'Your phone stopped the recording at 4:12. Everything up to there is kept.');
  check('…the last piece never came: up to where it is kept', says({ ...cut, seconds: 14.2 }, talk({ parts: [part(1, { seconds: 10.05 })] })) === 'Your phone stopped the recording at 0:14. It is kept up to 0:10.');
  const kept = (seconds: number, has?: number) => says({ ...cut, away: seconds }, talk({ parts: has ? [part(1, { seconds: has })] : [] }));
  check('…silenced for so long that it did not go on: where, for how long, and what to press', kept(2520, 252.2) === 'Your phone switched the microphone off at 4:12, for 42 minutes, so the recording ended there. Everything up to there is kept. Press Go on to talk on.' && /for 1 hour and 5 minutes, so/.test(kept(3900)!) && /for 2 hours, so/.test(kept(7190)!), kept(2520, 252.2));
  const beside = (seconds: number) => talk({ parts: [part(2, { others: [recording('P02-2', { take: 'x', seconds })] })] });
  check('…recorded again and cut off: where it is, and how much', says({ take: 'x', seconds: 40, how: 'cut' }, beside(40))!.endsWith('It is kept under part 2, where the other one still counts.') && says({ take: 'x', seconds: 40, how: 'cut' }, beside(30))!.endsWith('kept under part 2, up to 0:30, where the other one still counts.'));
  // ---- the screen goes dark
  const hole = [{ at: 27, seconds: 73 }]; const guess = [{ at: 27, seconds: 73, guess: true as const }];
  check('what the phone kept from us: where, how long, and what to do', holeWords(hole) === 'Your phone switched the microphone off at 0:27, for 1:13. Say that bit again.' && holeWords(undefined) === undefined && /seems to have switched the microphone off at 0:27, for about 1:13/.test(holeWords(guess)!));
  const many = [2, 40, 3, 5, 60, 2].map((seconds, i) => ({ at: i * 100, seconds }));
  check('…of many the longest few', holeWords(many) === 'Your phone switched the microphone off at 1:40, for 0:40, and at 5:00, for 0:05, and at 6:40, for 1:00, and 3 more times. Say that again.', holeWords(many));
  check('…a guess that the Mac proves wrong is not said, and what an event told is', holeWords(guess, 100, 173) === undefined && !!holeWords(guess, 100, 100.2) && !!holeWords(hole, 100, 173));
  check('…it went on by itself, as a new part', /took the microphone away for 1:13\. This is a new part, and it records/.test(gapWords({ at: 27, since: 0, seconds: 73 })));
  const phoneSaw = (p: Partial<Seen>): Seen => ({ by: '', seconds: 100, hidden: [[20, 80]], muted: [], still: [], lock: [[0, 'on']], dark: { pieces: 10, bytes: 820_000 }, bytes: 1_400_000, end: 'stop', ...p });
  check('a phone that goes on in the dark is known by what it did', darkWorks(phoneSaw({})) === true && darkWorks(phoneSaw({ muted: [[20, 81]] })) === false && darkWorks(phoneSaw({ dark: { pieces: 1, bytes: 60_000 } })) === false && darkWorks(phoneSaw({ still: [[21, 79]] })) === false);
  check('…too short out of sight, or never: it proves nothing', darkWorks(phoneSaw({ hidden: [[20, 30]] })) === undefined && darkWorks(phoneSaw({ hidden: [] })) === undefined && darkWorks(phoneSaw({ hidden: [], muted: [[3, 9]] })) === undefined);
  check('…and whether it gives the screen lock', lockGiven(phoneSaw({})) === true && lockGiven(phoneSaw({ lock: [[0, 'refused: NotAllowedError']] })) === false && lockGiven(phoneSaw({ lock: [] })) === undefined);
  const at = 1_800_000_000_000;
  check('it goes on by itself only for the one who was just talking: within two minutes, and three times since a tap', goesOnAlone(at, at + 500, 0) && goesOnAlone(at, at + 119_000, 2) && !goesOnAlone(at, at + 3 * 3_600_000, 0) && !goesOnAlone(at, at + 121_000, 0) && !goesOnAlone(at, at + 500, 3) && !goesOnAlone(at, at - 1000, 0));
  const long = (has: number) => says({ take: 'P01-1', seconds: 504.9, how: 'stop' }, talk({ parts: [part(1, { seconds: has })] }));
  check('a long part, and clocks a little out of step: nothing is missing', long(503.2) === 'Part 1 is saved, 8:24.' && /only 8:20 of 8:24/.test(long(500.9)!));
  const screen = (known: Parameters<typeof screenWords>[0], dims?: boolean, can?: boolean) => screenWords(known, dims, can)?.text;
  check('the screen, before: nothing, unless this phone could not keep it on, or can not', screen({}) === undefined && screen({ lock: true }) === undefined && /Auto-Lock, Never/.test(screen({ lock: false })!) && /Auto-Lock/.test(screen({}, undefined, false)!) && screen({ lock: false, dark: true }) === undefined);
  check('…while it records: fine to go dark only where that was so', screen({ dark: true }, false) === 'You can let the screen go dark: the recording goes on.' && /That’s fine/.test(screen({ dark: true }, true)!) && /Auto-Lock/.test(screen({ dark: false }, true)!) && /Don’t lock/.test(screen({}, false)!));
  const old = { part: 'P02', n: 2, id: 'P02-1', seconds: 60 };
  const never = { take: 'x', seconds: 2, how: 'stop' as const, old, never: true as const };
  check('called off: the old one stays, and where the new one is', says(never) === 'Part 2 stays as it was.' && says(never, beside(2)) === 'Part 2 stays as it was. The new one, 0:02, is kept under it.');
  const ask = { take: 'x', seconds: 2, how: 'stop' as const, old, ask: true as const };
  check('much shorter than the old one: asked, once it is on the Mac', askWhich(ask, beside(2), none)?.text === 'The new one is 0:02, and the old one 1:00. Which one do you want?' && askWhich(ask, beside(2), none)?.id === 'P02-2' && !askWhich(ask, beside(2), [s({ ended })])?.id && !askWhich({ ...ask, ask: undefined }, beside(2), none));
  check('…one it can not use: no page has to stay open for it', !/open until/.test(unsentWords([s({ ended, trouble: 'refused', last: true })])!));
  check('the list of talks: what of one is only here', unsentWords([]) === undefined && unsentWords([s({ ended }), s({ ended })]) === '0:10 of it is not on your Mac yet. It’s kept on this phone, and goes up from here.' && /Keep this page open/.test(unsentWords([s({ ended, loose: true })])!) && /^Something/.test(unsentWords([s({})])!));
  const [full, stop] = [{ ...cut, how: 'full' as const, seconds: 1800 }, { ...cut, how: 'stop' as const, seconds: 60 }];
  check('full: kept only when it is', says(full) === 'This part is full.' && says(full, talk({ parts: [part(1, { seconds: 1800 })] })) === 'This part is full, and kept.');
  check('saved: only when all of it is', says(stop) === undefined && says(stop, talk({ parts: [part(1)] }), [s({ take: 'P01-1', ended })]) === undefined && says(stop, talk({ parts: [part(1)] })) === 'Part 1 is saved, 1:00.' && says({ ...stop, seconds: 90 }, talk({ parts: [part(1)] })) === 'Part 1 is saved, but only 1:00 of 1:30 is in it. Listen to it.');
  check('a part is called by its number and not by its id', says(stop, talk({ parts: [part(1, { part: 'P04', n: 3 })] })) === 'Part 3 is saved, 1:00.' && says(never, talk({ parts: [part(2, { part: 'P02', n: 1, others: [recording('P02-2', { take: 'x', seconds: 2 })] })] }))!.startsWith('Part 1 stays'));
  check('too short, and nothing came', /too short/.test(lastWords(undefined, { ...idle, problem: 'silent' }, talk(), none)!.text) && /before anything could be kept/.test(lastWords(undefined, { ...idle, problem: 'cut' }, talk(), none)!.text));
  const done = talk({ done: true, parts: [part(1), part(2)] });
  check('done: no text is promised while nobody writes one', doneWords(done, none, 0) === 'It’s all safe on your Mac. Go back to the chat and say you’re done.');
  for (const [what, held] of [['on its way', s({ ended })], ['the Mac away', s({ ended, trouble: 'away' })], ['refused', s({ ended, trouble: 'refused', last: true })]] as const) {
    check(`…something is only in the page (${what}): not safe, not written down, and nobody is sent to the chat`, [done, { ...done, complete: true }].every((v) => /^Not everything is on your Mac yet/.test(doneWords(v, [held], 0)) && !/safe|chat|written/.test(doneWords(v, [held], 0))) && !onMac([held]) && !/afterwards/.test(beforeDone([held], 0)));
  }
  check('…one could not be written down: safe, and what to press', /safe on your Mac\. Not all of it is written down: press Try again/.test(doneWords(talk({ done: true, parts: [part(1, { state: 'written' }), part(2, { state: 'failed' })] }), none, 0)));
  check('…another tab of this phone has something: not safe, not written down, and what to do', [done, { ...done, complete: true }].every((v) => doneWords(v, none, 1) === 'A recording is still in another tab of this page. Open that tab, or close it.') && beforeDone(none, 1) === doneWords(done, none, 1) && !allOnMac(none, 1));
  check('…nobody has looked yet: not safe either', !/safe|chat/.test(doneWords(done, none, undefined)) && !allOnMac(none, undefined) && allOnMac(none, 0));
  check('…or another tab still records', /still on its way/.test(doneWords({ ...done, coming: [{ take: 'z', part: 'P03', n: 3, at: '', bytes: 5 }] }, none, 0)));
  check('…how far it is, and that all is there', /writing it down: 1 of 2 parts/.test(doneWords(talk({ done: true, parts: [part(1, { state: 'written' }), part(2, { state: 'waits' }), part(3, { out: true })] }), none, 0)) && /^All written down/.test(doneWords(talk({ done: true, complete: true }), none, 0)));
  console.log(`\n${checks} checks passed`);
}

main().then(() => process.exit(0), (e: unknown) => { console.error(e); process.exit(1); });
