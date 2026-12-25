// npm run board:test
// The film's board as drawn (ASKS 46 and 47, the timeline design's FlowWaiting): its three rows, only Edit and Release
// after the gate, the steps that are no longer boxes opening under Edit, Previz read from each scene's previz (it said
// "not yet" on a film whose previz is one file per scene), and the people boxes in the
// Characters cards' own words. Pure: a sample film's state with a few fields changed.
import { castSampleState } from '../src/fixtures/cast';
import { BOX_OF, defaultOpen, flowOf, ORDER, PEOPLE, PLACES, THEN, type Flow } from '../src/components/lib/flow';
import { castBoxLines, castLine } from '../src/components/characters/Cards';
import { gateItems } from '../src/components/lib/derive';
import { backgroundLine, placeWords } from '../src/components/pages/backgroundLine';
import { castByKind } from '../src/components/lib/castKinds';
import { BLENDER_INTROS, INTROS, introSay, type IntroKey } from '../src/components/intro/intros';
import { sceneWords } from '../src/components/pages/takeStanding';
import { sceneNow } from '../src/components/lib/scenes';
import { earlySteps } from '../src/components/edit/early';
import type { FeedCard, FilmState, TakeRef } from '../src/server/types';
import { masterYesOf } from '../src/server/films/read/master';
import { cardsOf, CARD_TYPES } from '../src/server/films/read/feed';

let bad = 0, n = 0;
const ok = (name: string, cond: boolean, got?: unknown): void => { n++; if (!cond) { bad++; console.error(`✗ ${name}${got === undefined ? '' : `: ${JSON.stringify(got)}`}`); } };

const base = castSampleState('sample-cast');
if (!base) throw new Error('no sample-cast state');
const clone = (s: FilmState): FilmState => JSON.parse(JSON.stringify(s)) as FilmState;

// the rows
ok('places: Locations, Views, Shots, Previz', PLACES.join() === 'loc,views,shots,previz', PLACES);
ok('people: Faces, Clothing, Sheet, Voices, Character elements', PEOPLE.join() === 'faces,clothing,sheet,voices,elements', PEOPLE);
ok('then: the gate, Edit, Release (nothing else after the gate)', THEN.join() === 'gate,edit,release', THEN);
ok('every step still has an address', ['elements', 'scenes', 'finish', 'sound'].every((k) => ORDER.includes(k as never)));
ok('Scenes, Finish and Sound open under Edit', BOX_OF.scenes === 'edit' && BOX_OF.finish === 'edit' && BOX_OF.sound === 'edit');
const f0 = flowOf(base, []);
ok('the character elements box is named in the user\'s words', f0.nodes.elements.name === 'Character elements', f0.nodes.elements.name);

// a Blender film paints no views: no Views box, and nothing waits on it; a Higgsfield film has the four it always had
ok('a Higgsfield film: the four places', f0.places === PLACES);
const bl = clone(base);
bl.video = { backend: 'blender', style: 'cute', scenes: {} };
bl.locations = bl.locations.map((l) => ({ ...l, views: undefined }));
const fb = flowOf(bl, []);
ok('a Blender film: Locations, Shots, Previz, with no Views', fb.places.join() === 'loc,shots,previz' && fb.nodes.views.state === 'done', [fb.places, fb.nodes.views.state]);

// …a place's picture is the background there, and a Higgsfield film's still becomes its master
const round = { id: 'r1', candidates: [{ id: 'r1-1', path: 'a.png' }] };
const waits = (s: FilmState) => gateItems({ ...s, film: { ...s.film, status: 'in-progress' }, sentKeys: [], locations: [{ id: 'L01', name: 'the bakery', folder: 'locations/L01-bakery', styleImages: [round] }] }, []).find((g) => g.kind === 'master')?.title;
ok('Your picks: "the bakery background" on a Blender film, "the bakery master" on a Higgsfield one', waits(bl) === 'the bakery background' && waits(base) === 'the bakery master', [waits(bl), waits(base)]);
ok('Locations on a Blender film: before the pick and after it', backgroundLine(round, 1, false, false) === 'One picture of the place. The one you pick stands behind the characters.'
  && backgroundLine({ ...round, pick: 'r1-1' }, 2, true, false) === 'Round 1 of 2: one picture of the place. You picked r1-1: it stands behind the characters.', [backgroundLine(round, 1, false, false), backgroundLine({ ...round, pick: 'r1-1' }, 2, true, false)]);
