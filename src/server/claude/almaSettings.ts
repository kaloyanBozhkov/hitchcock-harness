// The one settings file of an Alma start. Claude Code does not merge two --settings files: the last one
// wins (ARCHITECTURE.md "The live flow folder and the flow's card"). So every hook a start needs
// goes into one file, built here, and the start passes it with a single --settings:
//  - the foreground cap (foreground.ts): PreToolUse on Bash, scripts/foreground-cap-hook.py, when the cap is on the
//    hook way;
//  - her sub-agents in the background, and on a thread on Blender the model of those that build in Blender (below):
//    PreToolUse on Agent|Task, scripts/agents-background-hook.py;
//  - the flow's card after a compaction (flow.ts): SessionStart on "compact", scripts/flow-card-hook.py, when the live
//    flow folder has a card;
//  - the Blender guard (blenderGuard.ts): PreToolUse on Blender MCP's tools, scripts/blender-code-guard-hook.py, on every
//    start unless HARNESS_BLENDER_GUARD=off. Its command names the log in the harness folder;
//  - the tripwire around the Workshop's approvals (server/workshop/click.ts), the last PreToolUse entry, with no switch. On
//    a thread on Blender, where approvals come up: scripts/workshop-approve-hook.py on her shell, her writes and the tools
//    that drive a browser or files. On any other thread one literal look at her shell commands and her writes, for the
//    Workshop's API, model.py approve, the approvals log and the switch that lets the owner's assistant approve, and
//    nothing else (no python, no paths): a film must never be held up by a guard of something it does not use.
// With none of them the start passes no --settings at all. Each combination has its own file
// (alma-hooks.<parts>.json in the harness folder), so an Alma started with one set never sees her file rewritten by a
// start with another.
//
// Sub-agents in the background (a helper run in the foreground holds her thread for minutes). Her own Agent calls that do not ask for the background get run_in_background: true; a
// sub-agent's own calls (agent_id in the hook input) are left alone. The hook answers "allow" with the changed input,
// so like the cap's hook it is used only with permissions off (with HARNESS_ALMA_PERMISSIONS=ask it is off).
// HARNESS_ALMA_AGENTS_BACKGROUND=off in .env.local switches it off. Read at each Alma start.
//
// Her Blender agents' model (model.ts): on a thread on Blender the same hook gives her Agent calls that build in Blender
// (by the job word of their name) the film's own model in place of the one the flow names for every agent. One script for
// both: a hook answers with the whole changed input, so two on one call could undo each other. On such a thread the hook
// is there with the background switched off too, and then changes the model alone.
import { mkdirSync, readFileSync, renameSync, writeFileSync } from 'node:fs';
import path from 'node:path';
import { HARNESS_ROOT } from '../recipes';
import { harnessConfig, onPath, studioDir } from '../config';
import { claudeConfig } from './config';

type Env = Record<string, string | undefined>;

/** Which hooks a start carries. */
export interface AlmaHooks { cap: boolean; agents: boolean; card: boolean; blender: boolean; workshop: 'full' | 'light' | false }

/** Her sub-agents are moved to the background: on unless HARNESS_ALMA_AGENTS_BACKGROUND=off, and only with
 *  permissions off (the hook's "allow" would approve the call otherwise). */
export function agentsBackground(env: Env = process.env): boolean {
  return env.HARNESS_ALMA_AGENTS_BACKGROUND?.trim() !== 'off' && env.HARNESS_ALMA_PERMISSIONS !== 'ask';
}

/** Whether a start carries the hook on her Agent calls: to move them to the background, or, on a thread on Blender, for
 *  her Blender agents' model. */
export function agentsHook(onBlender: boolean, env: Env = process.env): boolean {
  return agentsBackground(env) || (onBlender && env.HARNESS_ALMA_PERMISSIONS !== 'ask');
}

