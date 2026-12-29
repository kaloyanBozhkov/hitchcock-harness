// Sound that has not reached the Mac, kept in the browser's own storage until it has, so that it is there again when the page was closed
// or reloaded, or Safari threw it out. The storage and the locks are handed in, so that what happens when they refuse is tested without a
// browser (scripts/talk-page-test.ts).
// - A recording is one note (`take/…`) and its pieces (`piece/…`, in order, as plain bytes: a Blob in there is not safe in Safari). It goes in
//   while it runs, and out when the talk has all of it (sending.ts).
// - Whoever holds a recording holds its lock, and a tab that is closed lets go of it. So a page takes over only what nobody has, and knows
//   when another tab, perhaps asleep, still has something (`look`).
// - The answer to "which one counts" is kept in the same way until the Mac has heard it (`wish/…`).
// - What can't be written is said to the caller, and nothing more of that recording is written: what is there is its beginning, without a hole.
import type { BeginBody, EndBody, Seen } from '@/lib/talk';

/** What it needs of the browser's storage. */
export interface Shelf {
  /** Everything whose key begins so, in the order of the keys. */
  read: <T>(prefix: string) => Promise<T[]>;
  keys: (prefix: string) => Promise<string[]>;
  write: (key: string, value: unknown) => Promise<void>;
  /** Everything whose key begins so. */
  clear: (prefix: string) => Promise<void>;
}
/** Waits for the lock of that name, then has it until what `run` gives back is over. */
export type Lock = (name: string, run: () => Promise<void>) => Promise<void>;

interface Note { slug: string; body: BeginBody; at: number; ended?: { how: EndBody['how']; seconds: number; seen?: Seen } }
interface Bit { bytes: ArrayBuffer; upTo: number; at: number }
/** A piece, as it is handed on. `upTo`: with it the recording is there up to this second. `at`: the second it came. */
export interface KeptPiece { blob: Blob; upTo: number; at: number }
/** What a closed page left. Without `ended` it was cut off. */
export interface Left { body: BeginBody; ended?: Note['ended']; pieces: KeptPiece[] }

const TYPE: Record<BeginBody['ext'], string> = { m4a: 'audio/mp4', webm: 'audio/webm', mp3: 'audio/mpeg', wav: 'audio/wav' };
const noteKey = (slug: string, take: string): string => `take/${slug}/${take}`;
const bitsOf = (take: string): string => `piece/${take}/`;
const wishKey = (slug: string, part: string): string => `wish/${slug}/${part}/`;
/** This recording of the part is to count. */
export interface Wish { part: string; id: string }
/** A lock that nobody has is there well within this. */
const LOCK_MS = 250;

