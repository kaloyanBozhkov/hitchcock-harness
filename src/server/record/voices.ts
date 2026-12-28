// The voices of the voice box (#223, the studio's tools/voices/voice_box.py), in which a character's lines can be said instead of the
// owner's own: made on this Mac, free, after the edit. Which there are is the studio's tools/voicebox/voices/voices.json; whether the
// voice box is on this Mac, and how quick it is here, it wrote into its own folder itself.
import { createHash } from 'node:crypto';
import { promises as fs } from 'node:fs';
import path from 'node:path';
import type { FilmTarget } from '../actions/film';
import { harnessConfig } from '../config';
import { asNumber, asRecord, asString, readText } from '../films/util';

/** `sample`: the address of a few seconds in it. */
export interface BoxVoice { id: string; name: string; sample: string }

const box = (film: FilmTarget): string => path.join(film.repo, 'tools', 'voicebox');
const home = (): string => process.env.HARNESS_VOICE_BOX || path.join(harnessConfig().harnessDir, 'voice-box');
const read = async (file: string): Promise<Record<string, unknown>> => { try { return asRecord(JSON.parse((await readText(file)) ?? '')) ?? {}; } catch { return {}; } };

const list = async (film: FilmTarget): Promise<[string, Record<string, unknown>][]> => Object.entries(await read(path.join(box(film), 'voices', 'voices.json'))).flatMap(([id, v]) => { const r = asRecord(v); return r ? [[id, r]] : []; });

export async function boxVoices(film: FilmTarget): Promise<BoxVoice[]> {
  return (await list(film)).map(([id, v]) => ({ id, name: asString(v.name) ?? id, sample: `/api/record/${encodeURIComponent(film.slug)}/sample/${encodeURIComponent(id)}` }));
}

/** The file of a voice's sample; undefined for a voice there is not. */
export async function sampleOf(film: FilmTarget, id: string): Promise<string | undefined> {
  const file = asString((await list(film)).find(([k]) => k === id)?.[1].file);
  return file && path.basename(file) === file ? path.join(box(film), 'voices', file) : undefined;
}

/** Whether the voice box is on this Mac, with the parts that belong to it now (voice_box.py missing()). */
export async function boxHere(film: FilmTarget): Promise<boolean> {
  const got = await read(path.join(home(), 'installed.json'));
  const parts = await fs.readFile(path.join(box(film), path.basename(asString(got.converter) ?? '-'), 'requirements.txt')).catch(() => undefined);
  return !!parts && got.parts === createHash('sha256').update(parts).digest('hex');
}

/** About how long a line of so many seconds takes here, its loading with it, as voice_box.py measure found; undefined before that. */
export async function aboutSeconds(seconds: number): Promise<number | undefined> {
  const speed = await read(path.join(home(), 'speed.json'));
  const m = asRecord(asRecord(speed.devices)?.[asString(speed.use) ?? '']);
  const [load, line, each] = [asNumber(m?.load), asNumber(m?.a_line), asNumber(m?.a_second)];
  if (load === undefined || line === undefined || each === undefined) return undefined;
  const s = load + line + each * seconds;
  return s < 10 ? Math.max(1, Math.round(s)) : Math.round(s / 5) * 5;
}