const L01 = { id: 'L01', name: 'the bakery', folder: 'locations/L01-bakery', styleImages: [round] };
const pw = (s: FilmState) => { const w = placeWords(s); return [w.sub?.(L01, round, 1, false, false), w.picked, w.pick('r1-1'), w.ask('r1-1', 'L01'), w.under, w.path, w.whole, w.more, w.feed]; };
ok('the Locations page asks for a pick, shows the picture whole and speaks of no master on a Blender film', !/master|plan|view/i.test(pw(bl).join(' ')) && placeWords(bl).whole && !placeWords(bl).path && !placeWords(bl).more, pw(bl));
ok('…and on a Higgsfield film as before', JSON.stringify(pw(base)) === JSON.stringify([null, 'master picked', 'Pick r1-1 as master', 'Pick r1-1 as the master for L01', 'Master picked', true, false, true, 'masters, views and props, round by round']), pw(base));
// …a plain colour in a place's stead: Locations is done, nothing is asked, and a picture the script no longer names waits for no pick
const early = (s: FilmState) => { const f = flowOf(s, []); const e = earlySteps(s).find((x) => x.id === 'places')!; return [f.nodes.loc.state, f.nodes.loc.short, f.gate.filter((g) => g.kind === 'master').length, e.done, e.facts]; };
const live = (over: Partial<FilmState>): FilmState => ({ ...bl, film: { ...bl.film, status: 'in-progress' }, sentKeys: [], removed: [], ...over }) as FilmState;
ok('a plain colour, no place at all', JSON.stringify(early(live({ locations: [], plainColour: true }))) === JSON.stringify(['done', 'a plain colour', 0, true, 'a plain colour']), early(live({ locations: [], plainColour: true })));
ok('…and in the stead of a picture that is there', JSON.stringify(early(live({ locations: [{ ...L01, unused: true }], plainColour: true }))) === JSON.stringify(['done', 'a plain colour', 0, true, 'a plain colour']) && /Not used/.test(placeWords(bl).sub!({ ...L01, unused: true }, round, 1, false, false)));
ok('no place yet, and nobody said a colour: it waits', early(live({ locations: [] }))[0] !== 'done' && early(live({ locations: [] }))[3] === false, early(live({ locations: [] })));
// …a scene in the list: the previz comes next, not a prompt
const sc = { ...base.scenes[0], id: 'S1', takes: [], promptVersions: [], sceneFile: 'x.md', previzPath: undefined } as FilmState['scenes'][number];
ok('a scene on Blender: the previz comes next; on Higgsfield the prompt', sceneNow(sc, undefined, [], false, true, true).line === 'The shot list is written; the previz comes next' && sceneNow(sc, undefined, [], false, true).line === 'The shot list is written; no prompt yet', sceneNow(sc, undefined, [], false, true, true));
// …Alma's words at each step there: none names what only a Higgsfield film has, and that film's steps keep their own
const HIGGSFIELD_ONLY = /3D room|video model\b(?! has never)|the prompt|one of three outfits|five-second|pick your cast|before a credit|has its own price|ready-made voices/i;
const steps: IntroKey[] = ['loc', 'previz', 'shotlist', 'shotdetails', 'faces', 'clothing', 'sheet', 'voices', 'elements', 'cast', 'object', 'go', 'scene'];
ok('a Blender film: every step whose words are Higgsfield\'s has its own', steps.every((k) => !!introSay(bl, k)), steps.filter((k) => !introSay(bl, k)));
ok('…and no step shows it what it does not have', (Object.keys(INTROS) as IntroKey[]).filter((k) => !['idea', 'finish', 'character', 'views'].includes(k)).every((k) => !HIGGSFIELD_ONLY.test(introSay(bl, k) ?? INTROS[k].text)), (Object.keys(INTROS) as IntroKey[]).filter((k) => HIGGSFIELD_ONLY.test(introSay(bl, k) ?? INTROS[k].text)));
ok('a Higgsfield film: each step says its own words', (Object.keys(BLENDER_INTROS) as IntroKey[]).every((k) => introSay(base, k) === undefined));
// …and a take's standing: nothing was sent anywhere, and no prompt comes first
const take = (more: Partial<TakeRef> = {}): TakeRef => ({ id: 'take1', kind: 'take', ...more }) as TakeRef;
const said = (b: boolean) => { const w = sceneWords(b ? bl : base, 'S1'); return [w.standing(take()).detail, w.standing(take({ stopped: 'failed', stoppedWhy: 'no room' })).detail, w.none, w.noneBelow].join(' | '); };
ok('a take on Blender: made on this computer, never sent, no prompt', !/video service|prompt/.test(said(true)) && /on your own computer/.test(said(true)) && /no room/.test(said(true)), said(true));
ok('a take on Higgsfield: the words as they were', said(false) === 'Sent to the video service. The clip appears here when it lands. If it has been more than a few minutes, ask Alma what became of it. | The video service failed on this take, so no clip was made. What it said: no room. | No take yet. The prompt and the quote come first; nothing runs until you say go. | No takes yet. The prompt and the quote come first; nothing runs until you say go.', said(false));

