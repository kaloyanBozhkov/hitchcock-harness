// "Let my assistant approve for me": the owner's switch for an assistant of theirs outside this app, so that a character's
// new version need not wait for them. Off until they turn it on, by a click (click.ts) that is logged before it is made.
// It is kept in harness/workshop-assistant.json, outside git, and studio/tools/blender/model.py approve reads it there; the
// log has to say the same, so the file alone, written by anybody, opens nothing. Nobody inside the app gets through it:
// Alma and whoever she sends are refused the command, the file and the log (scripts/workshop-approve-hook.py).
import { promises as fs } from 'node:fs';
import path from 'node:path';
import { ASSISTANT_NAME_MAX, type Assistant } from '../../lib/workshop';
import { claudeConfig } from '../claude/config';
import { readJson } from '../library/sources';
import { lastSwitch, logApproval, originOf } from './click';

export const assistantFile = (): string => path.join(claudeConfig().harnessDir, 'workshop-assistant.json');

/** The switch as it counts: on only when the file and the owner's last click on it say so, for one name. */
export async function assistantNow(): Promise<Assistant> {
  const [file, click] = await Promise.all([readJson(assistantFile()), lastSwitch()]);
  const name = typeof file?.name === 'string' ? file.name : '';
  return { on: file?.on === true && click?.on === true && !!name && click.name === name, name };
}

/** An assistant's name as it is kept: one line, short, with a letter or a digit in it; undefined for any other. */
export function assistantName(v: unknown): string | undefined {
  const name = typeof v === 'string' ? v.replace(/\s+/g, ' ').trim() : '';
  return name && [...name].length <= ASSISTANT_NAME_MAX && /[\p{L}\p{N}]/u.test(name) && !/\p{C}/u.test(name) ? name : undefined;
}

/** The owner's click on the switch, already told apart from a call that is no click (the route). */
export async function setAssistant(on: boolean, name: string, headers: Headers): Promise<Assistant> {
  const line = { model: '', v: null, what: 'assistant' as const, on, name, origin: originOf(headers) };
  await logApproval({ ...line, decision: 'clicked' });
  try {
    const file = assistantFile();
    const tmp = `${file}.${process.pid}.tmp`;
    await fs.writeFile(tmp, `${JSON.stringify({ on, name, at: new Date().toISOString() }, null, 1)}\n`);
    await fs.rename(tmp, file);
  } catch (e) {
    await logApproval({ ...line, decision: 'not made', why: e instanceof Error ? e.message : String(e) }).catch(() => undefined);
    throw e;
  }
  return assistantNow();
}
