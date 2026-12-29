// npx tsx scripts/talk-page-test.ts
// How a talk's recording gets from the page to the Mac (#247, src/components/talk/sending.ts), with a Mac stood in that answers as
// src/lib/talk.ts says: in order and byte for byte, a lost answer, a gap, a recording closed meanwhile (410), more of it after the end, the Mac away for minutes, no
// room, one it refuses, several one after the other. And what the page says about it (say.ts). The microphone is record-mic-test.ts's.
import { mock } from 'node:test';
import type { BeginBody, EndBody, TalkPart, TalkRecording, TalkView } from '../src/lib/talk';
import { countWords, doneWords, lastWords, troubleWords } from '../src/components/talk/say';
import { createSending, SLICE, type Reply, type Sending } from '../src/components/talk/sending';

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
const part = (n: number, p: Partial<TalkPart> = {}): TalkPart => ({ ...recording(`P0${n}-1`), part: `P0${n}`, language: 'en', state: 'kept', ...p });
const talk = (p: Partial<TalkView> = {}): TalkView => ({ slug: 'a', title: 'The jam jar', prompts: [], language: 'en', rev: 1, parts: [], coming: [], done: false, complete: false, room: true, ...p });

/** A Mac: it keeps bytes in order and says how many it has. */
function mac() {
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
    begin: (b: BeginBody) => answer(`begin ${b.take}${b.part ? ` ${b.part}` : ''}`, () => {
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
      if (on.refuse) return { status: 422, error: on.refuse };
      here.delete(b.take);
      landed.push({ take: b.take, bytes: h.bytes, how: b.how });
      return { status: 200, view: talk({ parts: [part(1, { take: b.take })] }) };
    })(),
  };
  const freed: string[] = [];
  const seen: TalkView[] = [];
  const s = createSending(road, (url) => freed.push(url));
  s.onLanded((v) => seen.push(v));
  const T = (take: string, more: Partial<BeginBody> = {}) => s.begin({ take, ext: 'm4a', language: 'en', ...more });
  const say = (take: string, text: string, upTo: number) => s.piece(take, new Blob([text]), upTo);
  const over = (take: string, how: EndBody['how'] = 'stop') => s.end(take, { how, seconds: 60, url: `blob:${take}` });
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
  check('…landed, byte for byte, and the page lets go of it', m.landed[0].bytes === 'one two three' && !m.s.get().length && m.freed.join() === 'blob:t1' && m.seen.length === 1);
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
  m.on.asleep = true; m.say('t1', '!', 12); await settle(); await pass(3); m.here.delete('t1'); m.on.asleep = false;
  check('…what was saved stays saved: the Mac kept what it closed', m.s.get()[0].saved === 9);
  await pass(9); m.over('t1'); await settle();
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
  m.say('t1', 'late', 9); m.s.end('t1', { how: 'cut', seconds: 9, url: 'blob:new' }); await settle();
  check('a late piece: begun again, on from what is there, and ended, while the next one records', m.on.calls.join() === 'piece t1 4,begin t1,piece t1 4,end t1 8 cut' && m.landed[1].bytes === 'one late' && m.s.get().map((x) => x.take).join() === 't2', m.on.calls);
  check('…and its addresses are given back', m.freed.includes('blob:t1') && m.freed.includes('blob:new'));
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

  // ---- several
  m = mac(); m.on.asleep = true;
  m.T('t1'); m.say('t1', 'a', 5); m.over('t1'); m.T('t2'); m.say('t2', 'b', 5); m.over('t2', 'cut'); m.T('t3'); m.say('t3', 'c', 5);
  await pass(60); m.on.asleep = false; await pass(9);
  check('three while the Mac was away: they land in the order they were said', m.landed.map((x) => `${x.take} ${x.bytes} ${x.how}`).join() === 't1 a stop,t2 b cut' && m.here.get('t3')!.bytes === 'c' && m.s.get().length === 1, m.landed);
  m = mac(); m.here.set = () => m.here;                                                          // a Mac that says yes and keeps nothing
  m.T('t1'); m.say('t1', 'one', 5); await settle();
  check('an answer that makes no sense is not asked for ever at once', m.on.calls.length < 4, m.on.calls.length);

  // ---- what the page says
  const s = (p: Partial<Sending>): Sending => ({ take: 'x', ext: 'm4a', language: 'en', saved: 0, ...p });
  const ended = { how: 'stop' as const, seconds: 5, url: 'blob:x' };
  check('the count: what counts, with what is on its way', countWords(talk({ parts: [part(1, { seconds: 185 }), part(2, { out: true }), part(3, { seconds: 335 })] }), [s({ ended }), s({ take: 'P01-1', ended }), s({ take: 'y', part: 'P03', ended })]) === '3 parts, 8:45', countWords(talk({ parts: [part(1)] }), []));
  check('…and with nothing', countWords(talk(), [s({})]) === 'Nothing recorded yet');
  check('trouble while it records, and after', /^Recording goes on\. Your Mac doesn’t answer: keep this page open\.$/.test(troubleWords([s({ trouble: 'away' })], true)!) && /goes up by itself/.test(troubleWords([s({ trouble: 'away' })], false)!) && troubleWords([s({ trouble: 'refused' }), s({})], true) === undefined);
  const idle = { phase: 'idle' as const };
  check('cut off: when, and that it is kept', lastWords({ take: 'x', seconds: 252.4, how: 'cut' }, { ...idle, problem: 'cut' }, talk())!.text === 'Your phone stopped the recording at 4:12. Everything up to there is kept.');
  check('…recorded again and cut off sooner: where it is', /kept under part 2, where the longer one still counts/.test(lastWords({ take: 'x', seconds: 40, how: 'cut', part: 'P02' }, idle, talk({ parts: [part(2, { others: [recording('P02-2', { take: 'x' })] })] }))!.text));
  check('full, saved, too short, never begun', lastWords({ take: 'x', seconds: 1800, how: 'full' }, idle, talk())!.text === 'This part is full, and kept.' && lastWords({ take: 'P01-1', seconds: 60, how: 'stop' }, idle, talk({ parts: [part(1)] }))!.text === 'Part 1 is saved, 1:00.' && lastWords({ take: 'x', seconds: 60, how: 'stop' }, idle, talk()) === undefined && /too short/.test(lastWords(undefined, { ...idle, problem: 'silent' }, talk())!.text) && /before anything/.test(lastWords(undefined, { ...idle, problem: 'cut' }, talk())!.text));
  check('a part with less of it is not called saved', lastWords({ take: 'P01-1', seconds: 90, how: 'stop' }, idle, talk({ parts: [part(1)] })) === undefined);
  check('done: no text is promised while nobody writes one', !/writ/.test(doneWords(talk({ done: true, parts: [part(1), part(2)] }))));
  check('…how far it is, and that all is there', /writing it down: 1 of 2 parts/.test(doneWords(talk({ done: true, parts: [part(1, { state: 'written' }), part(2, { state: 'waits' }), part(3, { out: true })] }))) && /^All written down/.test(doneWords(talk({ done: true, complete: true }))));
  console.log(`\n${checks} checks passed`);
}

main().then(() => process.exit(0), (e: unknown) => { console.error(e); process.exit(1); });
