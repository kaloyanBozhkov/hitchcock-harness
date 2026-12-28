import { connection } from 'next/server';
import { isMock, mockFilms } from '@/fixtures/mock';
import { getRegistry } from '@/server/films/registry';
import { noteFilmGroups } from '@/server/films/groups';
import { notAnswering } from '@/server/films/optional';
import { workshopShown } from '@/server/workshop/view';
import { NewFilmError, parseNewFilm, startFilm } from '@/server/actions/newFilm';

// GET the films registry: FilmRef[] (each with a `more` side channel). When the studio folder is missing the
// list is empty and the header x-harness-drive says "not connected", so the UI can say so. x-harness-not-answering
// names the optional places (the final-cuts folders, the library) that are not answering: their last reading is shown.
// x-harness-workshop is there when the menu has the Workshop (workshop/view.ts workshopShown).
export async function GET(req: Request) {
  await connection();
  // the groups the page now shows are the baseline the notices' stream tells changes against (groups.ts)
  if (isMock()) { const films = mockFilms(); noteFilmGroups(films); return Response.json(films); }
  const fresh = new URL(req.url).searchParams.get('fresh') === '1';
  const reg = await getRegistry(fresh ? 0 : undefined);
  const quiet = notAnswering();
  const workshop = await workshopShown();
  return Response.json(reg.films, { headers: { 'x-harness-drive': reg.drive, ...(quiet.length ? { 'x-harness-not-answering': quiet.join(', ') } : {}), ...(workshop ? { 'x-harness-workshop': '1' } : {}), 'cache-control': 'no-store' } });
}

// POST {title, idea, ratio, code, budgetCredits, project?, voices?, elements?, upscale?, pending?, attachments?} → 201 {slug, film, cmd, output, attached}:
// an empty title (or the form's placeholder) is made from the idea first (titleMade: true in the answer);
// new_film.py makes assets/films/<slug>, the registry is rebuilt and the film's Alma gets her first message
// (the Idea page). `attachments` are the names the form's files were kept under in harness/uploads/.new/<pending>/
// (/api/films/new/upload); they are copied into the film's refs/ and named in that message.
// 400 a bad field · 409 the folder or the code is taken, or an attached file is gone · 503 the studio folder missing.
export async function POST(req: Request) {
  await connection();
  let body: Record<string, unknown>;
  try {
    body = (await req.json()) as Record<string, unknown>;
  } catch {
    return Response.json({ error: 'body must be JSON {title, idea, ratio, code, budgetCredits}' }, { status: 400 });
  }
  try {
    const r = await startFilm(parseNewFilm(body ?? {}));
    return Response.json({ slug: r.slug, title: r.title, titleMade: r.titleMade, code: r.code, cmd: r.cmd, output: r.output, film: r.film, attached: r.attached }, { status: 201, headers: { 'cache-control': 'no-store' } });
  } catch (e) {
    if (e instanceof NewFilmError) return Response.json({ error: e.message }, { status: e.status });
    return Response.json({ error: e instanceof Error ? e.message : String(e) }, { status: 500 });
  }
}