// Previz from each scene's previz
const pv = clone(base);
pv.scenes = pv.scenes.slice(0, 3).map((sc, i) => ({ ...sc, previzPath: `previz/${sc.id}/${sc.id}-previz-take-${i + 2}.mp4` }));
pv.previz = { film: [], storyboards: [] } as unknown as FilmState['previz'];
const f1 = flowOf(pv, []);
ok('Previz: every scene has its previz, so it is done', f1.nodes.previz.state === 'done', f1.nodes.previz.state);
ok('Previz: "3 of 3 scenes"', f1.nodes.previz.short === '3 of 3 scenes', f1.nodes.previz.short);
const half = clone(pv);
half.scenes[2].previzPath = undefined;
const f2 = flowOf(half, []);
ok('Previz: two of three is not done', f2.nodes.previz.state !== 'done' && f2.nodes.previz.short === '2 of 3 scenes', [f2.nodes.previz.state, f2.nodes.previz.short]);
const none = clone(base);
none.scenes = none.scenes.map((sc) => ({ ...sc, previzPath: undefined }));
none.previz = { film: [], storyboards: [] } as unknown as FilmState['previz'];
ok('Previz: no previz at all reads as before', !/scene/.test(flowOf(none, []).nodes.previz.short), flowOf(none, []).nodes.previz.short);

// Shots when every scene file is written: "n scenes, m shots"
const sh = clone(base);
sh.scenes = sh.scenes.slice(0, 2).map((sc, i) => ({ ...sc, sceneFile: `generations/${sc.id}/${sc.id}-scene.md`, shots: 3 + i }));
ok('Shots: "2 scenes planned" (the board adds the shots made from the takes, MainPage.tsx)', flowOf(sh, []).nodes.shots.short === '2 scenes planned', flowOf(sh, []).nodes.shots.short);

// defaultOpen never lands on a step that is not a box
const fake = (k: string): Flow => {
  const f = flowOf(base, []);
  const nodes = Object.fromEntries(Object.entries(f.nodes).map(([key, v]) => [key, { ...v, state: key === k ? 'running' : 'done' }])) as Flow['nodes'];
  return { ...f, nodes, waiting: 0 };
};
ok('a running Scenes opens Edit', defaultOpen(fake('scenes')) === 'edit', defaultOpen(fake('scenes')));
ok('a running Sound opens Edit', defaultOpen(fake('sound')) === 'edit');
ok('a running Faces opens Faces', defaultOpen(fake('faces')) === 'faces');

