// GET /api/record/<film> → RecordView (src/server/record/state.ts): what the record page shows, a Blender film's lines scene
// by scene; `sheet` is null while there is no list yet. 404 no such film · 409 not a Blender film · 422 a list that can't be
// read; each with its words for the page; 500 anything else, with what to do. A look also tells Alma of lines that were filed while nobody could tell her (send.ts), and has the lines that are in the owner's talk cut out of it (fromTalk.ts). The parameter is `slug`, not `film`: the app's frame takes a page with `film` in
// its address for one of that film's own.
import { connection } from 'next/server';
import { isMock } from '@/fixtures/mock';
import { BROKE } from '@/lib/broke';
import { tellLast } from '@/server/record/send';
import { RecordRefused } from '@/server/record/sheet';
import { cutFromTalk, recordView } from '@/server/record/state';

const fresh = { 'cache-control': 'no-store' };

export async function GET(_req: Request, { params }: RouteContext<'/api/record/[slug]'>): Promise<Response> {
  await connection();
  const { slug } = await params;
  if (isMock()) return Response.json({ error: 'The sample films have no lines to record.' }, { status: 404, headers: fresh });
  try {
    const view = await recordView(slug);
    void tellLast(slug);
    void cutFromTalk(slug).catch((e: unknown) => { if (!(e instanceof RecordRefused)) console.error(`[record page] ${slug}, its talk:`, e); });
    return Response.json(view, { headers: fresh });
  } catch (e) {
    if (e instanceof RecordRefused) return Response.json({ error: e.message }, { status: e.status, headers: fresh });
    console.error(`[record page] ${slug}:`, e);
    return Response.json({ error: BROKE }, { status: 500, headers: fresh });
  }
}
