// How a recording gets to the Mac while it runs: in pieces, in order, from what the Mac says it has (src/lib/talk.ts). Not React, and the
// road to the Mac is handed in, so that each way it can go wrong is tested without one (scripts/talk-page-test.ts).
//
//   begin ─→ piece, piece, … ─→ (it ends) ─→ end ─→ landed: the talk has it, and the page lets go of the sound
//     ↑          │  no answer (asleep, no connection, an answer that got lost): the same again, after a while, for as long as it takes
//     │          │  a gap: on from what the Mac has · no room, or too many on their way: said, and tried again
//     └── 410 ───┘  closed meanwhile: all of it again, under its own id
//
// A recording is held here in whole until it has landed, also one the Mac refuses. One at a time, in the order they were recorded,
// so that the parts come in that order.
import type { BeginBody, EndBody, TalkView } from '@/lib/talk';

/** What came back: `status` 0 when nothing did. */
export interface Reply { status: number; have?: number; view?: TalkView; error?: string }
export interface Road {
  begin: (b: BeginBody) => Promise<Reply>;
  piece: (take: string, offset: number, bytes: Blob) => Promise<Reply>;
  end: (b: EndBody) => Promise<Reply>;
}
/** away: the Mac does not answer · room: its disk is full · busy: not now, `why` says it · refused: it does not take this one, and only a press tries again. */
export type Trouble = 'away' | 'room' | 'busy' | 'refused';
/** A recording that is not with the Mac yet. */
export interface Sending extends BeginBody {
  /** The Mac has it up to this second. */
  saved: number;
  trouble?: Trouble;
  why?: string;
  /** It is over: how, how long it is, and its address in this page, to listen to it. */
  ended?: { how: EndBody['how']; seconds: number; url: string };
}

/** The most in one request: little enough for a slow connection to bring over before it is given up. */
export const SLICE = 256 * 1024;
const AWAY_MS = [1000, 2000, 4000, 8000];
const LATER_MS = 10_000;

interface Held { is: Sending; blobs: Blob[]; bytes: number; /** The second up to which so many bytes have it. */ marks: { bytes: number; upTo: number }[]; begun: boolean; have: number; /** What it had of it when it closed it, up to this second: that stays there. */ closed: number }

export function createSending(road: Road, letGo: (url: string) => void = () => undefined) {
  const held = new Map<string, Held>();
  let shown: readonly Sending[] = [];
  const listeners = new Set<() => void>();
  const landings = new Set<(v: TalkView) => void>();
  const show = () => { shown = [...held.values()].map((h) => h.is); listeners.forEach((f) => f()); };
  const change = (h: Held, p: Partial<Sending>) => {
    if ((Object.keys(p) as (keyof Sending)[]).every((k) => h.is[k] === p[k])) return;
    h.is = { ...h.is, ...p };
    show();
  };

  let going = false;
  let misses = 0;
  let skip: (() => void) | undefined;
  const pause = (ms: number) => new Promise<void>((done) => {
    const over = () => { clearTimeout(t); skip = undefined; done(); };
    const t = setTimeout(over, ms);
    skip = over;
  });

  /** Says what stands in the way, and waits. */
  async function trouble(h: Held, r: Reply): Promise<void> {
    if (r.status === 507) { change(h, { trouble: 'room', why: r.error }); await pause(LATER_MS); return; }
    if (r.status === 409) { change(h, { trouble: 'busy', why: r.error }); await pause(LATER_MS); return; }
    if (r.status >= 400 && r.status < 500 && r.status !== 408 && r.status !== 429) { change(h, { trouble: 'refused', why: r.error }); return; }
    // the first miss may be one lost answer: it is said from the second on
    if (misses > 0) change(h, { trouble: 'away', why: undefined });
    await pause(AWAY_MS[Math.min(misses++, AWAY_MS.length - 1)]);
  }

  /** The next thing to say to the Mac about this one; undefined while there is nothing. */
  function next(h: Held): (() => Promise<Reply>) | undefined {
    const { take, ext, language, part, ended } = h.is;
    if (!h.begun) return () => road.begin({ take, ext, language, ...(part ? { part } : {}) });
    const at = h.have;
    if (at < h.bytes) return () => road.piece(take, at, new Blob(h.blobs).slice(at, at + SLICE));
    return ended && (() => road.end({ take, bytes: h.bytes, how: ended.how }));
  }

  async function step(h: Held, say: () => Promise<Reply>): Promise<void> {
    const [begun, had] = [h.begun, h.have];
    const r = await say().catch((): Reply => ({ status: 0 }));
    const ok = r.status >= 200 && r.status < 300;
    if (ok && r.view) {
      misses = 0;
      held.delete(h.is.take);
      show();
      landings.forEach((f) => f(r.view!));
      if (h.is.ended) letGo(h.is.ended.url);
      return;
    }
    if (r.status === 410 && begun) {
      Object.assign(h, { begun: false, have: 0, closed: h.is.saved });
      if (!had) await trouble(h, { status: 0 });            // closed with nothing in it, again and again: not at once
      return;
    }
    if ((ok || r.status === 409) && r.have !== undefined) {
      h.begun = true;
      h.have = Math.max(0, Math.min(r.have, h.bytes));
      // an answer that brings nothing on is as good as none: it would be asked for ever, at once
      if (begun && h.have === had) { await trouble(h, { status: 0 }); return; }
      misses = 0;
      change(h, { trouble: undefined, why: undefined, saved: h.marks.reduce((s, m) => (m.bytes <= h.have ? Math.max(s, m.upTo) : s), h.closed) });
      return;
    }
    await trouble(h, ok ? { status: 0 } : r);
  }

  async function go(): Promise<void> {
    if (going) return;
    going = true;
    try {
      for (;;) {
        const h = [...held.values()].find((x) => x.is.trouble !== 'refused');
        const say = h && next(h);
        if (!say) return;
        await step(h, say);
      }
    } finally { going = false; }
  }

  return {
    /** A recording runs. */
    begin: (b: BeginBody) => { held.set(b.take, { is: { ...b, saved: 0 }, blobs: [], bytes: 0, marks: [], begun: false, have: 0, closed: 0 }); show(); void go(); },
    /** More of it. `upTo`: with this it is there up to this second. */
    piece: (take: string, blob: Blob, upTo: number) => {
      const h = held.get(take);
      if (!h) return;
      h.blobs.push(blob);
      h.bytes += blob.size;
      h.marks.push({ bytes: h.bytes, upTo });
      void go();
    },
    /** That was all of it. */
    end: (take: string, ended: NonNullable<Sending['ended']>) => { const h = held.get(take); if (h) { change(h, { ended }); void go(); } },
    /** Another go at one that was refused. */
    again: (take: string) => { const h = held.get(take); if (h) { change(h, { trouble: undefined, why: undefined }); void go(); } },
    /** The connection may be back: no more waiting. */
    nudge: () => { skip?.(); },
    get: () => shown,
    subscribe: (f: () => void) => { listeners.add(f); return () => { listeners.delete(f); }; },
    /** The talk as it is with a recording that has just landed. */
    onLanded: (f: (v: TalkView) => void) => { landings.add(f); return () => { landings.delete(f); }; },
  };
}
export type Sender = ReturnType<typeof createSending>;