// the Characters cards: the people first, then the groups; the faces line
// (the step pages show the Cast view's people since the cast by kind: a person's looks inside their card, the count the
// stage's)
const bc = castByKind(base, flowOf(base, []));
const order = [...bc.groups.speaking.members, ...bc.groups.silent.members].map((m) => m.id);
ok('the cards: the speaking people, then the silent ones, then the groups', order.join() === 'C01,C02,C04,C08,C03,C06-C07', order);
const fst = bc.stages.find((x) => x.key === 'faces')!;
ok('the faces line counts as the Faces pill, the groups apart', castLine(bc, 'faces').startsWith(`${fst.done} of ${fst.of} picked, 1 group shown by its group picture · press a card`), castLine(bc, 'faces'));
const done = clone(base);
const fd = flowOf(done, []);
const lines = castBoxLines(castByKind(done, fd), { ...fd, nodes: { ...fd.nodes, sheet: { ...fd.nodes.sheet, state: 'done', aims: [] }, faces: { ...fd.nodes.faces, state: 'pick' } } });
ok('a done box takes the cards\' words', /^\d+ of \d+ done(, 1 group picture)?$/.test(lines.sheet ?? ''), lines);
ok('a box still open keeps the flow\'s words', lines.faces === undefined, lines);

// Sound and Release the Film Flow v3.5 way: the finished sound is in the app's master (cut/renders/v<n>-master.mp4),
// no cut/<film>-final-clean.mp4 and no social/kit.md are made; the older films keep their reading
const v32 = (edit: (s: FilmState) => void): Flow => { const s = clone(base); s.film = { ...s.film, status: 'in-progress', delivered: undefined }; edit(s); return flowOf(s, []); };
const master = { path: 'cut/renders/v12-master.mp4', version: 'v12', date: '2026-11-16T10:00:00.000Z', bytes: 60_000_000, from: 'render' as const };
const music = v32((s) => { s.master = master; s.sound = { counts: { music: 2, sfx: 3 } }; });
ok('Sound: a master and music on disk but no yes yet is still being made', music.nodes.sound.state === 'running' && music.nodes.sound.short !== 'mixed', [music.nodes.sound.state, music.nodes.sound.short]);
ok('Finish: the app\'s master is the 1080p master', music.nodes.finish.state === 'done', music.nodes.finish.state);
const yes = v32((s) => { s.master = master; s.sound = { counts: { music: 2 }, masterYes: { key: 'ASK-v12-master', id: 'ASK-v12-master', title: 'Master of cut v12: approve' } }; });
ok('Sound: the user\'s yes on a master at Sound is the finished sound', yes.nodes.sound.state === 'done' && yes.nodes.sound.short === 'mixed', [yes.nodes.sound.state, yes.nodes.sound.short]);
const yesOnly = v32((s) => { s.master = master; s.sound = { counts: {}, masterYes: { key: 'k', title: 'v12 master: approve' } }; });
ok('Sound: done from the master\'s yes with no sound folder at all', yesOnly.nodes.sound.state === 'done', yesOnly.nodes.sound.state);
const named = v32((s) => { s.master = master; s.post = { cuts: [], masters: [], captions: [], release: { path: 'social/release.json', final: { path: 'cut/renders/v12-master.mp4', version: 'v12' } } }; });
ok('Sound: a final named in social/release.json means the sound is made', named.nodes.sound.state === 'done', named.nodes.sound.state);
ok('Release: the release file started is in work, with no social/kit.md', named.nodes.release.state === 'running' && named.nodes.release.short === 'final named', [named.nodes.release.state, named.nodes.release.short]);
const relOnly = v32((s) => { s.post = { cuts: [], masters: [], captions: [], release: { path: 'social/release.json' } }; });
// a release file without a final is the texts started early, said so ("texts, no final")
ok('Release: a release file without a final is in work, the texts with no final; the Sound step does not take it as done', relOnly.nodes.release.state === 'running' && relOnly.nodes.release.short === 'texts, no final' && relOnly.nodes.release.status === 'Texts started · no final yet' && relOnly.nodes.sound.state !== 'done', [relOnly.nodes.release.state, relOnly.nodes.release.short, relOnly.nodes.release.status, relOnly.nodes.sound.state]);
// no release file, and the film has its first take (no cut): the step says the texts can start
const firstTake = v32((s) => { s.post = { cuts: [], masters: [], captions: [] }; s.cut = undefined; s.scenes = [{ ...s.scenes[0], takes: [{ id: 'take1', kind: 'take', path: 'generations/G1/takes/take1/G1-take1.mp4' }] }]; });
ok('Release: a first take and no release file, the texts can start', firstTake.nodes.release.state === 'waiting' && firstTake.nodes.release.short === 'texts can start' && firstTake.nodes.release.status === 'The texts can start · no final yet', [firstTake.nodes.release.state, firstTake.nodes.release.short, firstTake.nodes.release.status]);
const noTake = v32((s) => { s.post = { cuts: [], masters: [], captions: [] }; s.cut = undefined; s.scenes = [{ ...s.scenes[0], takes: [{ id: 'take1', kind: 'take', flight: { at: '2026-12-16T10:00:00.000Z' } }] }]; });
ok('Release: a take still generating is not a first take', noTake.nodes.release.short !== 'texts can start', noTake.nodes.release.short);
const old = v32((s) => { s.post = { cuts: [], masters: [], captions: [], finals: ['cut/old-film-final-clean.mp4'], kit: 'social/kit.md' }; });
ok('older films: a finished film named final still makes Sound done, the kit still starts Release', old.nodes.sound.state === 'done' && old.nodes.release.state === 'running' && old.nodes.release.short === 'kit', [old.nodes.sound.state, old.nodes.release.state, old.nodes.release.short]);
const mix = v32((s) => { s.sound = { counts: { mix: 1 } }; });
ok('older films: a mix kept in audio/master/ still makes Sound done', mix.nodes.sound.state === 'done', mix.nodes.sound.state);
const nothing = v32((s) => { s.master = undefined; s.sound = undefined; });
ok('Sound: nothing made waits', nothing.nodes.sound.state === 'waiting', nothing.nodes.sound.state);

