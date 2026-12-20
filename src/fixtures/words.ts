// Sample mode's word times: what the words route answers for the sample takes of sample-day1-takes, so the
// browser tests can see the lines a lay takes out of the film said (components/edit/linesGone.ts). Made up, a line a few
// seconds into each shot; every other sample film and take has none (nothing is said there, as for a real take with no
// stt.json).
import type { Word } from '@/server/edit/cut-check';

/** A line's words from `at` (seconds of the take), each 0.25 s with 0.05 s between. */
const line = (at: number, text: string): Word[] => text.split(' ').map((w, i) => ({ text: w, start: Math.round((at + i * 0.3) * 1000) / 1000, end: Math.round((at + i * 0.3 + 0.25) * 1000) / 1000 }));

const DAY1_TAKES: Record<string, Word[]> = {
  'blocks/S1/takes': [
    ...line(1, 'Who will buy this man today?'), ...line(6, 'He says he can govern men.'), ...line(11, 'Then sell him to a master.'),
    ...line(16.2, 'I need a master.'), ...line(20.2, 'Buy him, then.'), ...line(22.3, 'Sold.'),
  ],
  'blocks/S2/takes': [
    ...line(1, 'What can you do, old man?'), ...line(6, 'I can rule over men.'), ...line(10, 'Then rule over me.'),
    ...line(15.4, 'Yes.'), ...line(16.5, 'He will teach my sons.'), ...line(21, 'And you will obey him.'),
  ],
  'blocks/S3/takes': [
    ...line(1, 'The courtyard is yours now.'), ...line(6, 'Teach them to be free.'), ...line(10, 'A free man is never sold.'),
  ],
};

/** The word times of a take folder (relative to the film) of a sample film; undefined when it has none. */
export function mockWords(film: string, dir: string): Word[] | undefined {
  return film === 'sample-day1-takes' ? DAY1_TAKES[dir] : undefined;
}
