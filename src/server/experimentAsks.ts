// The asking cards tied to experiments, for the Experiments list's quiet "waiting for you" mark. A card
// tied to an experiment lives in its film's review/cards.json (its "experiment": "<id>"); the list reads the feed of
// each film the experiments name, with a time limit, and counts per experiment the cards that wait. A film that is not
// there or does not answer in time counts none: the list never waits on it.
import type { ExperimentRow } from './experiments';
import { asksOfExperiment } from './experiments';
import { findFilm } from './films/registry';
import { readFeed } from './films/read/feed';
import { Warnings } from './films/util';
import { limited } from './media';
import type { FeedCard } from './types';

const READ_MS = Number(process.env.HARNESS_EXPERIMENTS_MS || 3000);

/** The waiting cards of one film, or none when it cannot be read in time. */
async function filmCards(slug: string): Promise<FeedCard[]> {
  try {
    const film = await limited(findFilm(slug), READ_MS);
    if (!film) return [];
    return (await limited(readFeed({ dir: film.folder, warn: new Warnings() }, film.slug), READ_MS)).cards;
  } catch {
    return [];
  }
}

/** Each row with `waiting`: how many cards of its film wait for the user on it (left out when none). */
export async function withWaiting(rows: ExperimentRow[], read: (slug: string) => Promise<FeedCard[]> = filmCards): Promise<ExperimentRow[]> {
  const films = [...new Set(rows.filter((r) => r.film && !r.broken).map((r) => r.film!))];
  const cards = new Map(await Promise.all(films.map(async (f) => [f, await read(f).catch((): FeedCard[] => [])] as const)));
  return rows.map((r) => {
    const n = r.film ? asksOfExperiment(cards.get(r.film) ?? [], r.id).length : 0;
    return n ? { ...r, waiting: n } : r;
  });
}
