// What the record page's server keeps in memory: on globalThis, since every route bundle that loads a module has to see the same.
// It outlives a change of the code while the app runs (the dev server after an update), so what is found there may be an older
// code's. It is used when it has the shape of now, with all that is running in it; else the state starts fresh. What the older
// code began ends with the older state, which it still holds.
const G = globalThis as unknown as Record<string, unknown>;

const kind = (x: unknown): string => Object.prototype.toString.call(x);
/** Every part that a fresh one has is there, and of its kind (a Map, a Set, a list, a yes or no). */
function fits<T>(had: unknown, fresh: T): had is T {
  if (kind(had) !== kind(fresh)) return false;
  return kind(fresh) !== '[object Object]' || Object.entries(fresh as object).every(([k, v]) => fits((had as Record<string, unknown>)[k], v));
}

/** The state of this name. An empty Map does not show what goes into it: raise `version` when that changes. */
export function shared<T extends object>(name: string, version: number, fresh: T): T {
  const key = version > 1 ? `${name}${version}` : name;
  const had = G[key];
  if (fits(had, fresh)) return had;
  G[key] = fresh;
  return fresh;
}
