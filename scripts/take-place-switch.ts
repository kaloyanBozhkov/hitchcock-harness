// npm run take-place:switch -- --film <slug> [--on | --off]
// The placing engine for one film (src/server/edit/placeSettings.ts): on by default for every film; --off turns it off,
// --on turns it on again (the takes that land from then are filed by themselves; the ones before by
// `npm run take-place:apply`). Writes the film's entry of the app's own harness/place-engine.json (HARNESS_DIR when
// set), nothing in the film. With no flag it says how the film is set. The app reads the file at every look; nothing
// needs restarting.
import { placeSettingsOf, setPlaceSettings, type PlaceSettings } from '../src/server/edit/placeSettings';

const args = process.argv.slice(2);
const val = (k: string) => { const i = args.indexOf(k); return i >= 0 ? args[i + 1] : undefined; };
(async () => {
  const film = val('--film');
  if (!film) { console.log('usage: npm run take-place:switch -- --film <slug> [--on | --off]'); process.exit(1); }
  const change: Partial<PlaceSettings> = {};
  if (args.includes('--on')) change.on = true;
  if (args.includes('--off')) change.on = false;
  const s = Object.keys(change).length ? await setPlaceSettings(film, change) : await placeSettingsOf(film);
  console.log(`${film}: the placing engine is ${s.on ? (s.since ? `on since ${new Date(s.since).toISOString()}` : 'on for every take') : 'off'} · engine ${s.engine}`);
})();
