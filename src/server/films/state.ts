// FilmState: everything a film's pages render, assembled from its files only.
// The contract's fields are filled where the files say so; what the contract has no field for rides
// in `extra` (film level) and `more` (on characters, locations, scenes, takes, spend lines).
import { createHash } from 'node:crypto';
import path from 'node:path';
import type { Cost, FilmState, Round, SoundSummary } from '../types';
import { harnessConfig } from '../config';
import { videoOf } from '@/lib/video';
import { readBrief } from './read/brief';
import { readCut, readRecordAhead } from './read/cut';
import { withTimeline } from '../edit/state';
import { readCharacters, type CharacterRefX } from './read/cast';
import { readLocations, type LocationRefX } from './read/locations';
import { readPost } from './read/post';
import { masterYesOf, readMaster } from './read/master';
import { liveFlow } from '../flow';
import { readPreviz, type PrevizInfo } from './read/previz';
import { readQC } from './read/qc';
import { readPickupWork } from './read/pickups';
import { feedSummary, isWaiting, readFeed } from './read/feed';
import { markSettled } from './read/settled';
import { tellSettled } from './settledNotes';
import { readRemoved } from '../actions/removed';
import { readAnswers } from '../actions/answers';
import { approvedByButton } from '@/components/lib/approve';
import { isRemovedAnswer } from '@/components/lib/remove';
import { aboutLook, answeredStanding } from '@/components/lib/derive';
import { filmVideo } from '@/lib/video';
import { soundCounts } from './read/sound';
import { readResearch } from './read/research';
import { readStory } from './read/story';
import { withSettled } from '@/lib/story-settled';
import { readReview } from './read/review';
import { readScenes, type PickupInfo, type SceneRefX } from './read/scenes';
import { readScript } from './read/script';
import { readSceneNames } from './read/sceneNames';
import { addCosts, readSpend, type SpendLineX } from './read/spend';
import { readTasteAll, tasteFor, type TastePickX } from './read/taste';
import { findFilm, type FilmRefX } from './registry';
import { list, Warnings, type FilmCtx } from './util';
import { characterRowTest } from '../../lib/spendMatch';

export interface FilmExtra {
  layout?: 'blocks' | 'generations';
  previz?: PrevizInfo;
  review?: { title?: string; subtitle?: string; deliveryFolder?: string; sections: number };
  unassignedPickups: PickupInfo[];
  /** Spend per character (rows labelled with its ID or naming it) and per scene (its takes and pick-ups). */
  costs: { characters: Record<string, Cost>; scenes: Record<string, Cost>; unpricedLines: number };
  counts: { characters: number; scenes: number; takes: number; pickups: number; spendLines: number; tastePicks: number; scriptLines: number };
}
/** FilmState with the side channels typed; assignable to the contract's FilmState. */
export type FilmStateX = Omit<FilmState, 'film' | 'characters' | 'locations' | 'scenes' | 'spend' | 'taste'> & {
  film: FilmRefX;
  characters: CharacterRefX[];
  locations: LocationRefX[];
  scenes: SceneRefX[];
  spend: { lines: SpendLineX[]; total: Cost; charged?: Cost; refunded?: Cost };
  taste: TastePickX[];
  warnings: string[];
  extra: FilmExtra;
};

/** The scenes' shown names, only when the film has some (a film without keeps its state, and its hash, as it was). */
async function sceneNamesOf(film: FilmRefX, scenes: SceneRefX[]): Promise<{ sceneNames?: Record<string, string> }> {
  const names = await readSceneNames(film.slug, film.folder, scenes.map((s) => s.id));
  return Object.keys(names).length ? { sceneNames: names } : {};
}

