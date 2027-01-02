// How a person's own recording sounds in a film, by the three edits of the studio's tools/voices/polish.py. Client-safe: no node imports.
export const HOWS = ['raw', 'clean', 'studio'] as const;
export type How = (typeof HOWS)[number];
export const isHow = (x: unknown): x is How => HOWS.includes(x as How);
/** What a line has that nobody chose one for. */
export const DEFAULT_HOW: How = 'clean';
