// The foreground cap (long work done in her own turn instead of by a sub-agent blocks the whole thread). A message the user sends reaches Alma only when the tool
// call she is in returns, so one foreground Bash call that waits ten minutes for a render keeps the thread shut for
// ten minutes. Claude Code moves a foreground command that reaches its timeout to the background and keeps it running
// (the tool result says so, with its task id and output file) and starts a turn of hers when it ends, also when she is
// idle in the app's long-lived stream-json mode (tested with Claude Code 2.1.346). So her own foreground commands get a timeout of one minute at most.
//
// Two ways to set it, chosen per start:
//  - `hook` (the default): a PreToolUse hook on Bash (scripts/foreground-cap-hook.py, in the start's one settings
//    file, almaSettings.ts) lowers the
//    timeout of a foreground call of her own turn to the cap. A sub-agent's calls carry agent_id in the hook's input and
//    are left alone: sub-agents are where long work belongs, and a capped sub-agent ends its turn early and is resumed
//    when its command ends, which splits its work and sends her a report too soon. The hook answers "allow" with the
//    changed input, which is a no-op with permissions off, so it is used only then.
//  - `env`: BASH_DEFAULT_TIMEOUT_MS and BASH_MAX_TIMEOUT_MS at the cap in her environment (the CLI takes the larger of
//    the two as the ceiling). They are the whole process's, so her sub-agents are capped too. Used with
//    HARNESS_ALMA_PERMISSIONS=ask (where an "allow" would approve the call), or by HARNESS_ALMA_FOREGROUND_HOW=env.
// HARNESS_ALMA_FOREGROUND_MS in .env.local overrides the minute (in ms, at least 10000); "off" or 0 leaves the CLI's
// own defaults (two minutes, ten at most). Read at each Alma start; a running Alma keeps what she started with.

/** One minute: the longest one foreground command may hold Alma's turn. */
export const FOREGROUND_CAP_MS = 60_000;
const FLOOR_MS = 10_000;
/** The variable the hook reads the cap from (Alma's environment). */
export const CAP_VAR = 'HARNESS_FOREGROUND_CAP_MS';

export type CapHow = 'hook' | 'env';

/** The cap Alma starts with, in ms; undefined when it is switched off. */
type Env = Record<string, string | undefined>;

export function foregroundCapMs(env: Env = process.env): number | undefined {
  const raw = env.HARNESS_ALMA_FOREGROUND_MS?.trim();
  if (!raw) return FOREGROUND_CAP_MS;
  if (raw === 'off' || raw === '0') return undefined;
  const n = Number(raw);
  return Number.isFinite(n) && n > 0 ? Math.max(FLOOR_MS, Math.round(n)) : FOREGROUND_CAP_MS;
}

/** How the cap is set for a start: the hook, unless permissions are asked for or the setting names env. */
export function capHow(env: Env = process.env): CapHow {
  if (env.HARNESS_ALMA_FOREGROUND_HOW === 'env' || env.HARNESS_ALMA_PERMISSIONS === 'ask') return 'env';
  return 'hook';
}

/** Alma's environment with the cap: the hook's variable, or (env) both Bash timeouts, whatever the server's own
 *  environment had. Unchanged when the cap is off. */
export function withForegroundCap<E extends Env>(env: E, ms: number | undefined, how: CapHow): E {
  const e: Env = env;
  delete e[CAP_VAR];
  if (ms === undefined) return env;
  if (how === 'hook') {
    e[CAP_VAR] = String(ms);
    return env;
  }
  e.BASH_DEFAULT_TIMEOUT_MS = String(ms);
  e.BASH_MAX_TIMEOUT_MS = String(ms);
  return env;
}

/** The standing line that goes with the cap (either way). */
export const CAP_LINE = 'A Bash command of yours that runs over a minute moves to the background by itself and keeps running, and you are told when it ends (so is a render you ask for: the harness sends you a note when it is done or failed). So start anything long in the background or with a sub-agent and end your turn; never poll, sleep or wait in a loop for it, because the user\'s messages reach you only between your tool calls.';
