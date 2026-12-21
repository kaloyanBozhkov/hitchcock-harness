// One setting from the app's .env.local, read fresh at each use (a change needs no restart), else from the server's
// environment. The line rule: NAME=value or export NAME=value, quotes stripped, the last line wins (the studio's fal
// client reads .env.local by the same rule: studio/tools/fal/fallib.py, setting()).
import { readFileSync } from 'node:fs';
import path from 'node:path';

/** A value from .env.local in the app's folder, read fresh each time, else from the server's environment. */
export function envLocal(name: string): string | undefined {
  try {
    const text = readFileSync(path.join(process.cwd(), '.env.local'), 'utf8');
    let found: string | undefined;
    for (const raw of text.split('\n')) {
      const m = new RegExp(`^\\s*(?:export\\s+)?${name}\\s*=(.*)$`).exec(raw);
      if (!m) continue;
      let v = m[1].trim();
      if ((v.startsWith('"') && v.endsWith('"')) || (v.startsWith("'") && v.endsWith("'"))) v = v.slice(1, -1);
      found = v;
    }
    if (found !== undefined) return found;
  } catch {
    // no .env.local: the environment below
  }
  return process.env[name];
}
