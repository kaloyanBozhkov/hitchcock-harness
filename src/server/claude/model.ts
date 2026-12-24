// harness/alma-model.json: which model each film's Alma runs on, chosen in the thread header.
// No entry means Claude Code's own setting (the `model` line of the account's settings.json, ~/.claude's) decides, but on a
// thread on Blender (blenderGuard.ts blenderRoots: a Blender film, the library thread), which then runs on BLENDER_MODEL.
// There her Blender agents run on the film's model too: the hook on her Agent calls (scripts/agents-background-hook.py)
// reads this file at each call, by the two variables below, so a change in the header needs no restart.
import { mkdir, readFile, rename, writeFile } from 'node:fs/promises';
import path from 'node:path';
import { ALMA_MODELS, type AlmaModel } from '../types';
import { accountHomes } from './accounts';
import { claudeConfig } from './config';

const file = () => path.join(claudeConfig().harnessDir, 'alma-model.json');
let writeChain: Promise<void> = Promise.resolve();

/** The variables the hook on her Agent calls reads this file by: its path, and the film whose entry counts. */
export const MODEL_FILE_VAR = 'HARNESS_ALMA_MODEL_FILE';
export const MODEL_FILM_VAR = 'HARNESS_ALMA_MODEL_FILM';

/** Alma's environment with those two on a thread on Blender, and without them otherwise (so any other thread starts with
 *  the environment it always had, and the hook leaves its models alone). */
export function withModelEnv<E extends Record<string, string | undefined>>(env: E, film: string, onBlender: boolean): E {
  const e: Record<string, string | undefined> = env;
  delete e[MODEL_FILE_VAR];
  delete e[MODEL_FILM_VAR];
  if (onBlender) Object.assign(e, { [MODEL_FILE_VAR]: file(), [MODEL_FILM_VAR]: film });
  return env;
}

export function isAlmaModel(v: unknown): v is AlmaModel {
  return typeof v === 'string' && ALMA_MODELS.some((m) => m.id === v);
}

async function readAll(): Promise<Record<string, string>> {
  try {
    const parsed: unknown = JSON.parse(await readFile(file(), 'utf8'));
    return parsed && typeof parsed === 'object' ? (parsed as Record<string, string>) : {};
  } catch {
    return {};
  }
}

/** The film's choice; '' when none was made (or the saved one is no longer offered). */
export async function getAlmaModel(film: string): Promise<AlmaModel> {
  const v = (await readAll())[film];
  return isAlmaModel(v) ? v : '';
}

export function setAlmaModel(film: string, model: AlmaModel): Promise<void> {
  writeChain = writeChain.then(async () => {
    const all = await readAll();
    if (model) all[film] = model;
    else delete all[film];
    await mkdir(path.dirname(file()), { recursive: true });
    const tmp = `${file()}.${process.pid}.tmp`;
    await writeFile(tmp, JSON.stringify(all, null, 2) + '\n');
    await rename(tmp, file());
  }).catch(() => undefined);
  return writeChain;
}

/** What "Default" resolves to: the model line of the user's own Claude Code settings (of the account `home`, the
 *  first account by default), if there is one. */
export async function claudeCodeDefaultModel(home: string = accountHomes()[0]): Promise<string | undefined> {
  try {
    const s = JSON.parse(await readFile(path.join(home, 'settings.json'), 'utf8')) as { model?: unknown };
    return typeof s.model === 'string' ? s.model : undefined;
  } catch {
    return undefined;
  }
}
