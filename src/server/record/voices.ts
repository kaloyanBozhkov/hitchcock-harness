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

/** Whether the voice box is on this Mac, whole and with the parts that belong to it now, as voice_box.py missing() has it. broken: it was
 *  here, and has to be put right with its installer. */
export async function boxHere(film: FilmTarget): Promise<'here' | 'none' | 'broken'> {
  const text = await readText(path.join(home(), 'installed.json'));
  if (text === undefined) return 'none';
  const got = await read(path.join(home(), 'installed.json'));
  const converter = path.basename(asString(got.converter) ?? '-');
  const [parts, model] = await Promise.all([fs.readFile(path.join(box(film), converter, 'requirements.txt')).catch(() => undefined), read(path.join(box(film), converter, 'model.json'))]);
  const size = await fs.stat(path.join(home(), converter, asString(model.name) ?? '-')).then((s) => s.size, () => undefined);
  return parts && got.parts === createHash('sha256').update(parts).digest('hex') && got.model === model.sha256 && size !== undefined && size === model.size ? 'here' : 'broken';
}

/** About how long lines of so many seconds take here, one after the other, the loading with each, as voice_box.py measure found;
 *  undefined before that. */
export async function aboutSeconds(lines: number[]): Promise<number | undefined> {
  const speed = await read(path.join(home(), 'speed.json'));
  const m = asRecord(asRecord(speed.devices)?.[asString(speed.use) ?? '']);
  const [load, line, each] = [asNumber(m?.load), asNumber(m?.a_line), asNumber(m?.a_second)];
  if (load === undefined || line === undefined || each === undefined) return undefined;
  const listen = asNumber(speed.listen) ?? 0;                               // Whisper checks what it says
  return Math.max(1, Math.round(lines.reduce((s, l) => s + load + line + each * l + listen, 0)));
}
