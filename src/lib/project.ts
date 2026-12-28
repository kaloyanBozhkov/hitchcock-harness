// The project a film belongs to: one optional line in its brief, "- Project: Night Shift". No line: no project.
// Read here only; every page takes FilmRef.project from the registry, where one project has one spelling.
// studio/tools/film/new_film.py --project writes the line and cleans the name the same way.
// Client-safe: no node imports.

/** The longest name, in letters. */
export const PROJECT_MAX = 80;

/** "- Project: <name>" (bullet, quote and bold tolerated; ":" or "="), the rest of the line. */
const PROJECT_LINE = /^[ \t>*-]*project\**[ \t]*[:=]([^\n]*)/im;

/** A name as it is kept: on one line, with single spaces, no invisible characters (the two joiners some scripts and emoji
 *  need stay) and no stars round it, which are the brief's bold. '' when nothing is left. */
export const projectName = (raw: string): string =>
  raw.replace(/(?![\u200c\u200d])\p{Cf}/gu, '').replace(/[\p{Cc}\p{Z}]+/gu, ' ').replace(/^[ *]+|[ *]+$/g, '');

export const projectTooLong = (name: string): boolean => [...name].length > PROJECT_MAX;

/** The brief's project; undefined without one. A line too long to be a name is a warning, and ignored. */
export function briefProject(markdown: string, warn?: (msg: string) => void): string | undefined {
  const name = projectName(PROJECT_LINE.exec(markdown)?.[1] ?? '');
  if (projectTooLong(name)) {
    warn?.(`Project: the name is longer than ${PROJECT_MAX} characters; the line is ignored`);
    return undefined;
  }
  return name || undefined;
}

/** Capitals and look-alike letters do not make another project (upper case, so "ß" is "SS"). */
const sameKey = (name: string): string => name.normalize('NFKC').toUpperCase();

/** The name, cleaned, in the spelling already used for that project when there is one ("night shift" → "Night Shift"). */
export function projectAs(raw: string, used: readonly string[]): string {
  const name = projectName(raw);
  return used.find((u) => sameKey(u) === sameKey(name)) ?? name;
}

/** The projects of these films, each once, in the films' order. */
export const projectsOf = (films: readonly { project?: string }[]): string[] => [...new Set(films.flatMap((f) => f.project ?? []))];
