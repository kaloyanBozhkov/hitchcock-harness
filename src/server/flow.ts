// The live Film Flow folder, in one setting, and the flow's card.
//
// Which folder holds the live rules: HARNESS_FLOW_DIR (env, tests and side servers), else the app's own setting
// <HARNESS_DIR>/flow.json {"folder": "<absolute path>"} (`npm run flow -- --show | --set <path>`), else the studio's own
// rules folder, <studio>/flow (studio/flow in the app's folder). The live version and the note prefix come from that
// folder (liveFlow(): its name when it is a "Film Flow v<n>" folder, else its index note "Film Flow v<n>.md"); nothing
// else in the app names a version.
//
// The card: a note of the live folder whose name ends in "- Card.md" (v3.5 has one; an older flow folder may have none). Its text, front matter
// stripped and cut at CARD_CAP characters, is given to every Alma at her start (with the standing text) and again
// right after each compaction of her context (a SessionStart hook, matcher "compact": scripts/flow-card-hook.py). With
// no card in the live folder nothing is added: the start is byte for byte what it was. Any error reading the folder is
// a no-op with one log line.
import { existsSync, mkdirSync, readdirSync, readFileSync, renameSync, statSync, writeFileSync } from 'node:fs';
import { readdir, readFile } from 'node:fs/promises';
import path from 'node:path';
import { FALLBACK_FLOW_VERSION, notePrefixOf } from '../lib/flow-version';
import { claudeConfig } from './claude/config';
import { studioDir } from './config';

/** The studio's own rules folder, the default live folder. */
export const defaultFlowDir = (): string => path.join(/*turbopackIgnore: true*/ studioDir(), 'flow');

/** The longest card given to Alma; a longer one is cut here, with one warning in the server log. */
export const CARD_CAP = 6000;
/** The variables the hook reads (Alma's environment): the card's file and the cap. */
export const CARD_VAR = 'HARNESS_FLOW_CARD';
export const CARD_CAP_VAR = 'HARNESS_FLOW_CARD_CAP';

export type FlowFrom = 'env' | 'setting' | 'default';
export interface FlowDir { dir: string; from: FlowFrom }

const log = (line: string) => console.log(`[harness] flow: ${line}`);

/** The setting's file, in the app's own data folder. */
export const flowSettingFile = (): string => path.join(claudeConfig().harnessDir, 'flow.json');

/** The folder the setting names, or undefined (no file, unreadable, no "folder"). */
export function readFlowSetting(file = flowSettingFile()): string | undefined {
  try {
    const j = JSON.parse(readFileSync(/*turbopackIgnore: true*/ file, 'utf8')) as { folder?: unknown };
    return typeof j.folder === 'string' && path.isAbsolute(j.folder) ? j.folder : undefined;
  } catch {
    return undefined;
  }
}

const FOLDER_RE = /^Film Flow v(\d+(?:\.\d+)*)(?: \(([^)]*)\))?$/;

/** Which folder is live. Pure, for the tests. */
export function resolveFlowDir(env: Record<string, string | undefined>, setting: string | undefined): FlowDir {
  if (env.HARNESS_FLOW_DIR) return { dir: env.HARNESS_FLOW_DIR, from: 'env' };
  if (setting) return { dir: setting, from: 'setting' };
  return { dir: defaultFlowDir(), from: 'default' };
}

/** The live folder, for the server. */
export async function flowDir(): Promise<FlowDir> {
  return flowDirSync();
}

/** The live folder (the command line and the tests too). */
export function flowDirSync(): FlowDir {
  const env = process.env;
  return resolveFlowDir(env, env.HARNESS_FLOW_DIR ? undefined : readFlowSetting());
}

/** The version of a flow folder: its name ("Film Flow v3.5 (draft)" → "3.5"), else its index note "Film Flow v<n>.md"
 *  (studio/flow), else FALLBACK_FLOW_VERSION. */
