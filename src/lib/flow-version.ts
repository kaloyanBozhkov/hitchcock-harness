// The Film Flow version the app follows, in one place: the names of the rules' notes in studio/flow ("Flow v3.4 - 12
// Release"). A new version of the flow changes this line (and the recipes that name its notes). No server imports:
// the pages read it too.
export const FLOW_VERSION = '3.4';
/** A stage note of the current flow by its number and name: flowNote('12 Release') = "Flow v3.4 - 12 Release". */
export const flowNote = (name: string) => `Flow v${FLOW_VERSION} - ${name}`;
