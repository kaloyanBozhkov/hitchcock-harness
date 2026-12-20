// The Film Flow version, as the app names it. The live version and the prefix of its notes ("Flow v3.5 - ") come from
// the flow folder, server-side (src/server/flow.ts liveFlow(): the index note "Film Flow v<n>.md" in studio/flow, or the
// folder's own name when it is a "Film Flow v<n>" folder); pages get the version with the film's state (FilmState.flow).
// What is here: the fallback used only when the folder gives none, the note-name rule and the version tests.
// No server imports: the pages read it too. A new version of the flow changes nothing here.
export const FALLBACK_FLOW_VERSION = '3.5';
/** The prefix of a version's notes: "Flow v3.5 - ". */
export const notePrefixOf = (version: string): string => `Flow v${version} - `;
/** A stage note of a version by its number and name: flowNoteOf('3.5', '12 Release') = "Flow v3.5 - 12 Release". */
export const flowNoteOf = (version: string, name: string): string => `${notePrefixOf(version)}${name}`;

/** "3.10" against "3.5", part by part; a missing part is 0. */
export function cmpFlowVersion(a: string, b: string): number {
  const x = a.split('.').map(Number), y = b.split('.').map(Number);
  for (let i = 0; i < Math.max(x.length, y.length); i++) if ((x[i] ?? 0) !== (y[i] ?? 0)) return (x[i] ?? 0) - (y[i] ?? 0);
  return 0;
}
/** The version from which the previz approval is also the go for the first takes (D12) and the film has one yes at the
 *  end, on the master (D19): no second approval before the takes, no yes on the cut, the 1080p or the mix. */
export const ONE_APPROVAL_FROM = '3.5';
/** True when the live flow (a state's `flow.version`) has the one approval. Unknown: false (the app as it was). */
export const oneApproval = (version: string | undefined): boolean => !!version && /^\d+(\.\d+)*$/.test(version) && cmpFlowVersion(version, ONE_APPROVAL_FROM) >= 0;