export function flowVersionOf(dir: string): string {
  const byName = FOLDER_RE.exec(path.basename(dir))?.[1];
  if (byName) return byName;
  let names: string[] = [];
  try { names = readdirSync(/*turbopackIgnore: true*/ dir); } catch { /* no folder: the fallback */ }
  return indexVersionIn(names) ?? FALLBACK_FLOW_VERSION;
}

const INDEX_RE = /^Film Flow v(\d+(?:\.\d+)*)\.md$/;
/** The version of the index note among a folder's names (the newest when there are several). */
function indexVersionIn(names: string[]): string | undefined {
  const vs = names.map((n) => INDEX_RE.exec(n)?.[1]).filter((v): v is string => !!v);
  return vs.sort((x, y) => cmpParts(y, x))[0];
}
function cmpParts(a: string, b: string): number {
  const x = a.split('.').map(Number), y = b.split('.').map(Number);
  for (let i = 0; i < Math.max(x.length, y.length); i++) if ((x[i] ?? 0) !== (y[i] ?? 0)) return (x[i] ?? 0) - (y[i] ?? 0);
  return 0;
}

/** The live flow as the app names it: the folder, its version and the prefix of its notes ("Flow v3.5 - "). */
export interface LiveFlow extends FlowDir { folder: string; version: string; notePrefix: string }
/** A folder's flow: the version from its name, else from its index note among `names` (the folder's listing, when the
 *  name gives none), else FALLBACK_FLOW_VERSION. Pure, for the tests. */
export function flowInfo(fd: FlowDir, names?: string[]): LiveFlow {
  const folder = path.basename(fd.dir);
  const index = names ? indexVersionIn(names) : undefined;
  const version = FOLDER_RE.exec(folder)?.[1] ?? index ?? FALLBACK_FLOW_VERSION;
  return { ...fd, folder, version, notePrefix: notePrefixOf(version) };
}
/** The live flow, for the server (the folder is listed only when its name gives no version). Kept for LIVE_MS: every
 *  film state carries the version, and a state is built often. */
export async function liveFlow(): Promise<LiveFlow> {
  const now = Date.now();
  const k = env4Key();
  const hit = seenLive.__hhLiveFlow;
  if (hit && hit.key === k && now - hit.at < LIVE_MS) return hit.flow;
  const flow = await liveFlowNow();
  seenLive.__hhLiveFlow = { at: now, key: k, flow };
  return flow;
}
const LIVE_MS = 15_000;
const seenLive = globalThis as unknown as { __hhLiveFlow?: { at: number; key: string; flow: LiveFlow } };
// a change of HARNESS_FLOW_DIR (the tests) is never answered from the kept one
const env4Key = (): string => process.env.HARNESS_FLOW_DIR ?? '';
async function liveFlowNow(): Promise<LiveFlow> {
  const fd = await flowDir();
  if (FOLDER_RE.test(path.basename(fd.dir))) return flowInfo(fd);
  const names = await readdir(/*turbopackIgnore: true*/ fd.dir).catch(() => undefined);
  return flowInfo(fd, names);
}
/** The same with plain fs calls (the command line and the tests, never the server). */
export function liveFlowSync(): LiveFlow {
  const fd = flowDirSync();
  let names: string[] | undefined;
  if (!FOLDER_RE.test(path.basename(fd.dir))) { try { names = readdirSync(fd.dir); } catch { names = undefined; } }
  return flowInfo(fd, names);
}
/** A stage note's file in a flow folder, named by that folder's version: noteInFlow(<v3.5>, '12 Release') =
 *  "<v3.5>/Flow v3.5 - 12 Release.md". */
export const noteInFlow = (dir: string, name: string): string => path.join(dir, `Flow v${flowVersionOf(dir)} - ${name}.md`);

/** The folder's index note ("Film Flow v3.5.md"), when it is there: the one its name gives ("Film Flow v3.5 (draft)"
 *  → "Film Flow v3.5.md"), else the newest "Film Flow v<n>.md" in it (studio/flow). */