export function createKept(slug: string, shelf: Shelf, lock: Lock, now: () => number = Date.now) {
  /** What this page holds: its writes one after the other, and how to let go of its lock. */
  const mine = new Map<string, { note: Note; count: number; turn: Promise<void>; letGo: () => void; /** Its note is there. */ noted?: boolean; /** It is being taken out. */ over?: true }>();
  /** Locks that this page waits for. */
  const waiting = new Set<string>();

  /** From now on it is this page's; the promise is over when it lets go. */
  const hold = (note: Note, count: number, noted = false): Promise<void> => new Promise((over) => {
    const { take } = note.body;
    // a late piece may have brought it back meanwhile, under a new hold that waits for this one's lock
    const m = { note, count, noted, turn: Promise.resolve(), letGo: () => { if (mine.get(take) === m) mine.delete(take); over(); } };
    mine.set(take, m);
  });
  /** After the writes before it; when one of those failed, not at all. */
  const then = (take: string, write: (m: { note: Note; count: number; noted?: boolean }) => Promise<void>): Promise<void> => {
    const m = mine.get(take);
    if (!m) return Promise.reject(new Error('not kept here'));
    const turn = m.turn.then(() => write(m));
    turn.catch(() => undefined);
    m.turn = turn;
    return turn;
  };

  return {
    begin: (body: BeginBody): Promise<void> => {
      const note: Note = { slug, body, at: now() };
      const over = hold(note, 0);
      // the lock comes first: another tab that finds the note finds it held
      return then(body.take, async (m) => {
        await new Promise<void>((written, failed) => { lock(body.take, () => { shelf.write(noteKey(slug, body.take), note).then(written, failed); return over; }).catch(failed); });
        m.noted = true;
      });
    },
    piece: (take: string, { blob, upTo, at }: KeptPiece): Promise<void> => then(take, async (m) => {
      if (!m.noted) throw new Error('its beginning is gone');
      const bit: Bit = { bytes: await blob.arrayBuffer(), upTo, at };
      await shelf.write(`${bitsOf(take)}${String(m.count).padStart(6, '0')}`, bit);
      m.count++;
    }),
    /** What it is changed: the note says so from now on. */
    note: (body: BeginBody): Promise<void> => then(body.take, (m) => { m.note = { ...m.note, body }; return shelf.write(noteKey(slug, body.take), m.note); }),
    end: (take: string, ended: NonNullable<Note['ended']>): Promise<void> => then(take, (m) => { m.note = { ...m.note, ended }; return shelf.write(noteKey(slug, take), m.note); }),
    /** The Mac has it, or the owner wants nothing more of it: nothing of it stays here. */
    out: async (take: string): Promise<void> => {
      const m = mine.get(take);
      if (!m) return;
      m.over = true;
      await m.turn.catch(() => undefined);
      // the note last: without it nobody would look for the pieces
      try { await shelf.clear(bitsOf(take)); await shelf.clear(noteKey(slug, take)); } finally { m.letGo(); }
    },
    /** Looks at what is here of this talk. What a closed page left is handed over, at once or when its tab lets go; one of this page's that
     *  somebody deleted (the browser's data was cleared) is `lost`. How many another tab holds. */
    look: async (hand: (l: Left) => void, lost: (take: string) => void): Promise<number> => {
      const bits = await shelf.keys('piece/');
      const known = new Set((await shelf.keys('take/')).map((k) => k.split('/')[2]));
      for (const [take, m] of mine) if (m.noted && !m.over && !known.has(take)) { m.noted = false; lost(take); }
      const wants = (take: string, run: () => Promise<void>): void => {
        if (mine.has(take) || waiting.has(take)) return;
        waiting.add(take);
        void lock(take, () => { waiting.delete(take); return run(); }).catch(() => { waiting.delete(take); });
      };
      // pieces that nobody can join any more: their beginning went with the note
      new Set(bits.map((k) => k.split('/')[1])).forEach((take) => { if (!known.has(take)) wants(take, async () => { if (!(await shelf.keys('take/')).some((k) => k.endsWith(`/${take}`))) await shelf.clear(bitsOf(take)); }); });
      const notes = (await shelf.read<Note>(`take/${slug}/`)).sort((a, b) => a.at - b.at);
      const fresh = notes.filter(({ body: { take } }) => !mine.has(take) && !waiting.has(take));
      fresh.forEach(({ body: { take } }) => wants(take, async () => {
        const [note] = await shelf.read<Note>(noteKey(slug, take));
        if (!note) return;                                  // the other tab brought it to the Mac
        const pieces = await shelf.read<Bit>(bitsOf(take));
        const over = hold(note, pieces.length, true);
        hand({ body: note.body, ended: note.ended, pieces: pieces.map((b) => ({ blob: new Blob([b.bytes], { type: TYPE[note.body.ext] }), upTo: b.upTo, at: b.at })) });
        await over;
      }));
      if (fresh.length) await new Promise((r) => { setTimeout(r, LOCK_MS); });
      return notes.filter(({ body: { take } }) => waiting.has(take)).length;
    },
    /** What the owner chose, until the Mac has heard of it. */
    wish: (w: Wish): Promise<void> => shelf.write(wishKey(slug, w.part), w),
    wishes: (): Promise<Wish[]> => shelf.read<Wish>(`wish/${slug}/`),
    unwish: (part: string): Promise<void> => shelf.clear(wishKey(slug, part)),
  };
}
export type Kept = ReturnType<typeof createKept>;

/** The talks of which there is sound here. */
export const leftTalks = async (shelf: Shelf): Promise<string[]> => [...new Set((await shelf.keys('take/')).map((k) => k.split('/')[1]))];
