// How a recording gets to the Mac while it runs: in pieces, in order, from what the Mac says it has (src/lib/talk.ts). Not React, and the
// road to the Mac is handed in, so that each way it can go wrong is tested without one (scripts/talk-page-test.ts).
//
//   begin ─→ piece, piece, … ─→ (it ends) ─→ end ─→ landed: the talk has it, and the page lets go of the sound
//     ↑          │  no answer (asleep, no connection, an answer that got lost): the same again, after a while, for as long as it takes
//     │          │  a gap: on from what the Mac has · no room, or too many on their way: said, and tried again
//     └── 410 ───┘  closed meanwhile, or ended and there is more: begun again under its own id, and on from what is there
//
// A recording is held here in whole until the talk has all of it, also one the Mac refuses; the last one a while longer, since a phone
// that was locked may hand over its last piece after the end. One at a time, in the order they were recorded, so that the parts come
// in that order. It is kept in the browser's storage as well (kept.ts), beside the sending and never in its way: a write that fails, or hangs,
// makes it `loose`, and the page has to stay open.
import type { BeginBody, EndBody, Seen, TalkView } from '@/lib/talk';
import type { Kept, KeptPiece, Left } from './kept';

/** What came back: `status` 0 when nothing did. */
export interface Reply { status: number; have?: number; view?: TalkView; error?: string }
export interface Road {
  begin: (b: BeginBody) => Promise<Reply>;
  piece: (take: string, offset: number, bytes: Blob) => Promise<Reply>;
  end: (b: EndBody) => Promise<Reply>;
}
/** away: the Mac does not answer · room: its disk is full · busy: not now, `why` says it · refused: it had all of this one and can't use it,
 *  so only more of it, or a press, tries again · gone: the talk is not there any more; so does a new page. With any other, it is tried again by
 *  itself for as long as the page has it. */
export type Trouble = 'away' | 'room' | 'busy' | 'refused' | 'gone';
const FINAL: ReadonlySet<Trouble | undefined> = new Set<Trouble>(['refused', 'gone']);
/** A recording that is not with the Mac yet. */
export interface Sending extends BeginBody {
  /** The Mac has it up to this second. */
  saved: number;
  trouble?: Trouble;
  why?: string;
  /** It is in this page only, and lost with it: the browser's storage did not take it. */
  loose?: true;
  /** No piece of it is to come any more, as far as the phone says. */
  last?: true;
  /** It is over: how, how long it is, and its address in this page, to listen to it. */
  ended?: { how: EndBody['how']; seconds: number; url: string; /** What the phone did meanwhile. */ seen?: Seen };
}

/** The most in one request, and the least: one that does not get through is halved for the next, and one that does is doubled. */
export const SLICE = 256 * 1024;
export const SMALLEST = 16 * 1024;
const AWAY_MS = [1000, 2000, 4000, 8000];
const LATER_MS = 10_000;
/** A write to the browser's storage that takes longer counts as none, until it is done. */
const WRITE_MS = 5000;

interface Held { is: Sending; blobs: Blob[]; bytes: number; /** The second up to which so many bytes have it. */ marks: { bytes: number; upTo: number; at: number }[]; begun: boolean; have: number; /** How many bytes it had when the Mac did not know it the last time. */ lostAt?: number; /** It was turned away, and the others go first for a while. */ rests?: true; /** Writes to the browser's storage that take too long. */ slow: number; /** One failed. */ torn?: true; /** The Mac knows that it is `spare`. */ told?: true }

/** A recording on its way from one talk to another. */
export interface Moved { take: string; ext: BeginBody['ext']; language: BeginBody['language']; /** Made elsewhere. */ file?: true; ended: Pick<NonNullable<Sending['ended']>, 'how' | 'seconds'>; pieces: KeptPiece[] }

const bodyOf = ({ is: { take, ext, language, part, spare, file } }: Held): BeginBody => ({ take, ext, language, ...(part ? { part } : {}), ...(spare ? { spare } : {}), ...(file ? { file } : {}) });

/** The page's addresses for its sound. */
export interface Addresses { make: (b: Blob) => string; letGo: (url: string) => void }

