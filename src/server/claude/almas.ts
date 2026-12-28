// Where the web app reaches a film's Alma (docs/keeper.md). With HARNESS_KEEPER unset (the default) these are the
// in-process AlmaSessions of process.ts, exactly as before; with HARNESS_KEEPER=1 they are the mirrors of the keeper's
// sessions (src/server/keeper/client.ts), and every change is a call to the keeper.
import type { AlmaModel, HarnessContext, TaskCard, ThreadEvent, ThreadInfo } from '../types';
import { keeperOn } from '../keeper/protocol';
import { keeperClient } from '../keeper/client';
import { followAccountsFile } from './accounts';
import { allAlmas, findTaskOwner, getAlma, onServerStart, reserveChanged } from './process';

/** What the web app uses of a film's session: an AlmaSession has all of it, and so has a keeper mirror. */
export interface AlmaHandle {
  readonly film: string;
  readonly cwd: string;
  readonly busy: boolean;
  readonly midTurn: boolean;
  /** Keeper mirrors only, once: events after this moment happened while no web app was connected (the notify hub's news). */
  takeGap?(): number | undefined;
  currentSessionId(): Promise<string | undefined>;
  info(): ThreadInfo;
  /** info() for a page that opens (process.ts). */
  freshInfo(): Promise<ThreadInfo>;
  runningTasks(): TaskCard[];
  liveEvents(): ThreadEvent[];
  hiddenIds(): ReadonlySet<string>;
  hide(ids: string[], resultId?: string): void;
  learnEnded(from: { get(id: string): TaskCard | undefined }): void;
  currentSeq(): number;
  seqFor(ev: ThreadEvent): number;
  eventsSince(seq: number): ThreadEvent[] | undefined;
  subscribe(fn: (ev: ThreadEvent) => void, onInfo?: (info: ThreadInfo) => void): () => void;
  /** `key`: the same key again is the same message (keeper only; in process it is not needed). */
  send(text: string, context?: HarnessContext, key?: string): Promise<ThreadEvent>;
  /** Where a message is that send() took (process.ts); undefined for one nobody knows any more. */
  messageAt(id: string): 'waiting' | 'out' | 'dropped' | undefined | Promise<'waiting' | 'out' | 'dropped' | undefined>;
  interrupt(): Promise<{ ok: boolean; error?: string }>;
  setModel(model: AlmaModel): Promise<{ ok: boolean; error?: string }>;
  stopTask(id: string): Promise<{ ok: boolean; error?: string }>;
  messageTask(id: string, message: string): Promise<{ ok: boolean; error?: string; event?: ThreadEvent }>;
  /** A line in the thread now and a note on her next message (a take's count off its plan, server/edit/shots.ts). */
  tellNext(line: string, note: string): void;
  /** A line in the thread now and a note to her as a message of its own, queued like any (a render she asked for is over). */
  tellNow(line: string, note: string): void;
}

// read once per server process, at the first use: the switch takes effect with a restart. Kept on globalThis, so a dev
// hot reload (Next reloads .env.local when it changes) never flips a running server between the two ways
const flag = globalThis as unknown as { __almaViaKeeper?: boolean };
export function viaKeeper(): boolean {
  return (flag.__almaViaKeeper ??= keeperOn());
}

/** The film's Alma. */
export function alma(film: string): AlmaHandle {
  return viaKeeper() ? keeperClient().mirror(film) : getAlma(film);
}
/** Every film's Alma this server knows of (the notify hub attaches to each). */
export function almaList(): AlmaHandle[] {
  return viaKeeper() ? keeperClient().allMirrors() : allAlmas();
}
/** The film's Alma that owns a sub-agent card (tool_use id, task id or agent id). */
export async function taskOwner(id: string): Promise<AlmaHandle | undefined> {
  if (!viaKeeper()) return findTaskOwner(id);
  const c = keeperClient();
  const film = (await c.call('findTaskOwner', undefined, { id })) as string | null;
  return film ? c.mirror(film) : undefined;
}
/** The reserve switch was flipped: every Alma moves to the new footing at her next quiet moment. */
export async function reserveChangedAll(): Promise<void> {
  if (!viaKeeper()) return reserveChanged();
  await keeperClient().call('reserveChanged');
}

/** Once per server process (instrumentation): in process, the orphan sweep and the stop at exit; with the keeper, the
 *  connection (a keeper is started if none answers) and the web app never ends an Alma itself. */
export async function startAlmaLayer(): Promise<void> {
  if (!viaKeeper()) return onServerStart();
  followAccountsFile(); // the keeper moves films between accounts; this process reads the record it writes
  keeperClient().start();
}