/** The python the hooks run with (they use the standard library only): HARNESS_HOOK_PYTHON, else python3 on the PATH. */
export const hookPython = (): string => process.env.HARNESS_HOOK_PYTHON || onPath('python3');
const quote = (s: string) => `'${s.replace(/'/g, `'\\''`)}'`;
const py = (file: string) => `${quote(hookPython())} ${quote(file)}`;
const script = (name: string) => path.join(HARNESS_ROOT, 'scripts', name);

/** Every tool of a server named for Blender (`blender`, `blender-mcp`, a plugin's), and Blender MCP's own tools under any
 *  server's name: the guard decides, by the end of the tool's name. */
export const BLENDER_TOOLS = '^mcp__(.*blender.*__.+|.+__(execute_blender_code|generate_3d|generate_gaussian_world|render_cloud))$';
/** The guard fails closed: when its script cannot run at all (no python, a broken install), the call is refused
 *  (exit 2 blocks the call; the words go to her). */
const GUARD_FAILED = ` || { echo "Blender guard could not run; refused." >&2; exit 2; }`;
/** The guard's log, one JSON line per call, in the harness folder. */
export const BLENDER_GUARD_LOG = 'blender-guard.log';

/** The tools the Workshop's hook reads: her shell and her writes, and an MCP server's that drives a browser, a shell or
 *  the files. Never Higgsfield's or Blender's. */
export const WORKSHOP_TOOLS = '^(Bash|Monitor|Write|Edit|MultiEdit|NotebookEdit|mcp__.*(browser|playwright|puppeteer|chrome|devtools|filesystem|desktop|terminal|shell).*)$';
/** It fails closed too: exit 2 when the script cannot run or ends itself (after 8 seconds), and `onFailure: 'block'` for
 *  whatever else goes wrong in the CLI's own running of it. */
const WORKSHOP_FAILED = ` || { echo "The Workshop hook could not read this call in time, or could not run at all; refused. Do not send it again as it is: split a long command into shorter ones, and if a short one is refused too, tell the user the hook is broken (python3)." >&2; exit 2; }`;
/** The other threads' one look: refused when the Workshop's API, model.py approve, or the name of the approvals log or of the
 *  assistant's switch stands in the call, let by in every other case. */
const WORKSHOP_LIGHT = `if grep -qiE 'api/workshop([^[:alnum:]_.-]|$)|(model\\.py|-m +([a-z_.]+\\.)?model)[^[:alnum:]_/.-]+approve([^[:alnum:]_/.-]|$)|approve_for_owner|workshop-(approvals\\.jsonl|assistant\\.json)'; then echo "This calls the Workshop, or approves in it, which is the user's alone; refused. Do not send it another way: tell the user the button is on the Workshop page." >&2; exit 2; fi; exit 0`;
/** The hook's refusals, one JSON line each, in the harness folder. */
export const WORKSHOP_GUARD_LOG = 'workshop-guard.log';

/** The library's models, as library/store.ts libraryRoot says it (not imported: it would bring the whole library in). */
const modelsDir = (): string => path.join(harnessConfig().library ?? path.join(harnessConfig().driveRoot, 'library'), 'models');

/** The settings of a start: the hooks that apply, in one object; undefined when none does. The guards' logs are in
 *  harnessDir. */
export function almaSettings(h: AlmaHooks, scripts: (name: string) => string = script, harnessDir: string = claudeConfig().harnessDir): Record<string, unknown> | undefined {
  const pre: unknown[] = [];
  if (h.cap) pre.push({ matcher: 'Bash', hooks: [{ type: 'command', command: py(scripts('foreground-cap-hook.py')), timeout: 10 }] });
  if (h.agents) pre.push({ matcher: 'Agent|Task', hooks: [{ type: 'command', command: py(scripts('agents-background-hook.py')), timeout: 10 }] });
  if (h.blender) pre.push({ matcher: BLENDER_TOOLS, hooks: [{ type: 'command', command: `${py(scripts('blender-code-guard-hook.py'))} ${quote(path.join(harnessDir, BLENDER_GUARD_LOG))}${GUARD_FAILED}`, timeout: 10 }] });
  if (h.workshop === 'light') pre.push({ matcher: '^(Bash|Monitor|Write|Edit|MultiEdit|NotebookEdit)$', hooks: [{ type: 'command', command: WORKSHOP_LIGHT, timeout: 10 }] });
  if (h.workshop === 'full') pre.push({ matcher: WORKSHOP_TOOLS, hooks: [{ type: 'command', command: `${py(scripts('workshop-approve-hook.py'))} ${quote(modelsDir())} ${quote(studioDir())} ${quote(path.join(harnessDir, WORKSHOP_GUARD_LOG))}${WORKSHOP_FAILED}`, timeout: 10, onFailure: 'block' }] });
  const hooks: Record<string, unknown[]> = {};
  if (pre.length) hooks.PreToolUse = pre;
  if (h.card) hooks.SessionStart = [{ matcher: 'compact', hooks: [{ type: 'command', command: py(scripts('flow-card-hook.py')), timeout: 10 }] }];
  return Object.keys(hooks).length ? { hooks } : undefined;
}

/** The file a combination is written to. */
export function almaSettingsFile(harnessDir: string, h: AlmaHooks): string {
  const parts = [...(['cap', 'agents', 'card', 'blender'] as const).filter((k) => h[k]), ...(h.workshop ? [h.workshop === 'full' ? 'workshop' : 'workshop-light'] : [])];
  return path.join(harnessDir, `alma-hooks.${parts.join('+')}.json`);
}

/** The --settings arguments of a start: the one file (written when it differs), or none when no hook applies. When the
 *  harness folder cannot be written the settings go on the command line instead (Claude Code takes either), so she never
 *  starts without her hooks (one log line). */
export function almaSettingsArgs(harnessDir: string, h: AlmaHooks): string[] {
  const settings = almaSettings(h, script, harnessDir);
  if (!settings) return [];
  const file = almaSettingsFile(harnessDir, h);
  const text = JSON.stringify(settings, null, 2) + '\n';
  try {
    let now: string | undefined;
    try { now = readFileSync(file, 'utf8'); } catch { /* not there yet */ }
    if (now !== text) {
      mkdirSync(harnessDir, { recursive: true });
      const tmp = `${file}.${process.pid}.tmp`; // whole or not at all: another Alma starting now may be reading it
      writeFileSync(tmp, text);
      renameSync(tmp, file);
    }
  } catch (e) {
    console.log(`[harness] alma: could not write the hook settings (${String(e)}); given on the command line`);
    return ['--settings', JSON.stringify(settings)];
  }
  return ['--settings', file];
}

/** The standing line that goes with the sub-agents' hook. */
export const AGENTS_LINE = 'Your sub-agents always run in the background (one you start without asking for the background is moved there), and you are told when each one finishes: after you dispatch, end your turn; never wait, sleep or poll for a sub-agent.';
