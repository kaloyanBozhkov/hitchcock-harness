// Cards tied to an experiment, approved in the harness like any other. An asking card in a film's review/cards.json may say
// `"experiment": "<id>"` (and `"way": "<key>"`): it still waits in the film's "Waiting for you", and it also shows at the
// top of that experiment's page. Its files are the experiment's own, named as experiment.json names them (plain paths
// inside the experiment's folder); the feed gives them as `assets/experiments/<id>/<file>`, which the media route
// serves through server/experiments.ts resolveExperimentFile (so the file route's checks apply). Pure: the pages use it.
export const EXPERIMENT_MEDIA_PREFIX = 'assets/experiments/';

/** A file of an experiment as a card's media path: `assets/experiments/<id>/<file>`. */
export const experimentMediaPath = (id: string, file: string): string => `${EXPERIMENT_MEDIA_PREFIX}${id}/${file.replace(/^\.\//, '')}`;

/** `assets/experiments/<id>/<file>` → its experiment and file; anything else (a film's file) → undefined. */
export function parseExperimentMediaPath(p: string | null | undefined): { id: string; file: string } | undefined {
  if (!p || !p.startsWith(EXPERIMENT_MEDIA_PREFIX)) return undefined;
  const rest = p.slice(EXPERIMENT_MEDIA_PREFIX.length);
  const i = rest.indexOf('/');
  if (i <= 0) return undefined;
  return { id: rest.slice(0, i), file: rest.slice(i + 1) };
}

/** The cards of a film that wait for the user on this experiment: asking, unanswered, not in progress, tied to it. */
export function asksOfExperiment<C extends { experiment?: string; ask?: { answer?: unknown; progress?: unknown } }>(cards: C[], id: string): C[] {
  return cards.filter((c) => c.experiment === id && !!c.ask && !c.ask.answer && !c.ask.progress);
}