// the yes the Sound step reads: an answered yes card at sound that names a master (server/films/read/master.ts)
const card = (over: Partial<FeedCard>, answer: { option?: string } | null = {}): FeedCard => ({
  key: 'k', id: 'ASK-v12-master', title: 'Master of cut v12: approve', section: 'Sound', place: 'sound', placed: 'card', ids: [], media: [],
  ask: { kind: 'yes', options: [], ...(answer ? { answer: { ...answer, by: 'harness' as const } } : {}) }, ...over,
});
ok('the yes: an answered yes on a master at Sound', masterYesOf([card({})])?.id === 'ASK-v12-master');
ok('the yes: not before the user answers', masterYesOf([card({}, null)]) === undefined);
ok('the yes: a "no" is not a yes', masterYesOf([card({}, { option: 'no' })]) === undefined);
ok('the yes: a master card at Finish is not the sound\'s', masterYesOf([card({ place: 'finish' })]) === undefined);
ok('the yes: a yes at Sound on something else (a music version) is not the master\'s', masterYesOf([card({ title: 'Music v3: approve' })]) === undefined);
ok('the yes: a card placed by a guess does not count', masterYesOf([card({ placed: 'guess' })]) === undefined);
ok('the yes: the newest of two', masterYesOf([card({ key: 'a', id: 'A', date: '2026-11-15T10:00:00Z' }), card({ key: 'b', id: 'B', date: '2026-11-16T10:00:00Z' })])?.id === 'B');

// a card type the record does not know (16 Nov: the review build that stopped on one is gone): shown, and said
{
  const said: string[] = [];
  const got = cardsOf({ sections: [{ heading: 'S1', cards: [
    { type: 'vidoes', id: 'X1', title: 'S1 takes', items: [{ file: 'generations/S1/takes/take1/a.mp4' }] },
    { type: 'groups', title: 'C01', cards: [{ type: 'images', title: 'inner' }] },
    ...CARD_TYPES.filter((t) => t !== 'group').map((t) => ({ type: t, title: `a ${t}` })),
    { title: 'no type at all' },
  ] }] }, (m) => said.push(m));
  ok('an unknown card type is still shown, with its file', got.some((c) => c.id === 'X1' && c.media.length === 1), got.map((c) => c.title));
  ok('an unknown card type is said in the film\'s warnings, by its title', said.some((m) => /"S1 takes": the card type "vidoes" is not one the harness knows/.test(m)), said);
  ok('a misspelt group says its cards are not shown', said.some((m) => /"groups".*the cards inside it are not shown/.test(m)), said);
  ok('the known types and a card without a type are not warned about', said.length === 2, said);
}

console.log(`${n - bad} of ${n} board checks passed`);
process.exit(bad ? 1 : 0);