export function indexNoteOf(dir: string): string | undefined {
  const base = path.basename(dir).replace(/ \([^)]*\)$/, '');
  if (FOLDER_RE.test(base)) return existsSync(path.join(/*turbopackIgnore: true*/ dir, `${base}.md`)) ? `${base}.md` : undefined;
  let names: string[] = [];
  try { names = readdirSync(/*turbopackIgnore: true*/ dir); } catch { return undefined; }
  const v = indexVersionIn(names);
  return v ? `Film Flow v${v}.md` : undefined;
}

/** Writes the setting (whole or not at all); refuses a folder that is not there or has no index note. */
export function setFlowSetting(folder: string, file = flowSettingFile()): { ok: true; index: string } | { ok: false; why: string } {
  const dir = path.resolve(folder);
  try { if (!statSync(dir).isDirectory()) return { ok: false, why: `not a folder: ${dir}` }; } catch { return { ok: false, why: `no such folder: ${dir}` }; }
  const index = indexNoteOf(dir);
  if (!index) return { ok: false, why: `no index note in ${dir} (expected "Film Flow v<n>.md")` };
  mkdirSync(path.dirname(file), { recursive: true });
  const tmp = `${file}.${process.pid}.tmp`;
  writeFileSync(tmp, JSON.stringify({ folder: dir }, null, 2) + '\n');
  renameSync(tmp, file);
  return { ok: true, index };
}

/** The card's note among a folder's names: the first (by name) ending in "- Card.md". */
export const cardNoteIn = (names: string[]): string | undefined => names.filter((n) => n.endsWith('- Card.md')).sort()[0];

/** A note's text without its front matter (a first line "---" up to the next "---" line), trimmed. */
export function stripFrontMatter(md: string): string {
  const t = md.replace(/^﻿/, '');
  const m = /^---[ \t]*\r?\n[\s\S]*?\r?\n---[ \t]*(?:\r?\n|$)/.exec(t);
  return (m ? t.slice(m[0].length) : t).trim();
}

/** The card as given: front matter stripped, at most `cap` characters; `cut` when it was longer. */
export function cardText(md: string, cap = CARD_CAP): { text: string; cut: boolean } {
  const body = stripFrontMatter(md);
  return body.length > cap ? { text: body.slice(0, cap), cut: true } : { text: body, cut: false };
}

/** The lines that open the card in Alma's standing text. */
export function cardBlock(file: string, text: string): string {
  return `The film flow's card (${file}): the rules that hold at every moment of a film. The harness gives it again right after each compaction of your context.\n\n${text}`;
}

export interface Card { file: string; text: string }

/** The live folder's card, read fresh; undefined when there is none or the folder could not be read (one log line). */
export async function readCard(): Promise<Card | undefined> {
  try {
    const { dir } = await flowDir();
    const names = await readdir(/*turbopackIgnore: true*/ dir).catch(() => undefined);
    if (!names) {
      log(`the flow folder could not be read: ${dir}; Alma starts without the card`);
      return undefined;
    }
    const name = cardNoteIn(names);
    if (!name) return undefined; // an older flow with no card: nothing added
    const file = path.join(/*turbopackIgnore: true*/ dir, name);
    const md = await readFile(/*turbopackIgnore: true*/ file, 'utf8').catch(() => undefined);
    if (md === undefined) {
      log(`the card could not be read: ${file}; Alma starts without it`);
      return undefined;
    }
    const c = cardText(md);
    if (c.cut) log(`the card is over ${CARD_CAP} characters (${stripFrontMatter(md).length}): only the first ${CARD_CAP} are given to Alma (${file})`);
    if (!c.text) return undefined;
    return { file, text: c.text };
  } catch (e) {
    log(`could not read the card (${String(e)}); Alma starts without it`);
    return undefined;
  }
}

/** Alma's environment with the card's file for the hook (removed when there is no card). */
export function withCardEnv<E extends Record<string, string | undefined>>(env: E, card: Card | undefined): E {
  const e: Record<string, string | undefined> = env;
  delete e[CARD_VAR];
  delete e[CARD_CAP_VAR];
  if (card) {
    e[CARD_VAR] = card.file;
    e[CARD_CAP_VAR] = String(CARD_CAP);
  }
  return env;
}
