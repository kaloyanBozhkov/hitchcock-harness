// The browser behind kept.ts: IndexedDB, one table of keys and values, and the Web Locks that a closed tab lets go of. Where one of them is
// missing or refuses (a private window, a full phone), every write fails, and the page says that it has to stay open.
import type { Lock, Shelf } from './kept';

const [NAME, TABLE] = ['hitchcock-talk', 'sound'];

let opened: Promise<IDBDatabase> | undefined;
function open(): Promise<IDBDatabase> {
  opened ??= new Promise((done, failed) => {
    const r = indexedDB.open(NAME, 1);
    r.onupgradeneeded = () => { r.result.createObjectStore(TABLE); };
    r.onsuccess = () => {
      // Safari may close it under a page that was long in the background: the next one to ask opens it again
      r.result.onclose = () => { opened = undefined; };
      r.result.onversionchange = () => { r.result.close(); opened = undefined; };
      done(r.result);
    };
    r.onerror = () => failed(r.error);
  });
  opened.catch(() => { opened = undefined; });
  return opened;
}

/** One request in one transaction; over when it is really written. */
async function ask<T>(mode: IDBTransactionMode, run: (s: IDBObjectStore) => IDBRequest<T>): Promise<T> {
  const db = await open();
  return new Promise((done, failed) => {
    let t: IDBTransaction;
    try { t = db.transaction(TABLE, mode); } catch (e) { opened = undefined; throw e; }
    const r = run(t.objectStore(TABLE));
    t.oncomplete = () => done(r.result);
    t.onabort = t.onerror = () => failed(t.error ?? r.error);
  });
}
const from = (prefix: string): IDBKeyRange => IDBKeyRange.bound(prefix, `${prefix}\uffff`);

export const shelf: Shelf = {
  read: <T>(prefix: string) => ask<T[]>('readonly', (s) => s.getAll(from(prefix))),
  keys: async (prefix) => (await ask('readonly', (s) => s.getAllKeys(from(prefix)))).map(String),
  write: async (key, value) => { await ask('readwrite', (s) => s.put(value, key)); },
  clear: async (prefix) => { await ask('readwrite', (s) => s.delete(from(prefix))); },
};

export const lock: Lock = async (name, run) => {
  if (!navigator.locks) throw new Error('no locks here');
  await navigator.locks.request(`talk/${name}`, run);
};