export async function buildFilmState(film: FilmRefX): Promise<FilmStateX> {
  const warn = new Warnings();
  const ctx: FilmCtx = { dir: film.folder, warn };
  const cfg = harnessConfig();
  const repoForTaste = film.repo || cfg.filmRepo;

  const briefRead = readBrief(ctx);
  const [brief, script, spend, tasteAll, previz, post, qc] = await Promise.all([
    briefRead,
    readScript(ctx),
    readSpend(ctx),
    readTasteAll(repoForTaste, warn),
    readPreviz(ctx),
    readPost(ctx),
    briefRead.then((b) => readQC(ctx, (scene) => videoOf({ video: b?.video }, scene).backend === 'blender')),
  ]);
  const taste = tasteFor(tasteAll, [film.title, film.workingTitle]);
  const spendLines = spend?.lines ?? [];

  const pickupFolders = [
    ...(await list(path.join(film.folder, 'blocks'))),
    ...(await list(path.join(film.folder, 'generations'))),
  ].filter((e) => e.dir && /^FIX-/.test(e.name)).map((e) => e.name);
  const review = await readReview(ctx, pickupFolders);
  const feed = await readFeed(ctx, film.slug);
  const removed = await readRemoved(film.slug);
  for (const w of feed.warnings) if (!warn.list.includes(w)) warn.list.push(w);
  const { scenes, layout, unassignedPickups } = await readScenes(ctx, spendLines, review?.misses ?? [], brief?.video);

  // the record's cut, plus the harness's own timeline versions (cut/v<n>.json, build step 4a)
  const cut = await withTimeline(film.slug, film.folder, film.repo || cfg.filmRepo, film.title, await readCut(ctx, scenes, post?.cuts ?? [], post?.masters ?? []));
  // the cards the user's own edit probably settled: marked, never answered; read only
  await markSettled(ctx.dir, feed.cards, cut?.versions).catch(() => undefined);
  // and Alma is told, once per card and edit, with her next message
  void tellSettled(film.slug, feed.cards).catch(() => undefined);
  // the timeline's "(to confirm)" clips (facts the migration could not settle) badge their takes until the user confirms
  if (cut?.current) {
    const tl = cut.current;
    for (const t of tl.tracks) {
      if (t.kind !== 'video') continue;
      for (const c of t.clips) {
        if (!c.takeRef || !/\(to confirm\)/i.test(c.label ?? '')) continue;
        const take = scenes.find((x) => x.id === c.takeRef!.scene)?.takes.find((k) => k.id === c.takeRef!.take);
        if (!take) continue;
        const frames = Math.round(((c.out - c.in) / (c.speed && c.speed > 0 ? c.speed : 1)) * tl.fps);
        take.placement ??= { cut: `cut ${tl.version}`, fps: tl.fps, pieces: [{ at: Math.round(c.at * tl.fps), frames, sourceIn: Math.round(c.in * tl.fps) }], frames };
        take.placement.toConfirm = true;
      }
    }
  }
  // a cut the terminal workflow rendered after the newest timeline version: the Edit page asks Alma to catch up
  if (cut?.current) {
    // a finished film or a 1080p file is not a cut change: only other renders of the cut can be ahead of the timeline
    const done = new Set(post?.finals ?? []);
    const ahead = await readRecordAhead(ctx, (post?.cuts ?? []).filter((f) => !done.has(f) && !/1080|final|as-posted/i.test(f.split('/').pop()!)));
    if (ahead) cut.recordAhead = ahead;
  }

  const delivered = film.status === 'delivered';
  const characters = await readCharacters(ctx, script, taste, delivered, brief?.video?.backend === 'blender');
  // a yes the user gave on a sheet's own card (a card that asks, at the sheet step, for that character) approves it,
  // the same as the taste.md row the reader looks for (12 Nov: sheets locked by button kept asking at the gate)
  // and a yes given with the button in "Waiting for you", kept in the harness's own record
  const stored = await readAnswers(film.slug);
  for (const c of characters) {
    if (!c.sheet?.path || c.sheet.approved) continue;
    if (approvedByButton(stored, { kind: 'sheet', id: c.id, path: c.sheet.path })) { c.sheet.approved = true; continue; }
    // (a card Alma closed because the user removed it is no yes)
    // a form's sheet (C01a) by the form named on the card, whose ids hold its character (derive.ts aboutLook)
    if (feed.cards.some((k) => k.place === 'sheet' && aboutLook(k, c.id) && k.ask?.kind === 'yes' && k.ask.answer && !isRemovedAnswer(k.ask.answer.option))) c.sheet.approved = true;
  }

  // the scene files name the location (the truth) and the props each scene uses
  const sceneLocations = new Map<string, string>();
  const sceneLoc = new Map<string, string>();
  const propScenes = new Map<string, Set<string>>();
  for (const s of scenes) {
    const lid = s.more.locationIds[0];
    if (lid) {
      sceneLoc.set(s.id, lid);
      if (s.more.locationName && !sceneLocations.has(lid)) sceneLocations.set(lid, s.more.locationName);
    }
    for (const p of s.more.props) {
      if (!propScenes.has(p)) propScenes.set(p, new Set());
      propScenes.get(p)!.add(s.id);
    }
  }
  const onBlender = filmVideo({ video: brief?.video }).backend === 'blender';
  const readLocs = await readLocations(ctx, script?.names ?? new Map(), sceneLocations, propScenes, sceneLoc, taste, onBlender);
  // a Blender film can play before a plain colour: once its script is locked, only the places it names (its ID table, a scene's
  // heading, a scene file) are waited for
  const colourKnown = onBlender && !!script?.versions.some((v) => v.locked);
  const named = new Set([...(script?.names.keys() ?? []), ...sceneLoc.values(), ...(script?.markdown.match(/^### S.*$/gm) ?? []).flatMap((h) => h.match(/\bL\d+\b/g) ?? [])].filter((id) => /^L\d/.test(id)));
  const locations = colourKnown ? readLocs.map((l) => (named.has(l.id) ? l : { ...l, unused: true as const })) : readLocs;
  const plainColour = colourKnown && !named.size;

  // a character's rows: its ID in the row's label (C01, E-C01, whole word), never a name in the purpose
  const charCosts: Record<string, Cost> = {};
  const labelled = spendLines.some((l) => !!l.more.label);
  for (const c of characters) {
    const mine = characterRowTest(c.id, c.name, labelled);
    const lines = spendLines.filter((l) => mine(l.more.label, l.what));
    if (lines.length) charCosts[c.id] = addCosts(lines.map((l) => l.cost));
  }
  // a scene's cost: when the record labels its rows ("S3 prompt v5, take 1", "FIX-S3-grin take 2"), every row of
  // stages 6 to 8 and every pick-up row whose label names that scene, pick-ups and refunds included; the rows no single scene owns (probes,
  // a reel across S2 and S3) are the scenes' rest. Older records without labels: the takes' and pick-ups' own costs.
  const sceneCosts: Record<string, Cost> = {};
  let scenesRest: FilmStateX['scenesRest'];
  if (labelled) {
    const per = new Map<string, Cost[]>();
    const rest: SpendLineX[] = [];
    for (const l of spendLines) {
      // stages 6 to 8, and a pick-up (FIX-…) whatever stage logged it (the S5 jar edit sits under 9 Edit)
      if (!/^[678]\b/.test(l.more.stage ?? '') && !/^FIX-/.test(l.more.label ?? '')) continue;
      const sid = sceneOfLabel(l.more.label);
      if (sid && scenes.some((x) => x.id === sid)) per.set(sid, [...(per.get(sid) ?? []), l.cost]);
      else rest.push(l);
    }
    for (const [sid, costs] of per) sceneCosts[sid] = addCosts(costs);
    if (rest.length) {
      const items = [...new Set(rest.map((l) => restName(l.more.label ?? l.what)))];
      scenesRest = { cost: addCosts(rest.map((l) => l.cost)), rows: rest.length, items };
    }
  } else {
    for (const s of scenes) {
      const costs = s.takes.map((t) => t.cost).filter((c): c is Cost => !!c);
      if (costs.length) sceneCosts[s.id] = addCosts(costs);
    }
  }

  // Lift what the contract now carries (integration, 8 Nov) out of the side channels.
  for (const c of characters) {
    c.cost = charCosts[c.id];
    for (const part of [c.face, c.wardrobe, c.voice]) markPick(part?.rounds, part?.pick?.candidateId);
  }
  for (const l of locations) for (const p of l.more.picks) markPick(l.styleImages, p.candidateId);
  for (const s of scenes) {
    const lid = s.more.locationIds[0];
    if (lid) s.location = [lid, s.more.locationName].filter(Boolean).join(' ');
    s.cost = sceneCosts[s.id];
  }
  for (const l of spendLines) {
    const m = l.more;
    l.details = { stage: m.stage, label: m.label, units: m.units, rate: m.rate, unpriced: m.unpriced };
  }

  if (!brief) warn.add('brief.md', 'missing');
  if (!script && film.flow === 'video-driven') warn.add('script.md', 'missing');
  if (!spend && film.flow === 'video-driven') warn.add('spend.md', 'missing');

  const takes = scenes.reduce((n, s) => n + s.takes.filter((t) => t.kind === 'take').length, 0);
  const pickups = scenes.reduce((n, s) => n + s.takes.filter((t) => t.kind === 'pickup').length, 0);
  const state: FilmStateX = {
    film,
    brief: brief ? { path: brief.path, markdown: brief.markdown } : undefined,
    script: script
      ? { versions: script.versions, current: script.current, lines: script.lines, markdown: script.markdown }
      : undefined,
    characters,
    locations,
    ...(plainColour ? { plainColour } : {}),
    scenes,
    spend: { lines: spendLines, total: spend?.total ?? {}, charged: spend?.charged, refunded: spend?.refunded },
    taste,
    reviewCardsPath: review?.path,
    ...(await sceneNamesOf(film, scenes)),
    // the video route, only when the brief has a Video line (a film without keeps its state, and its hash, as it was)
    ...(brief?.video ? { video: brief.video } : {}),
    ...(brief?.voices ? { voices: brief.voices } : {}),
    previz: previz ? { film: previz.film.map((f) => ({ version: f.version, path: f.path })), storyboards: previz.storyboards } : undefined,
    post,
    cut,
    master: await readMaster(ctx, post, cut, feed.cards, feed.cards.filter(isWaiting)),
    qc,
    scenesRest,
    feed: feed.cards.length ? feedSummary(feed) : undefined,
    // what the user removed from "Waiting for you": the harness's own record, never the film's
    ...(removed.length ? { removed } : {}),
    sound: withMasterYes(await soundCounts(ctx), masterYesOf(feed.cards)),
    pickups: await readPickupWork(ctx, scenes, unassignedPickups, qc),
    research: await readResearch(ctx),
    story: withSettled(await readStory(ctx), script),
    flow: { version: (await liveFlow()).version },
    updatedAt: new Date().toISOString(),
    // sorted: the readers run side by side and add theirs in the order they finish, which gave the same content a new
    // hash (a new stamp, a `changed` instead of `same`, a 200 instead of a 304) about half the time (review)
    warnings: [...warn.list].sort(),
    extra: {
      layout,
      previz,
      review: review ? { title: review.title, subtitle: review.subtitle, deliveryFolder: review.deliveryFolder, sections: review.sections } : undefined,
      unassignedPickups,
      costs: { characters: charCosts, scenes: sceneCosts, unpricedLines: spendLines.filter((l) => l.more.unpriced).length },
      counts: {
        characters: characters.length,
        scenes: scenes.length,
        takes,
        pickups,
        spendLines: spendLines.length,
        tastePicks: taste.length,
        scriptLines: script?.lines.length ?? 0,
      },
    },
  };
  // the cards answered and not applied yet that stand for the app's own entry of the same question
  if (state.feed) {
    const answered = answeredStanding(state as unknown as FilmState, feed.cards);
    if (answered.length) state.feed.answered = answered;
  }
  return state;
}

/** The scene a spend label names: "S3 prompt v5, take 1" → S3; a pick-up "FIX-call-S2a take 1" → S2; a pick-up
 *  across scenes ("FIX-S2S3-gull") or a probe → undefined. */
function sceneOfLabel(label: string | undefined): string | undefined {
  if (!label) return undefined;
  const direct = /^(S\d+(?:\.\d+)?)\b/.exec(label);
  if (direct) return direct[1];
  const fix = /^FIX-[\w-]+/.exec(label);
  if (!fix) return undefined;
  const ids = [...new Set([...fix[0].matchAll(/S(\d+(?:\.\d+)?)/g)].map((m) => `S${m[1]}`))];
  return ids.length === 1 ? ids[0] : undefined;
}

/** "name matrix probe 7 (generations/…)" → "name matrix probe 7"; "FIX-S2S3-gull take 1, prompt v1: …" → "FIX-S2S3-gull take 1". */
const restName = (label: string): string => label.replace(/\s*[(:,].*$/, '').trim();

/** Marks the round a pick came from: the round whose candidates include the picked id. */
function markPick(rounds: Round[] | undefined, id: string | undefined): void {
  if (!rounds || !id) return;
  const r = rounds.find((x) => x.candidates.some((k) => k.id === id));
  if (r) r.pick = id;
}

// Survive Next.js dev reloads: one cache per process, shared with the watcher.
interface Cached {
  promise: Promise<FilmStateX>; at: number; seq: number; used: number; settled: boolean;
  /** The registry's entry the state was built from (as JSON), and when it was last found unchanged. */
  ref: string; refAt: number;
}
/** The last state's content (a hash without its stamp) and the stamp it carried, per film: a state built again with
 *  the same content and no change seen in between keeps the stamp, so it is the same frame and is not pushed again. */
interface Stamp { hash: string; stamp: string; gen: number }
type BuiltListener = (slug: string, state: FilmStateX) => void;
const g = globalThis as unknown as {
  __filmStateCache?: Map<string, Cached>; __filmStateWatchedSince?: Map<string, number>; __filmStateBuilt?: Set<BuiltListener>;
  __filmStateStamps?: Map<string, Stamp>; __filmStateGens?: Map<string, number>; __filmStateSeq?: { n: number };
};
const cache = (g.__filmStateCache ??= new Map());
const watchedSince = (g.__filmStateWatchedSince ??= new Map());
const built = (g.__filmStateBuilt ??= new Set());
const stamps = (g.__filmStateStamps ??= new Map());
const gens = (g.__filmStateGens ??= new Map());
/** Orders builds and watch starts exactly (two in the same millisecond included). */
const seq = (g.__filmStateSeq ??= { n: 0 });

/** Told each film state built afresh, whoever asked for it (a page, the folder watcher, the notify hub): the hub counts
 *  the film's "Waiting for you" from it at no extra cost (src/server/claude/notify.ts). */
export function onFilmStateBuilt(fn: BuiltListener): () => void {
  built.add(fn);
  return () => { built.delete(fn); };
}

/** How long a state is trusted with no watcher on the film's folder (tests set it shorter). */
const UNWATCHED_MS = Number(process.env.HARNESS_STATE_UNWATCHED_MS || 5_000);
/** The ceiling while a watcher runs (it tells of every change, invalidateFilmState): a change it missed (the drive
 *  remounted, a file deeper than it looks) still shows after this. */
const WATCHED_MS = 10 * 60_000;
/** The registry's part of a kept state (status, stage, the delivery folders: from folders no watch sees; the registry
 *  refreshes itself once a minute) is looked at again when older than this: changed, the state is built again. */
const REF_MS = Number(process.env.HARNESS_STATE_REF_MS || 60_000);
/** At most this many film states are kept (2 to 10 MB each); the oldest used goes first. Unwatched ones older than
 *  UNWATCHED_MS are dropped at once: they would be built again anyway. */
export const MAX_STATES = 6;

/** The watcher says when it starts and stops looking at a film's folder. A state built after the watch began is
 *  trusted while it runs: every change after that comes as an invalidation. One built before is not (a change in
 *  between was seen by no one): it is dropped. */
export function markWatched(slug: string, on: boolean): void {
  if (!on) { watchedSince.delete(slug); return; }
  const since = ++seq.n;
  watchedSince.set(slug, since);
  const hit = cache.get(slug);
  if (hit && hit.seq < since) cache.delete(slug);
}

/** True when the film has a state kept that is trusted now. */
function trusted(slug: string, hit: Cached, now: number): boolean {
  const since = watchedSince.get(slug);
  if (since !== undefined && hit.seq > since && now - hit.at < WATCHED_MS) return true;
  return now - hit.at < UNWATCHED_MS;
}

export interface StateDeps { find: (slug: string) => Promise<FilmRefX | undefined>; build: (film: FilmRefX) => Promise<FilmStateX> }
const realDeps: StateDeps = { find: findFilm, build: buildFilmState };

/** The film's state. While a watcher runs on its folder (a page open, or left in the last ten minutes) it is kept until
 *  something changes; with none it is rebuilt when older than a few seconds, so a film Alma finished overnight never
 *  reads as it stood when the last page closed. `deps`: for tests. */
export async function getFilmState(slug: string, deps: StateDeps = realDeps): Promise<FilmStateX | undefined> {
  const now = Date.now();
  const hit = cache.get(slug);
  if (hit && trusted(slug, hit, now)) {
    hit.used = now;
    // the registry's part looked at again behind the answer (finding the film can rebuild the registry: ~0.1 s); when it
    // changed, the state is dropped and the watcher pushes the rebuilt one to the pages (onFilmRefChanged)
    if (now - hit.refAt >= REF_MS && hit.settled) {
      hit.refAt = now;
      void refChanged(slug, hit, deps).then((changed) => { if (changed) for (const fn of refListeners) { try { fn(slug); } catch { /* a listener's own trouble */ } } }, () => undefined);
    }
    return hit.promise;
  }
  // the registry (status, stage, the delivery folders) refreshes itself once a minute
  const film = await deps.find(slug);
  if (!film) return undefined;
  const gen = gens.get(slug) ?? 0;
  const entry: Cached = { promise: deps.build(film).then((s) => stampState(slug, s, gen)), at: Date.now(), seq: ++seq.n, used: Date.now(), settled: false, ref: refJson(film), refAt: Date.now() };
  cache.set(slug, entry);
  trimCache(entry);
  entry.promise.then((state) => {
    entry.settled = true;
    for (const fn of built) {
      try { fn(slug, state); } catch { /* a listener's own trouble */ }
    }
  }, () => {
    entry.settled = true;
    if (cache.get(slug) === entry) cache.delete(slug);
  });
  return entry.promise;
}

const refJson = (film: FilmRefX | undefined): string => JSON.stringify(film ?? null);
const refListeners = ((globalThis as unknown as { __filmRefListeners?: Set<(slug: string) => void> }).__filmRefListeners ??= new Set());
/** Told when a kept state was dropped because the registry's part of it changed (found on a read): the watcher pushes. */
export function onFilmRefChanged(fn: (slug: string) => void): () => void {
  refListeners.add(fn);
  return () => { refListeners.delete(fn); };
}

/** True (and the kept state dropped, with a new stamp to come) when the registry's entry for the film is no longer the
 *  one the kept state was built from; false when it is (looked at again after REF_MS). */
async function refChanged(slug: string, hit: Cached, deps: StateDeps): Promise<boolean> {
  const film = await deps.find(slug).catch(() => undefined);
  if (cache.get(slug) !== hit) return true;   // replaced meanwhile: the caller builds or finds the newer one
  if (film && refJson(film) === hit.ref) { hit.refAt = Date.now(); return false; }
  invalidateFilmState(slug);
  return true;
}

/** For the watcher's look every minute: true when the film's kept state was built from a registry entry that has
 *  changed since (it is then dropped; the caller pushes the rebuilt one). */
export async function filmRefStale(slug: string, deps: StateDeps = realDeps): Promise<boolean> {
  const hit = cache.get(slug);
  if (!hit || !hit.settled || Date.now() - hit.refAt < REF_MS) return false;
  return refChanged(slug, hit, deps);
}

/** A state whose content is what the last one had, with no change told in between (`gen`), carries the last one's
 *  stamp (`updatedAt`): the pages see the same frame and fetch nothing again. A change told (a watch event, a poke)
 *  always gives a new stamp, even with the same content: pages fetch side files on a new stamp (the cut, the shot list). */
function stampState(slug: string, s: FilmStateX, gen: number): FilmStateX {
  const { updatedAt, ...rest } = s;
  const hash = createHash('sha1').update(JSON.stringify(rest)).digest('hex');
  const prev = stamps.get(slug);
  if (prev && prev.hash === hash && prev.gen === gen && (gens.get(slug) ?? 0) === gen) s.updatedAt = prev.stamp;
  else stamps.set(slug, { hash, stamp: updatedAt, gen });
  return s;
}

/** Drops unwatched states that are no longer trusted, then the least recently used beyond MAX_STATES (never `keep`). */
function trimCache(keep: Cached): void {
  const now = Date.now();
  for (const [slug, c] of cache) if (c !== keep && c.settled && !watchedSince.has(slug) && now - c.at >= UNWATCHED_MS) cache.delete(slug);
  while (cache.size > MAX_STATES) {
    let old: string | undefined;
    let oldUsed = Infinity;
    for (const [slug, c] of cache) if (c !== keep && c.settled && c.used < oldUsed) { old = slug; oldUsed = c.used; }
    if (!old) break;
    cache.delete(old);
  }
}

/** Something in the film changed (or may have): its kept state goes, and the next one gets a new stamp. */
export function invalidateFilmState(slug?: string): void {
  if (slug) {
    cache.delete(slug);
    gens.set(slug, (gens.get(slug) ?? 0) + 1);
  } else {
    cache.clear();
    for (const k of new Set([...gens.keys(), ...stamps.keys()])) gens.set(k, (gens.get(k) ?? 0) + 1);
  }
}

/** For tests: how many states are kept, and whether one is. */
export const filmStateCache = { size: (): number => cache.size, has: (slug: string): boolean => cache.has(slug) };

/** The Sound node's counts with the user's yes on a master beside them (either may be missing). */
function withMasterYes(counts: SoundSummary | undefined, yes: SoundSummary['masterYes']): SoundSummary | undefined {
  if (!yes) return counts;
  return { counts: counts?.counts ?? {}, masterYes: yes };
}
