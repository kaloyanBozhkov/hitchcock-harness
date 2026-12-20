// npx tsx scripts/card.ts <add|text|answer|close> --film <film> … [--dry-run]
//
// Alma's cards in the film's review/cards.json, one change per call, so the file is not rewritten by hand with a
// throwaway script. The edits and their check are src/server/actions/cardEdit.ts: the whole record is
// parsed again with the parser the pages use, and a change that would not show as meant is refused, writing nothing.
// Prints one line: the card's id and what changed. recipes/show.md says when Alma uses it.
//
//   add    --section "<heading>" --card '<one card as JSON>'   (or --card-file <file>)
//          the card at the top of that section (a new section at the top of the record when none has the heading);
//          "updated" is set to now when the card has none; every file it names must be in the film folder (a card
//          with "experiment": "<id>": in that experiment's folder, which must hold a readable experiment.json)
//   text   --id <card> [--title "…"] [--sub "…"] [--text "…" (repeat for paragraphs; "" removes)]
//          its words changed and "updated" set to now; a card that asks loses its own "progress" mark
//   answer --id <card> [--option <id>] [--note "<the user's words>"]
//          "answer" set as show.md says (a pick {option, at}; a yes or go true; a why {option?, note?, at}); without
//          --option, the option the user pressed in the harness, when it recorded one
//   close  --id <card> (--note "<what was decided>" | --replaced-by <new card id> | --removed)
//          a card that asks closed without the user's answer
//
// --dry-run checks and prints the line, and writes nothing. --repo <dir>: the film repo (default: the harness's).
// Exit: 0 done (or a dry run), 1 refused (why is printed).
import fsAll from 'node:fs';
import path from 'node:path';

const fs = fsAll.promises;
const argv = process.argv.slice(2);
const cmd = argv[0] && !argv[0].startsWith('--') ? argv[0] : undefined;
const args = cmd ? argv.slice(1) : argv;
const flag = (k: string) => args.includes(`--${k}`);
const opt = (k: string): string | undefined => { const i = args.indexOf(`--${k}`); return i >= 0 ? args[i + 1] : undefined; };
const opts = (k: string): string[] => args.flatMap((a, i) => (a === `--${k}` && args[i + 1] !== undefined ? [args[i + 1]] : []));

function stop(why: string): never {
  console.log(`Refused: ${why}`);
  process.exit(1);
}

