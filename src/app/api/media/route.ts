import { connection } from 'next/server';
import { resolveMedia } from '@/server/media';
import { parseExperimentMediaPath, resolveExperimentFile } from '@/server/experiments';
import { mediaFailure, sendResolved } from '@/server/sendMedia';
import { isMock } from '@/fixtures/mock';
import { mockMedia } from '@/fixtures/masters';
import { castMedia } from '@/fixtures/cast';
import { day1Media } from '@/fixtures/day1';
import { afterlockMedia } from '@/fixtures/afterlock';
import { soundMedia } from '@/fixtures/soundpick';
import { soundCardsMedia } from '@/fixtures/soundcards';
import { sentMedia } from '@/fixtures/sent';
import { elementsMedia } from '@/fixtures/elements';

// GET /api/media?p=<path relative to the film repo, "assets/films/<slug>/…"> → the file, from the film
// folders, the library or the final cuts only. Video answers HTTP Range so <video> can seek.
// &w=160|320|640|960 → a WebP thumbnail (for a video, the frame at &t=, default 0.5 s), cached under
// harness/thumbs/. X-Media-Size carries the source's picture size ("1080x1920") on thumbnails.
// A file a cloud drive is still syncing answers 503 with Retry-After. &download=1 → the same file as an attachment, under
// its own name (the Finish page's Download, 13 Nov).
// The sending itself is server/sendMedia.ts (shared with the experiments' file route).
// A card tied to an experiment names the experiment's files: `assets/experiments/<id>/<file>` is served
// from that experiment's folder, with the experiments file route's own checks (server/experiments.ts).

export async function GET(req: Request) {
  await connection();
  const url = new URL(req.url);
  try {
    const p = url.searchParams.get('p');
    const exp = parseExperimentMediaPath(p);
    if (exp) return await sendResolved(req, url, await resolveExperimentFile(exp.id, exp.file));
    const r = (isMock() ? (await mockMedia(url.searchParams.get('p'))) ?? (await castMedia(url.searchParams.get('p'))) ?? (await day1Media(url.searchParams.get('p'))) ?? (await afterlockMedia(url.searchParams.get('p'))) ?? (await soundMedia(url.searchParams.get('p'))) ?? (await soundCardsMedia(url.searchParams.get('p'))) ?? (await sentMedia(url.searchParams.get('p'))) ?? (await elementsMedia(url.searchParams.get('p'))) : undefined) ?? await resolveMedia(url.searchParams.get('p'));
    return await sendResolved(req, url, r);
  } catch (e) {
    return mediaFailure(e);
  }
}
