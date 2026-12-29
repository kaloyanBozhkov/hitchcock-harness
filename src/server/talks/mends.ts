// Words that Whisper misheard, put right by the owner (#252): a name, mostly. A mend stands in page.json, at its recording: which of Whisper's
// words, what stood there, and what was said. Whisper's own words and the recording are never touched, so it can always be taken back; and
// where other words stand now than the ones it was made for, it says nothing (the studio's talk.py mends_of). A part recorded again has none.
import { MEND_LETTERS, type TalkActs } from '@/lib/talk';
import { asRecord, asString } from '../films/util';
import { readText, TalkRefused } from './files';
import { counting, type Held, type Mend, type PageFile } from './store';

/** One press can put a name right wherever it comes; a mend covers a few words at most. */
const MAX_CHANGES = 500;
const MAX_WORDS = 8;
type Change = TalkActs['mend']['changes'][number];

const wrong = () => new TalkRefused('That does not fit this talk. Look again.', 400);
const place = (x: unknown): x is number => typeof x === 'number' && Number.isInteger(x) && x >= 0;

/** What was typed, as it goes into a file and onto the page: one line, no signs that nobody sees. */
function textOf(x: unknown): string | undefined {
  if (x === undefined || x === null) return undefined;
  if (typeof x !== 'string') throw wrong();
  const text = x.normalize('NFC').replace(/[\p{Cc}\p{Cf}\p{Co}\p{Cs}\p{Zl}\p{Zp}]/gu, ' ').replace(/\s+/g, ' ').trim();
  if (!/[\p{L}\p{N}]/u.test(text)) throw new TalkRefused('Write what you said there.', 400);
  if ([...text].length > MEND_LETTERS) throw new TalkRefused(`That is too long for one place (${MEND_LETTERS} letters at most).`, 400);
  return text;
}

/** Whisper's words of a recording, as the studio's talk.py keeps them. */
async function rawWords(t: Held, id: string, language: string): Promise<string[]> {
  let d: Record<string, unknown> | undefined;
  try { d = asRecord(JSON.parse((await readText(t.dir, `recordings/${id}.stt.json`)) ?? '')); } catch (e) { if (!(e instanceof SyntaxError)) throw e; }
  if (d?.language !== language || !Array.isArray(d.words)) throw new TalkRefused('This part is not written down yet.', 409);
  return d.words.map((w) => asString(asRecord(w)?.text) ?? '');
}

/** The page with these places put right, or as they were heard (`text` left out). All of them or none. */
export async function mended(t: Held, page: PageFile, input: Record<string, unknown>): Promise<{ page: PageFile; note: string }> {
  const changes = input.changes as Change[];
  if (!Array.isArray(changes) || !changes.length || changes.length > MAX_CHANGES) throw wrong();
  const raw = new Map<string, string[]>();
  let next = page;
  for (const c of changes) {
    const p = next.parts.find((x) => x.part === c?.part);
    if (!p) throw new TalkRefused('There is no such part.', 404);
    const r = counting(p);
    // another recording counts since the page looked
    if (r.id !== c.id) throw new TalkRefused('This page changed in another tab. Look again.', 409, { stale: true });
    const words = raw.get(r.id) ?? await rawWords(t, r.id, r.language);
    raw.set(r.id, words);
    const { from, to } = c;
    if (!place(from) || !place(to) || from > to || to >= words.length || to - from >= MAX_WORDS) throw wrong();
    const text = textOf(c.text);
    const was = words.slice(from, to + 1).join(' ');
    // a new one takes the place of whatever it lies over. One that says the same as Whisper is a yes: that word is sure from then on
    const mends: Mend[] = [...(r.mends ?? []).filter((m) => m.to < from || m.from > to), ...(text === undefined ? [] : [{ from, to, was, text }])].sort((a, b) => a.from - b.from);
    next = { ...next, parts: next.parts.map((x) => (x.part === p.part ? { ...x, recordings: x.recordings.map((y) => (y.id === r.id ? { ...y, mends: mends.length ? mends : undefined } : y)) } : x)) };
  }
  // never what was said: this goes into the app's log
  return { page: next, note: `${[...new Set(changes.map((c) => c.part))].join(', ')}: ${changes.length} place${changes.length === 1 ? '' : 's'} put right or taken back` };
}
