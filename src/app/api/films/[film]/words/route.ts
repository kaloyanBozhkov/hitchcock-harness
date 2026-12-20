// GET ?dirs=<take folder>|<take folder> → the word times of those takes ({words: {<folder>: [[start, end, text], …] |
// null}}, null when the take has none), from each take folder's stt.json (cut-check-files.ts, cached by file time and
// size). The Edit page asks for the takes a lay changed, to say the spoken lines it takes out of the film
// (components/edit/linesGone.ts). Read-only; folders relative to the film's folder, never outside it.
import { connection } from 'next/server';
import path from 'node:path';
import { isMock } from '@/fixtures/mock';
import { mockWords } from '@/fixtures/words';
import { loadWords } from '@/server/edit/cut-check-files';
import { errorResponse, NO_STORE, routeFilm } from '@/server/edit/http';

type Ctx = { params: Promise<{ film: string }> };
const MAX = 40;

export async function GET(req: Request, ctx: Ctx): Promise<Response> {
  await connection();
  const raw = new URL(req.url).searchParams.get('dirs') ?? '';
  const dirs = [...new Set(raw.split('|').map((d) => d.trim()).filter((d) => d && !path.isAbsolute(d) && !d.split('/').includes('..')))].slice(0, MAX);
  const slug = (await ctx.params).film;
  try {
    const got = isMock() ? new Map(dirs.map((d) => [d, mockWords(slug, d)])) : await loadWords((await routeFilm(slug)).dir, dirs);
    const words = Object.fromEntries(dirs.map((d) => { const w = got.get(d); return [d, w ? w.map((x) => [x.start, x.end, x.text]) : null]; }));
    return Response.json({ words }, { headers: NO_STORE });
  } catch (e) {
    return errorResponse(e);
  }
}
