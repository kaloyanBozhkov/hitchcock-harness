// What the talk page sends (src/lib/talk.ts has each body and answer, and what every status asks of the page).
// POST /api/talks/<slug>/begin, /piece and /end: a recording, while it runs (server/talks/pieces.ts).
// POST /api/talks/<slug>/out | language | use | again | done {…, rev}: a press → the page's new state.
import { connection } from 'next/server';
import { OFFSET_HEADER, PIECE_BYTES, TAKE_HEADER } from '@/lib/talk';
import { bodyOf, change, refuse } from '@/server/talks/answer';
import { TalkRefused } from '@/server/talks/files';
import { begin, done, end, piece, viewOf } from '@/server/talks/pieces';
import { press } from '@/server/talks/store';
import { writeAgain } from '@/server/talks/write';

type Input = Record<string, unknown>;
const pressed = (act: Parameters<typeof press>[1]) => async (slug: string, input: Input) => { await press(slug, act, input); return viewOf(slug); };
const ACTS: Record<string, (slug: string, input: Input) => Promise<unknown>> = {
  begin, end, out: pressed('out'), language: pressed('language'), use: pressed('use'),
  again: async (slug, input) => { await writeAgain(await press(slug, 'again', input), String(input.part)); return viewOf(slug); },
  done: async (slug, input) => { await done(slug, input); return viewOf(slug); },
};

async function pieceOf(slug: string, req: Request): Promise<unknown> {
  if (Number(req.headers.get('content-length') ?? 0) > PIECE_BYTES) throw new TalkRefused('That piece is too large (4 MB at most).', 413);
  const offset = req.headers.get(OFFSET_HEADER);
  const bytes = await req.arrayBuffer().catch(() => { throw new TalkRefused('That piece did not arrive whole.', 400); });
  return piece(slug, req.headers.get(TAKE_HEADER), /^\d{1,12}$/.test(offset ?? '') ? Number(offset) : NaN, new Uint8Array(bytes));
}

export async function POST(req: Request, { params }: RouteContext<'/api/talks/[slug]/[act]'>): Promise<Response> {
  await connection();
  const { slug, act } = await params;
  if (act === 'piece') return change(req, `${slug}, a piece`, () => pieceOf(slug, req));
  if (!Object.hasOwn(ACTS, act)) return refuse('There is nothing to press at this address.', 404);
  return change(req, `${slug}, ${act}`, async () => ACTS[act](slug, await bodyOf(req)));
}