export function createSending(road: Road, { make, letGo }: Addresses, kept?: Kept) {
  const held = new Map<string, Held>();
  /** Let go of, and there again when a piece still comes: the last one that landed or had nothing in it, and whatever the owner removed. */
  const past = new Map<string, Held>();
  let landed: string | undefined;
  const putBy = (h: Held) => {
    held.delete(h.is.take);
    past.set(h.is.take, { ...h, slow: 0, torn: undefined, is: { ...h.is, ended: undefined, trouble: undefined, why: undefined, loose: undefined } });
    kept?.out(h.is.take).catch(() => undefined);
  };
  const letLand = (h: Held) => {
    if (landed) past.delete(landed);
    landed = h.is.take;
    putBy(h);
  };
  let shown: readonly Sending[] = [];
  const listeners = new Set<() => void>();
  const landings = new Set<(v: TalkView) => void>();
  const show = () => { shown = [...held.values()].map((h) => h.is); listeners.forEach((f) => f()); };
  const change = (h: Held, p: Partial<Sending>) => {
    if ((Object.keys(p) as (keyof Sending)[]).every((k) => h.is[k] === p[k])) return;
    h.is = { ...h.is, ...p };
    show();
  };

  /** A write to the browser's storage; what does not get there is said. */
  const tear = (h: Held) => { h.torn = true; change(h, { loose: true }); };
  const guard = (h: Held, write: Promise<void> | undefined) => {
    const fail = () => tear(h);
    if (!write) { fail(); return; }
    let slow = false;
    const late = setTimeout(() => { slow = true; h.slow++; change(h, { loose: true }); }, WRITE_MS);
    void write.then(() => { if (slow && !--h.slow && !h.torn) change(h, { loose: undefined }); }, fail).finally(() => clearTimeout(late));
  };
  const keepPiece = (h: Held, i: number) => guard(h, kept?.piece(h.is.take, { blob: h.blobs[i], upTo: h.marks[i].upTo, at: h.marks[i].at }));

  let going = false;
  let misses = 0;
  let slice = SLICE;
  let skip: (() => void) | undefined;
  const pause = (ms: number) => new Promise<void>((done) => {
    const over = () => { clearTimeout(t); skip = undefined; done(); };
    const t = setTimeout(over, ms);
    skip = over;
  });

  /** Says what stands in the way, and waits. `all`: the Mac had the whole recording. */
  async function trouble(h: Held, r: Reply, all = false): Promise<void> {
    if (r.status === 507) { change(h, { trouble: 'room', why: r.error }); await pause(LATER_MS); return; }
    if (r.status === 409) { change(h, { trouble: 'busy', why: r.error }); await pause(LATER_MS); return; }
    if (r.status >= 400 && r.status < 500 && r.status !== 408 && r.status !== 429) {
      if (all && r.status === 422) { change(h, { trouble: 'refused', why: r.error }); return; }
      // the app's own words: an address that an app of another day doesn't know says nothing about the talk
      if (r.status === 404 && r.error) { change(h, { trouble: 'gone', why: r.error }); return; }
      change(h, { trouble: 'busy', why: r.error });
      h.rests = true;
      setTimeout(() => { h.rests = undefined; void go(); }, LATER_MS);
      return;
    }
    // the first miss may be one lost answer: it is said from the second on
    if (misses > 0) change(h, { trouble: 'away', why: undefined });
    await pause(AWAY_MS[Math.min(misses++, AWAY_MS.length - 1)]);
  }

  /** It was called off, and the Mac is to hear of it before anything else of it. */
  const untold = (h: Held): boolean => !!h.is.spare && !h.told;
  /** The next thing to say to the Mac about this one; undefined while there is nothing. */
  function next(h: Held): (() => Promise<Reply>) | undefined {
    const { take, ended } = h.is;
    if (!h.begun || untold(h)) return () => road.begin(bodyOf(h));
    const at = h.have;
    if (at < h.bytes) return () => road.piece(take, at, new Blob(h.blobs).slice(at, at + slice));
    return ended && (() => road.end({ take, bytes: h.bytes, how: ended.how, ...(ended.seen ? { seen: ended.seen } : {}) }));
  }

  async function step(h: Held, say: () => Promise<Reply>): Promise<void> {
    const { begun, have: had, bytes, is: { ended } } = h;
    const tells = !begun || untold(h);
    const sound = !tells && had < bytes;
    const { spare } = h.is;
    const r = await say().catch((): Reply => ({ status: 0 }));
    if (sound && !r.status) slice = Math.max(SMALLEST, slice / 2);
    else if (sound && r.status === 200 && r.have === had + slice) slice = Math.min(SLICE, slice * 2);
    const ok = r.status >= 200 && r.status < 300;
    if (ok && r.view) {
      if (!r.view.parts.some((p) => [p, ...(p.others ?? [])].some((x) => x.take === h.is.take))) { await trouble(h, { status: 0 }); return; }
      misses = 0;
      if (h.bytes > bytes) return;                          // more of it came meanwhile
      const url = h.is.ended?.url;
      letLand(h);
      show();
      landings.forEach((f) => f(r.view!));
      if (url) letGo(url);
      return;
    }
    if (r.status === 410 && begun) {
      const still = h.lostAt === had;
      Object.assign(h, { begun: false, have: 0, lostAt: had });
      change(h, { saved: 0 });
      if (still) await trouble(h, { status: 0 });           // begun again, and unknown all the same: not at once for ever
      return;
    }
    if ((ok || r.status === 409) && r.have !== undefined) {
      h.begun = true;
      if (tells && spare) h.told = true;
      h.have = Math.max(0, Math.min(r.have, h.bytes));
      // an answer that brings nothing on is as good as none: it would be asked for ever, at once
      if (!tells && h.have === had) { await trouble(h, { status: 0 }); return; }
      misses = 0;
      change(h, { trouble: undefined, why: undefined, saved: h.marks.reduce((s, m) => (m.bytes <= h.have ? Math.max(s, m.upTo) : s), 0) });
      return;
    }
    // what came while the Mac looked at it is not refused with it
    await trouble(h, ok ? { status: 0 } : r, !!ended && begun && had >= bytes && h.bytes === bytes);
  }

  async function go(): Promise<void> {
    if (going) return;
    going = true;
    try {
      for (;;) {
        // one that runs and has nothing new lets a late piece of an earlier one by
        const h = [...held.values()].find((x) => !FINAL.has(x.is.trouble) && !x.rests && next(x));
        if (!h) return;
        await step(h, next(h)!);
      }
    } finally { going = false; }
  }

  const fresh = (b: BeginBody): Held => ({ is: { ...b, saved: 0 }, blobs: [], bytes: 0, marks: [], begun: false, have: 0, slow: 0 });
  const add = (h: Held, blob: Blob, upTo: number, at: number) => {
    h.blobs.push(blob);
    h.bytes += blob.size;
    h.marks.push({ bytes: h.bytes, upTo, at });
  };
  /** What a closed page left goes up like any other. */
  const takeOver = ({ body, ended, pieces }: Left) => {
    const h = fresh(body);
    held.set(body.take, h);
    if (!pieces.length) { putBy(h); return; }
    pieces.forEach((p) => add(h, p.blob, p.upTo, p.at));
    h.is = { ...h.is, last: true, ended: { ...(ended ?? { how: 'cut', seconds: pieces.at(-1)!.at }), url: make(new Blob(h.blobs, { type: h.blobs[0].type })) } };
    show();
    void go();
  };
  /** Recordings of this talk that another tab of this phone holds; undefined until the first look. */
  let elsewhere: number | undefined = kept ? undefined : 0;
  const sees = (n: number) => { if (n !== elsewhere) { elsewhere = n; show(); } };
  let looking = false;
  async function look(): Promise<void> {
    if (!kept || looking) return;
    looking = true;
    // a storage that never answers has nothing to say
    const late = setTimeout(() => sees(elsewhere ?? 0), WRITE_MS);
    try { sees(await kept.look(takeOver, (take) => { const h = held.get(take); if (h) tear(h); })); } catch { sees(0); }
    clearTimeout(late);
    looking = false;
  }

  return {
    /** A recording runs. */
    begin: (b: BeginBody) => { const h = fresh(b); held.set(b.take, h); guard(h, kept?.begin(b)); show(); void go(); },
    /** More of it. `upTo`: with this it is there up to this second. `at`: the second it came. */
    piece: (take: string, blob: Blob, upTo: number, at = upTo) => {
      const was = past.get(take);
      if (was) {
        // it was let go of in the browser's storage, too
        past.delete(take);
        held.set(take, was);
        guard(was, kept?.begin(bodyOf(was)));
        was.blobs.forEach((_, i) => keepPiece(was, i));
      }
      const h = held.get(take);
      if (!h) return;
      add(h, blob, upTo, at);
      keepPiece(h, h.blobs.length - 1);
      if (h.is.trouble === 'refused') change(h, { trouble: undefined, why: undefined });
      void go();
    },
    /** It is over, and there was nothing in it so far. */
    drop: (take: string) => { const h = held.get(take); if (h) { letLand(h); show(); } },
    /** The phone has nothing more of it. */
    last: (take: string) => { const h = held.get(take); if (h) change(h, { last: true }); },
    /** The owner wants nothing more of it, as far as they have heard it. */
    remove: (take: string) => {
      const h = held.get(take);
      if (!h) return;
      putBy(h);
      show();
      if (h.is.ended) letGo(h.is.ended.url);
    },
    /** One of another talk comes here, under a new id, or one that was made elsewhere; over when it is stored, or can't be. */
    bring: async ({ take, ext, language, file, ended, pieces }: Moved): Promise<void> => {
      const h = fresh({ take, ext, language, ...(file ? { file } : {}) });
      held.set(take, h);
      pieces.forEach((p) => add(h, p.blob, p.upTo, p.at));
      h.is = { ...h.is, last: true, ended: { how: ended.how, seconds: ended.seconds, url: make(new Blob(h.blobs, { type: h.blobs[0]?.type })) } };
      const writes = [kept?.begin(bodyOf(h)), ...pieces.map((p) => kept?.piece(take, p)), kept?.end(take, { how: ended.how, seconds: ended.seconds })];
      writes.forEach((w) => guard(h, w));
      show();
      void go();
      await Promise.allSettled(writes);
    },
    /** All there is of one that has ended, for another talk. */
    whole: (take: string): Omit<Moved, 'take'> | undefined => {
      const h = held.get(take);
      return h?.is.ended && { ext: h.is.ext, language: h.is.language, ...(h.is.file ? { file: true as const } : {}), ended: h.is.ended, pieces: h.blobs.map((blob, i) => ({ blob, upTo: h.marks[i].upTo, at: h.marks[i].at })) };
    },
    look,
    elsewhere: () => elsewhere,
    /** It is not to take the old one's place, however long it is. */
    spare: (take: string) => {
      const h = held.get(take);
      if (!h || h.is.spare) return;
      change(h, { spare: true });
      guard(h, kept?.note(bodyOf(h)));
      void go();
    },
    /** That was all of it; said once more when a late piece came. */
    end: (take: string, { blob, ...how }: { how: EndBody['how']; seconds: number; blob: Blob; seen?: Seen }) => {
      const h = held.get(take);
      if (!h) return;
      const was = h.is.ended?.url;
      change(h, { ended: { ...how, url: make(blob) } });
      guard(h, kept?.end(take, how));
      if (was) letGo(was);
      void go();
    },
    /** Another go at one that was refused. */
    again: (take: string) => { const h = held.get(take); if (h) { change(h, { trouble: undefined, why: undefined }); void go(); } },
    /** The connection may be back: no more waiting. */
    nudge: () => { for (const h of held.values()) h.rests = undefined; if (skip) skip(); else void go(); },
    get: () => shown,
    subscribe: (f: () => void) => { listeners.add(f); return () => { listeners.delete(f); }; },
    /** The talk as it is with a recording that has just landed. */
    onLanded: (f: (v: TalkView) => void) => { landings.add(f); return () => { landings.delete(f); }; },
  };
}
export type Sender = ReturnType<typeof createSending>;
