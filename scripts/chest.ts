// npm run chest -- [drawer] [tool] [--film <slug>] [--model <id>] [--json] [--check] [--no-uses] [--full]
//
// The chest: one short list of Alma's abilities, built each time from the pages that describe them (the
// live flow folder's notes and the app's chest/ folder; chest/README.md says how a page is written). Read only on
// those pages.
//   (nothing)          the chest: its drawers, one line each
//   <drawer>           the drawer's rules and its tools, the default first
//   <drawer> <tool>    the tool's page, and its file
//   a drawer or tool is named by its id or name, or a unique start of either (case ignored)
//   --model <id>       in a drawer, the tools not for this video model are listed last
//   --film <slug>      one line {at, drawer, tool} is added to the film's harness/chest-log.jsonl (nothing without it)
//   --no-uses          without the sections a drawer or a tool pulls in (its `uses:`), for a reader who has them
//   --full             in a drawer, each tool's not for and cost too (the list shows its head, does and good for)
//   --json             the same as JSON (each page's `uses` with the sections' text)
//   --check            every chest page's problems, with file and reason; exit 1 if any
//   --repo <dir>       the film repo for --film (default: the harness's, HARNESS_FILM_REPO, then HARNESS_OTHER_REPOS)
// Each run writes the build to <HARNESS_DIR>/chest.json (a cache; never read as input).
// Exit: 0 shown, 1 an unknown or ambiguous name (the candidates are printed) or --check found problems, 2 bad usage.
import path from 'node:path';

const args = process.argv.slice(2);
const VALUED = new Set(['--film', '--model', '--repo']);
const opt = (k: string): string | undefined => { const i = args.indexOf(`--${k}`); return i >= 0 ? args[i + 1] : undefined; };
const pos: string[] = [];
for (let i = 0; i < args.length; i++) {
  if (VALUED.has(args[i])) { i++; continue; }
  if (args[i].startsWith('--')) continue;
  pos.push(args[i]);
}
const KNOWN = new Set([...VALUED, '--json', '--check', '--no-uses', '--full']);
const unknownFlag = args.find((a, i) => a.startsWith('--') && !KNOWN.has(a) && !VALUED.has(args[i - 1]));

function usage(why: string): never {
  console.error(`${why}\nUsage: npm run chest -- [drawer] [tool] [--film <slug>] [--model <id>] [--json] [--check] [--no-uses] [--full]`);
  process.exit(2);
}

async function main(): Promise<void> {
  if (unknownFlag) usage(`Unknown option ${unknownFlag}.`);
  for (const k of VALUED) if (args.includes(k) && (opt(k.slice(2)) === undefined || opt(k.slice(2))!.startsWith('--'))) usage(`${k} needs a value.`);
  if (pos.length > 2) usage('At most a drawer and a tool.');
  const json = args.includes('--json');
  const model = opt('model');
  const film = opt('film');
  const po = { noUses: args.includes('--no-uses'), full: args.includes('--full') };

  const { HARNESS_ROOT } = await import('../src/server/recipes');
  const { liveFlowSync } = await import('../src/server/flow');
  const { harnessConfig } = await import('../src/server/config');
  const { FILM_SLUG } = await import('../src/server/claude/config');
  const { appChestDir, buildChest, chestSources } = await import('../src/server/chest/build');
  const P = await import('../src/server/chest/print');
  const R = await import('../src/server/chest/records');

  const flowDir = liveFlowSync().dir;
  const chest = buildChest(chestSources(flowDir, appChestDir(HARNESS_ROOT)), { flowDir, repoRoot: HARNESS_ROOT });
  const cfg = harnessConfig();
  const cacheWhy = R.writeCache(cfg.harnessDir, chest);
  if (cacheWhy) console.error(`(the cache ${R.cacheFile(cfg.harnessDir)} was not written: ${cacheWhy})`);

  const out = (text: string, data: unknown) => console.log(json ? JSON.stringify(data, null, 1) : text);

  if (args.includes('--check')) {
    out(P.printCheck(chest), { level: 'check', problems: chest.problems, sources: chest.sources });
    process.exit(chest.problems.length || chest.sources.some((s) => s.error) ? 1 : 0);
  }

  let drawerId: string | null = null;
  let toolId: string | null = null;
  if (!pos.length) out(P.printChest(chest), P.chestJson(chest));
  else {
    const fd = P.findBy(chest.drawers, pos[0]);
    if (!fd.ok) { out(P.printCandidates('drawer', pos[0], fd), { error: fd.why, kind: 'drawer', query: pos[0], candidates: fd.candidates.map((d) => ({ id: d.id, name: d.name })) }); process.exit(1); }
    const d = fd.item;
    drawerId = d.id;
    if (pos.length === 1) out(P.printDrawer(chest, d, model, po), P.drawerLevelJson(chest, d, model));
    else {
      const ft = P.findBy(d.tools, pos[1]);
      if (!ft.ok) { out(P.printCandidates('tool', pos[1], ft, `drawer ${d.id}`), { error: ft.why, kind: 'tool', query: pos[1], candidates: ft.candidates.map((t) => ({ id: t.id, name: t.name })) }); process.exit(1); }
      toolId = ft.item.id;
      out(P.printTool(chest, d, ft.item, po), P.toolLevelJson(chest, d, ft.item));
    }
  }

  if (film !== undefined) {
    const say = (s: string) => (json ? console.error(s) : console.log(s));
    if (!FILM_SLUG.test(film)) return say(`(not logged: "${film}" is not a film's folder name)`);
    const repos = opt('repo') ? [path.resolve(opt('repo')!)] : [cfg.filmRepo, ...cfg.otherRepos];
    const dir = R.filmDirOf(film, repos);
    if (!dir) return say(`(not logged: no film folder ${film} under ${repos.map((r) => path.join(r, 'assets', 'films')).join(' or ')})`);
    const why = R.logOpening(dir, { at: new Date().toISOString(), drawer: drawerId, tool: toolId });
    if (why) say(`(not logged in ${R.chestLogFile(dir)}: ${why})`);
  }
}

main().catch((e) => { console.error(e); process.exit(2); });