async function main() {
  if (!cmd || !['add', 'text', 'answer', 'close'].includes(cmd)) stop('say what to do first: add, text, answer or close (scripts/card.ts says how).');
  const slug = opt('film');
  // a film is a folder name under assets/films/ (letters, digits and dashes): nothing above or beside it
  if (slug !== undefined && !/^[a-z0-9][a-z0-9-]{0,80}$/.test(slug)) stop(`--film ${JSON.stringify(slug)} is not a film's folder name (letters, digits and dashes).`);
  if (!slug) stop('say --film <film> (its folder name under assets/films/).');
  const dry = flag('dry-run');
  const { harnessConfig } = await import('../src/server/config');
  const { readFeed } = await import('../src/server/films/read/feed');
  const { Warnings } = await import('../src/server/films/util');
  const ce = await import('../src/server/actions/cardEdit');

  const repo = path.resolve(opt('repo') ?? harnessConfig().filmRepo);
  const dir = path.join(repo, 'assets', 'films', slug);
  if (!(await fs.stat(dir).catch(() => undefined))?.isDirectory()) stop(`there is no film folder ${dir}.`);
  const file = path.join(dir, 'review', 'cards.json');
  const st0 = await fs.stat(file).catch(() => undefined);
  const was = st0 ? await fs.readFile(file, 'utf8') : undefined;
  if (was === undefined && cmd !== 'add') stop(`${slug} has no review/cards.json yet: there is no card to change.`);
  let data: import('../src/server/actions/cardEdit').CardRecord;
  try {
    const j: unknown = was === undefined ? { sections: [] } : JSON.parse(was);
    if (!j || typeof j !== 'object' || Array.isArray(j)) throw new Error('not one JSON object');
    data = j as typeof data;
  } catch (e) {
    stop(`review/cards.json is not valid JSON (${(e as Error).message.slice(0, 80)}): fix it by hand first; this command changes a record it can read.`);
  }

  const now = new Date().toISOString().replace(/\.\d{3}Z$/, 'Z');
  const id = opt('id');
  const needId = () => { if (!id) stop(`${cmd} needs --id <the card's id>.`); return id; };
  let next: typeof data;
  let line: string;
  try {
    if (cmd === 'add') {
      const rawCard = opt('card') ?? (opt('card-file') ? await fs.readFile(path.resolve(opt('card-file')!), 'utf8').catch(() => stop(`no file ${opt('card-file')}.`)) : undefined);
      if (rawCard === undefined) stop('add needs --card \'<the card as JSON>\' or --card-file <file>.');
      let card: unknown;
      try { card = JSON.parse(rawCard); } catch (e) { stop(`the card is not valid JSON (${(e as Error).message.slice(0, 80)}).`); }
      const r = ce.addCard(data, { card, section: opt('section') ?? '', now });
      // every file the card names is in the film folder (show.md, before "it is up"); on a card tied to an experiment,
      // in that experiment's folder (its files are named as experiment.json names them)
      const ex = await import('../src/server/experiments');
      const expId = r.card.experiment;
      if (expId) {
        const v = await ex.readExperiment(expId);
        if (!v.experiment) stop(`no experiment "${expId}" to tie the card to: ${v.broken ?? 'its experiment.json is not there'} (in ${v.root}).`);
      }
      const there = async (p: string): Promise<boolean> => {
        const e = ex.parseExperimentMediaPath(p);
        if (expId && e) return ex.resolveExperimentFile(e.id, e.file).then(() => true, () => false);
        return !!(await fs.stat(path.join(dir, p)).catch(() => undefined));
      };
      const shown = (p: string) => ex.parseExperimentMediaPath(p)?.file ?? p;
      const missing: string[] = [];
      for (const m of r.card.media) if (!(await there(m.path))) missing.push(shown(m.path));
      for (const o of r.card.ask?.options ?? []) if (o.path && !r.card.media.some((m) => m.path === o.path) && !(await there(o.path))) missing.push(shown(o.path));
      if (missing.length) stop(expId
        ? `not in the experiment's folder: ${missing.join(', ')} (a card tied to an experiment names its files inside ${path.join(ex.experimentsRoot(), expId)}).`
        : `not in the film folder: ${missing.join(', ')} (a card's files are paths relative to ${dir}).`);
      next = r.next;
      const what = [r.card.ask ? `asks ${r.card.ask.kind}` : 'shows only', `at ${r.card.place}${r.card.placed === 'guess' ? ' (guessed: give it "at")' : ''}`, `${r.card.media.length} ${r.card.media.length === 1 ? 'file' : 'files'}`, ...(expId ? [`on the experiment ${expId}${r.card.way ? `, way ${r.card.way}` : ''}`] : [])].join(', ');
      line = `${r.card.id ?? r.card.key}: added to ${r.newSection ? 'a new section' : 'the section'} "${opt('section')}" (${what})`;
    } else if (cmd === 'text') {
      const text = opts('text');
      const r = ce.setText(data, { id: needId(), title: opt('title'), sub: opt('sub'), ...(text.length ? { text } : {}), now });
      next = r.next;
      line = `${id}: ${r.changed.join(', ')}; updated ${now}`;
    } else if (cmd === 'answer') {
      // the press the harness recorded for it (harness/answers.json), read the way the page reads it
      const feed = await readFeed({ dir, warn: new Warnings() }, slug);
      const hit = ce.findCard(data, needId());
      const pressed = hit ? feed.cards.find((c) => c.key === hit.card.key)?.ask?.answer : undefined;
      const r = ce.answerCard(data, { id: id!, option: opt('option'), note: opt('note'), now, ...(pressed?.by === 'harness' ? { pressed: { option: pressed.option, note: pressed.note } } : {}) });
      next = r.next;
      const from = opt('option') === undefined && pressed?.by === 'harness' && pressed.option ? ' (the option pressed in the harness)' : '';
      line = `${id}: answered ${JSON.stringify(r.answer)}${from}`;
    } else {
      const r = ce.closeCard(data, { id: needId(), now, note: opt('note'), replacedBy: opt('replaced-by'), removed: flag('removed') });
      next = r.next;
      line = `${id}: closed with ${JSON.stringify(r.answer)}`;
    }
  } catch (e) {
    if (e instanceof ce.CardEditError) stop(`${e.message}.`.replace(/\.\.$/, '.'));
    throw e;
  }

  if (dry) { console.log(`${line} (dry run: nothing written)`); return; }
  // written whole, through a temp file; refused when the file changed while this ran
  const st1 = await fs.stat(file).catch(() => undefined);
  if ((st0?.mtimeMs ?? -1) !== (st1?.mtimeMs ?? -1) || (st0?.size ?? -1) !== (st1?.size ?? -1)) stop('review/cards.json changed while this ran: run it again.');
  await fs.mkdir(path.dirname(file), { recursive: true });
  const tmp = `${file}.${process.pid}.tmp`;
  await fs.writeFile(tmp, ce.recordText(next, was));
  await fs.rename(tmp, file);
  console.log(line);
}

main().then(() => process.exit(0), (e) => { console.error(e); process.exit(1); });
