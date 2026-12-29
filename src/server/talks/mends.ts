// Words that Whisper misheard, put right by the owner (#252): a name, mostly. A mend stands in page.json, at its recording: which of Whisper's
// words and when it is said, what stood there, and what was said. Whisper's own words and the recording are never touched, so it can always be
// taken back. Written down again, a mend goes with its word (placed). A part recorded again has none.
import { MEND_LETTERS, type TalkActs } from '@/lib/talk';
import { asNumber, asRecord, asString } from '../films/util';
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

interface Raw { text: string; start: number; end: number }
/** Whisper's words of a recording, as the studio's talk.py keeps them, and when each is said. */
async function rawWords(t: Held, id: string, language: string): Promise<Raw[]> {
  let d: Record<string, unknown> | undefined;
  try { d = asRecord(JSON.parse((await readText(t.dir, `recordings/${id}.stt.json`)) ?? '')); } catch (e) { if (!(e instanceof SyntaxError)) throw e; }
  if (d?.language !== language || !Array.isArray(d.words)) throw new TalkRefused('This part is not written down yet.', 409);
  const times = Array.isArray(d.times) ? d.times : [];
  return d.words.map((x, i) => {
    const w = asRecord(x);
    const [start, end] = Array.isArray(times[i]) ? times[i] : [w?.start, w?.end];
    return { text: asString(w?.text) ?? '', start: asNumber(start) ?? 0, end: asNumber(end) ?? 0 };
  });
}

/** s: a word is still the one that was put right when it is said this near to there. */
const NEAR = 0.5;
const word = (s: string): string => s.split(/\s+/).map((x) => x.replace(/^[.,;:!?…\-–—"“”„'‘’«»()[\]]+|[.,;:!?…\-–—"“”„'‘’«»()[\]]+$/gu, '').toLowerCase()).join(' ');
const textOver = (words: Raw[], from: number, to: number): string => words.slice(from, to + 1).map((w) => w.text).join(' ');
/** Where the mends stand among the words there are now: the recording may have been written down again since. The studio's talk.py
 *  mends_of() does the same for the transcript. `gone`: their words are not there any more. */
function placed(mends: Mend[], words: Raw[]): { here: Mend[]; gone: Mend[] } {
  return [...mends].sort((a, b) => a.at - b.at).reduce<{ here: Mend[]; gone: Mend[] }>(({ here, gone }, m) => {
    const size = m.to - m.from;
    const off = (i: number) => Math.abs(words[i].start - m.at);
    const spots = words.flatMap((w, i) => (i > (here.at(-1)?.to ?? -1) && i + size < words.length && off(i) <= NEAR && word(textOver(words, i, i + size)) === word(m.was) ? [i] : []));
    if (!spots.length) return { here, gone: [...gone, m] };
    const from = spots.reduce((a, b) => (off(b) < off(a) ? b : a));
    return { here: [...here, { ...m, from, to: from + size, was: textOver(words, from, from + size) }], gone };
  }, { here: [], gone: [] });
}

/** The page with these places put right, or as they were heard (`text` left out). All of them or none. */
export async function mended(t: Held, page: PageFile, input: Record<string, unknown>): Promise<{ page: PageFile; note: string }> {
  const changes = input.changes as Change[];
  if (!Array.isArray(changes) || !changes.length || changes.length > MAX_CHANGES) throw wrong();
  const now = new Map<string, { words: Raw[]; here: Mend[]; gone: Mend[] }>();
  for (const c of changes) {
    const p = page.parts.find((x) => x.part === c?.part);
    if (!p) throw new TalkRefused('There is no such part.', 404);
    const r = counting(p);
    // another recording counts since the page looked
    if (r.id !== c.id) throw new TalkRefused('This page changed in another tab. Look again.', 409, { stale: true });
    const words = now.get(r.id)?.words ?? await rawWords(t, r.id, r.language);
    const { here, gone } = now.get(r.id) ?? placed(r.mends ?? [], words);
    const { from, to } = c;
    if (!place(from) || !place(to) || from > to || to >= words.length || to - from >= MAX_WORDS) throw wrong();
    const text = textOf(c.text);
    const [at, end] = [words[from].start, words[to].end];
    // a new one takes the place of whatever it lies over, and of one that lost its word there. One that says the same as Whisper is a yes:
    // that word is sure from then on
    now.set(r.id, {
      words,
      here: [...here.filter((m) => m.to < from || m.from > to), ...(text === undefined ? [] : [{ from, to, at, was: textOver(words, from, to), text }])].sort((a, b) => a.from - b.from),
      gone: gone.filter((m) => m.at < at - NEAR || m.at > end + NEAR),
    });
  }
  const mendsOf = (id: string): Mend[] | undefined => { const x = now.get(id)!; const all = [...x.here, ...x.gone].sort((a, b) => a.at - b.at); return all.length ? all : undefined; };
  const next = { ...page, parts: page.parts.map((p) => ({ ...p, recordings: p.recordings.map((r) => (now.has(r.id) ? { ...r, mends: mendsOf(r.id) } : r)) })) };
  // never what was said: this goes into the app's log
  return { page: next, note: `${[...new Set(changes.map((c) => c.part))].join(', ')}: ${changes.length} place${changes.length === 1 ? '' : 's'} put right or taken back` };
}
