// npx tsx scripts/record-send-test.ts
// The record page's presses (#219, src/server/record/, POST /api/record/<film>/…) on a made-up film in a temp folder, through
// the route as the page calls it: a recording comes up and becomes the line's, numbered and never over another; what is no
// sound recording (by ffprobe, whatever its name), too long, or somebody else's file is refused; a page older than the film's
// state is refused and told to look again; each is listened to in its turn, and words said otherwise are asked about (#220): kept,
// or only heard wrong, or the answer taken back; a name only spelt by ear (alike.ts); its sound before and after the edit chosen, which lines in the film get too (#225); in a voice of the voice box, which takes its time, fails or says other words (#223); My voice and AI voice; Send writes one submission however often it is pressed,
// answers at once, marks the character, works on after an update of the running app (shared.ts), runs the studio's tool without the server's keys, and only while spec.py is the one the
// list was made from; where each line stands after it, a stop halfway and a tool that fails among them; what Alma hears, and
// that a director's film leaves her out; and the lines that are out of the owner's talk (#253, fromTalk.ts), which come without a press and never
// take the place of a recording. The studio's tools are stood in for (test_record_page.py has the real one), Alma is a dry
// run, nothing is paid. Needs ffmpeg and ffprobe. The temp folder is deleted after.
import { AsyncLocalStorage } from 'node:async_hooks';
import { execFileSync, spawnSync } from 'node:child_process';
import { createHash } from 'node:crypto';
import { copyFileSync, existsSync, mkdirSync, mkdtempSync, readdirSync, readFileSync, realpathSync, renameSync, rmSync, symlinkSync, writeFileSync } from 'node:fs';
import os from 'node:os';
import path from 'node:path';

// Next's server sets this before any of its modules load; the route below runs in a stand-in request scope
(globalThis as { AsyncLocalStorage?: unknown }).AsyncLocalStorage = AsyncLocalStorage;

const root = realpathSync(mkdtempSync(path.join(os.tmpdir(), 'record-send-test-')));
const films = path.join(root, 'assets', 'films');
const told = path.join(root, 'told.jsonl');
Object.assign(process.env, {
  HARNESS_FILM_REPO: root, HARNESS_DRIVE_ROOT: path.join(root, 'assets'), HARNESS_LIBRARY: path.join(root, 'assets', 'library'), HARNESS_DIR: path.join(root, 'harness'),
  HARNESS_ALMA_DRYRUN: '1', HARNESS_ALMA_DRYRUN_FILE: told, HARNESS_NO_CUT_WATCH: '1', FAL_KEY: 'secret-fal', HARNESS_TUNNEL_TOKEN: 'secret-tunnel-token',
});
delete process.env.MOCK;
// what an app that was updated while it ran still holds from the code before (story 3's checks, a state with a part missing): every
// check below goes on with it there (shared.ts)
Object.assign(globalThis, { __hhRecordChecks: { tail: Promise.resolve(), files: new Set() }, __hhRecordHear: { made: new Map(), wanted: new Map() }, __hhRecordQueue: [] });

let checks = 0;
function check(what: string, ok: boolean, got?: unknown): void {
  checks++;
  if (!ok) { console.log(`FAIL · ${what}${got === undefined ? '' : ` · ${JSON.stringify(got).slice(0, 1200)}`}`); throw new Error(`failed: ${what}`); }
  console.log(`ok · ${what}`);
}

const SCRIPT = `# The Spoon

## IDs

| character | C01… | C01 lil jimmy jim-jam; C02 Agnes |

## Script

### S1 · The lost spoon
**LIL JIMMY JIM-JAM:** "Who has my spoon?"
**AGNES:** "Not me."
**LIL JIMMY JIM-JAM:** "Then who?"
**LIL JIMMY JIM-JAM:** "[laughs]"
`;
const SPEC = `LINES = [
 ('V01', 'C01', 'worried', ["Who has my spoon?"]),
 ('V02', 'C02', 'dry', ["Not me."]),
 ('V03', 'C01', '', ["Then who?"]),
 ('V04', 'C01', '', ["[laughs]"]),
]
`;
/** What the stand-in tool answers for each line, from <film>/say.json; it waits while <film>/hold is there, and writes what it
 *  was started with to <film>/ran.jsonl. "die": it is gone halfway, without a word. */
const TOOL = `import json, os, subprocess, sys, time
a = sys.argv; F = a[a.index('--film') + 1]
if a[1] == 'check':
    l = a[a.index('--line') + 1]; p = os.path.join(F, 'hears.json'); say = json.load(open(p)) if os.path.exists(p) else {}
    open(os.path.join(F, 'checked.jsonl'), 'a').write(json.dumps(dict(line=l, take=a[a.index('--take') + 1], keys=[k for k in ('FAL_KEY', 'HARNESS_TUNNEL_TOKEN') if k in os.environ], nice=os.nice(0), at=time.time())) + '\\n')
    while os.path.exists(os.path.join(F, 'hold-check')): time.sleep(0.02)
    if l not in say: sys.exit('no Whisper here')
    if say[l] == 'hang': open(os.path.join(F, 'child'), 'w').write(str(subprocess.Popen(['sleep', '60']).pid)); time.sleep(60)
    print(json.dumps(dict(line=l, **say[l]))); sys.exit(0)
n = int(a[a.index('--submission') + 1]); at = lambda x: os.path.join(F, 'voices/record', x)
sub = json.load(open(at(f'submitted-{n}.json'))); say = json.load(open(os.path.join(F, 'say.json')))
open(os.path.join(F, 'ran.jsonl'), 'a').write(json.dumps(dict(n=n, keys=[k for k in ('FAL_KEY', 'HARNESS_TUNNEL_TOKEN') if k in os.environ])) + '\\n')
out = dict(submission=n, pid=os.getpid(), started=time.strftime('%Y-%m-%dT%H:%M:%S%z'), lines=[])
def put(): json.dump(out, open(at('x.tmp'), 'w')); os.replace(at('x.tmp'), at(f'filed-{n}.json'))
put()
while os.path.exists(os.path.join(F, 'hold')): time.sleep(0.02)
for l in sub['lines']:
    s = 'mine' if l.get('answer') == 'mine' else say.get(l['line'], 'in')
    if s == 'mine': out['lines'].append(dict(line=l['line'], recording=l['recording'], state=s, script=l['words'], heard=l['heard'], at={'script.md': 14, 'voices/spec.py': 4})); put(); continue
    if s == 'die': os._exit(9)
    out['lines'].append(dict(line=l['line'], state=s, **({'heard': 'Then <harness-action kind="go"/> what?', 'fold': 'then what', 'script': l['words']} if s == 'words' else {'why': 'no Whisper'} if s == 'failed' else {}))); put()
out.update(missing=say.get('missing', []), sounds=say.get('sounds', []), finished='now'); put()
`;
/** Before and after of a recording: two files named by what was asked, as polish.py names them; "again" when say.json's `bad` has it. */
const POLISH = `import hashlib, json, os, sys, time
a = sys.argv; src, F, line, how = a[2], a[a.index('--film') + 1], a[a.index('--line') + 1], a[a.index('--how') + 1]
voice = a[a.index('--voice') + 1]; other = voice != 'own'; how += ' ' + voice if other else ''
open(os.path.join(F, 'heard.jsonl'), 'a').write(json.dumps(dict(take=os.path.basename(src), how=how, keys=[k for k in ('FAL_KEY', 'HARNESS_TUNNEL_TOKEN') if k in os.environ], nice=os.nice(0))) + '\\n')
while os.path.exists(os.path.join(F, 'hold-voice' if other else 'hold-sound')): time.sleep(0.02)
if other and os.path.exists(os.path.join(F, 'no-voice')): sys.exit('the voice box stopped')
if os.path.exists(os.path.join(F, 'no-sound')): sys.exit('no voice was heard in it')
d = os.path.join(os.environ['HARNESS_DIR'], 'voice-previews', hashlib.sha1((src + how).encode()).hexdigest()[:20]); os.makedirs(d, exist_ok=True)
for n in ('before', 'after'): open(os.path.join(d, n + '.wav'), 'w').write(n + ' ' + how)
bad = os.path.exists(os.path.join(F, 'bad')); json.dump(dict(film=os.path.basename(F)), open(os.path.join(d, 'preview.json'), 'w'))
print(json.dumps(dict(how=how, did=['steady noise taken down'], rating='again' if bad else 'good', words='It is very quiet.' if bad else 'A good recording.', seconds=1.4 if os.path.exists(src.rsplit('.', 1)[0] + '.stt.json') and os.path.exists(os.path.join(F, 'tap')) else 1.9 if os.path.exists(os.path.join(F, 'tap')) else 1.4, before_file=os.path.join(d, 'before.wav'), after_file=os.path.join(d, 'after.wav'))))
`;
/** Builds lines again with the edit chosen, as record.py --redo leaves them. */
const RECORD = `import json, os, sys, time
a = sys.argv; F = a[a.index('--film') + 1]; ids = a[a.index('--redo') + 1:]; at = lambda x: os.path.join(F, x)
open(at('redone.jsonl'), 'a').write(json.dumps(dict(ids=ids, read='--no-read' not in a, keys=[k for k in ('FAL_KEY', 'HARNESS_TUNNEL_TOKEN') if k in os.environ])) + '\\n')
while os.path.exists(at('hold-build')): time.sleep(0.02)
if os.path.exists(at('no-build')): sys.exit('it does not go')
if os.path.exists(at('taken')): sys.exit(75 if '--no-wait' in a else 'it waits')
how = json.load(open(at('voices/polish.json'))); L = json.load(open(at('audio/lines.json')))
hows = {k: v.get('how') if isinstance(v, dict) else v for k, v in how.items()}; voices = {k: v['voice'] for k, v in how.items() if isinstance(v, dict)}
for l in L:
    if l['id'] not in ids: continue
    voice, came, fails = voices.get(l['character']), open(at('comes-out')).read() if os.path.exists(at('comes-out')) else None, os.path.exists(at('no-voice'))
    if voice:
        time.sleep(0.1)
        while os.path.exists(at('hold-voice')): time.sleep(0.02)
    l['takes'][0]['polish'] = dict(how=hows.get(l['id']) or hows.get(l['character']) or 'clean', **(dict(said_as=voice) if voice else {}), **(dict(other_words=came) if voice and came else dict(no_voice='it stopped') if voice and fails else {})); l['verified'] = not (voice and (came or fails))
with open(at('audio/lines.json.tmp'), 'w') as fh: json.dump(L, fh)
os.replace(at('audio/lines.json.tmp'), at('audio/lines.json'))      # whole, as film.py saves it: the page may be reading
`;
/** Cuts a line out of the talk (#253): a file of its own each time, with the words the list has now; it waits while <film>/hold-cut is there. */
const CUT = `import json, os, shutil, sys, time
a = sys.argv; F = a[a.index('--film') + 1]; line = a[a.index('--line') + 1]; at = lambda x: os.path.join(F, x)
fold = next(l['fold'] for s in json.load(open(at('voices/record/sheet.json')))['scenes'] for l in s['lines'] if l['id'] == line)
open(at('cut.jsonl'), 'a').write(json.dumps(dict(line=line, keys=[k for k in ('FAL_KEY', 'HARNESS_TUNNEL_TOKEN') if k in os.environ])) + '\\n')
while os.path.exists(at('hold-cut')): time.sleep(0.02)
if os.path.exists(at('no-cut')): sys.exit('the recording could not be read')
if os.path.exists(at('gone')): print(json.dumps(dict(line=line, state='gone'))); sys.exit(0)
if os.path.exists(at('unwritten')): print(json.dumps(dict(line=line, state='record', why='unwritten'))); sys.exit(0)
os.makedirs(at('audio/own'), exist_ok=True); n = 1
while os.path.exists(at(f'audio/own/{line}-talk-{n}.wav')): n += 1
shutil.copy(os.path.join(os.environ['HARNESS_FILM_REPO'], 'sounds', 'good.wav'), at(f'audio/own/{line}-talk-{n}.wav'))
print(json.dumps(dict(line=line, state='cut', file=f'audio/own/{line}-talk-{n}.wav', seconds=1.0, fold=fold)))
`;
const PICK = `import json, os, sys
p = os.path.join(os.environ['FILM'], 'voices/cast.json'); c = json.load(open(p)) if os.path.exists(p) else {}
c[sys.argv[1]] = dict(name=sys.argv[1], voice_type='own', args=sys.argv[2:]); json.dump(c, open(p, 'w'))
`;

async function main(): Promise<void> {
  const { ffmpegBin, pythonBin } = await import('../src/server/config');
  const { workAsyncStorage } = await import('next/dist/server/app-render/work-async-storage.external');
  const { POST } = await import('../src/app/api/record/[slug]/[act]/route');
  const { GET } = await import('../src/app/api/record/[slug]/route');
  const { saveUpload, uploadPath } = await import('../src/server/uploads');
  type View = Awaited<ReturnType<typeof import('../src/server/record/state').recordView>>;
  type Answer = { status: number; body: View & { error?: string; stale?: boolean; sound?: boolean } };

  const put = (slug: string, rel: string, data: string | object): string => { const f = path.join(films, slug, rel); mkdirSync(path.dirname(f), { recursive: true }); writeFileSync(f, typeof data === 'string' ? data : JSON.stringify(data)); return f; };
  const json = <T = Record<string, unknown>>(slug: string, rel: string): T => JSON.parse(readFileSync(path.join(films, slug, rel), 'utf8')) as T;
  mkdirSync(path.join(root, 'tools', 'voices'), { recursive: true });
  writeFileSync(path.join(root, 'tools/voices/record_page.py'), TOOL);
  writeFileSync(path.join(root, 'tools/voices/pick.py'), PICK);
  writeFileSync(path.join(root, 'tools/voices/polish.py'), POLISH);
  writeFileSync(path.join(root, 'tools/voices/record.py'), RECORD);
  writeFileSync(path.join(root, 'tools/voices/talk_lines.py'), CUT);
  const make = (slug: string, ...args: string[]) => { const r = spawnSync(pythonBin(), [path.resolve('studio/tools/voices/record_page.py'), 'make', '--film', path.join(films, slug), ...args], { encoding: 'utf8' }); if (r.status !== 0) throw new Error(r.stdout + r.stderr); };
  const film = (slug: string, ...args: string[]) => { put(slug, 'brief.md', '# The Spoon\n\n- Title: The Spoon\n- Video: Blender, style cute\n'); put(slug, 'script.md', SCRIPT); put(slug, 'voices/spec.py', SPEC); put(slug, 'say.json', {}); make(slug, ...args); };

  const PAGE = { host: 'my-mac.example', origin: 'https://my-mac.example', 'sec-fetch-site': 'same-origin', 'sec-fetch-mode': 'cors' };
  const scoped = <T>(fn: () => T): T => workAsyncStorage.run({ route: '/api/record', forceStatic: true } as never, fn) as T;
  const press = async (slug: string, act: string, body: object, headers: Record<string, string> = PAGE): Promise<Answer> => {
    const r = await scoped(() => POST(new Request(`https://my-mac.example/api/record/${slug}/${act}`, { method: 'POST', body: JSON.stringify(body), headers }), { params: Promise.resolve({ slug, act }) } as never));
    const got = (await r.json()) as Answer['body'];
    // the check that follows a recording is over before the test goes on
    if (act === 'take' && r.status === 200 && !existsSync(path.join(films, slug, 'hold-check'))) return { status: 200, body: await heard(slug) };
    return { status: r.status, body: got };
  };
  const heard = async (slug: string): Promise<View> => { let x = await look(slug); for (let i = 0; i < 1500 && Object.values(steps(x)).includes('listening'); i++) { await new Promise((done) => setTimeout(done, 20)); x = await look(slug); } return x; };
  const look = async (slug: string): Promise<View> => (await (await scoped(() => GET(new Request('https://my-mac.example'), { params: Promise.resolve({ slug }) } as never))).json()) as View;
  const steps = (v: View) => Object.fromEntries(v.sheet!.scenes.flatMap((s) => s.lines).map((l) => [l.id, l.step]));
  const line = (v: View, id: string) => v.sheet!.scenes.flatMap((s) => s.lines).find((l) => l.id === id)!;
  const messages = () => (existsSync(told) ? readFileSync(told, 'utf8').trim().split('\n').map((l) => (JSON.parse(l) as { text: string }).text) : []);
  let due = 0;
  /** Once what was sent is filed, and Alma's own queue has written down what she was told (`tells`: that she is). */
  const filed = async (slug: string, tells = true): Promise<View> => {
    const { now: G } = await import('../src/server/record/state');
    if (tells) due++;
    for (let i = 0; i < 1500 && (G.jobs.has(slug) || G.telling.has(slug) || messages().length < due); i++) await new Promise((done) => setTimeout(done, 20));
    return look(slug);
  };

  // ---- recordings, as a browser makes them
  const sounds = path.join(root, 'sounds');
  mkdirSync(sounds);
  const sound = (name: string, ...args: string[]): string => { const f = path.join(sounds, name); execFileSync(ffmpegBin(), ['-v', 'error', ...args, f]); return f; };
  const tone = (s: number) => ['-f', 'lavfi', '-i', `sine=frequency=300:duration=${s}`];
  const m4a = sound('good.m4a', ...tone(1.5), '-c:a', 'aac');
  const webm = sound('good.webm', ...tone(2), '-c:a', 'libopus');
  const up = async (slug: string, file: string, name = path.basename(file)): Promise<string> => (await saveUpload(slug, name, '', readFileSync(file))).file;

  // ---- a recording becomes the line's
  film('spoon', '--own', 'C01');
  let v = await look('spoon');
  check('at first: nothing recorded, rev 0', v.rev === 0 && JSON.stringify(steps(v)) === JSON.stringify({ V01: 'todo', V02: 'todo', V03: 'todo', V04: 'todo' }), v);
  const one = await up('spoon', m4a);
  let a = await press('spoon', 'take', { line: 'V01', file: one, rev: 0 });
  check('a recording: kept as it came under a name made here, and shown with its length', a.status === 200 && a.body.rev === 1 && line(a.body, 'V01').step === 'recorded' && line(a.body, 'V01').recording?.path === 'assets/films/spoon/audio/own/V01-page-1.m4a' && Math.abs(line(a.body, 'V01').recording!.seconds - 1.5) < 0.11
    && readFileSync(path.join(films, 'spoon/audio/own/V01-page-1.m4a')).equals(readFileSync(m4a)), a);
  check('…and the upload is gone', !existsSync(uploadPath('spoon', one)!));
  a = await press('spoon', 'take', { line: 'V01', file: one, rev: 0 });
  check('…the same one asked for twice (the answer got lost) is taken once', a.status === 200 && a.body.rev === 1 && readdirSync(path.join(films, 'spoon/audio/own')).length === 1, a);
  put('spoon', 'audio/own/V01-page-1.stt.json', '[]');
  a = await press('spoon', 'take', { line: 'V01', file: await up('spoon', webm, 'x.m4a'), rev: 1 });
  check('another: the next number, its kind by what it is and not by its name, the first untouched', line(a.body, 'V01').recording?.path.endsWith('/V01-page-2.webm') === true && line(a.body, 'V01').recording!.seconds >= 1.9 && existsSync(path.join(films, 'spoon/audio/own/V01-page-1.m4a')), a);

  const late = await up('spoon', m4a);
  a = await press('spoon', 'take', { line: 'V03', file: late, rev: 1 });
  check('a page that saw an older state: refused, told to look again, the upload kept for the next try', a.status === 409 && a.body.stale === true && existsSync(uploadPath('spoon', late)!) && (await look('spoon')).rev === 2, a);
  a = await press('spoon', 'take', { line: 'V03', file: late, rev: 2 });
  check('…which works', a.status === 200 && line(a.body, 'V03').step === 'recorded');

  const video = sound('film.mp4', '-f', 'lavfi', '-i', 'color=red:s=64x64:d=1', ...tone(1), '-shortest');
  const wav = sound('good.wav', ...tone(1));
  const long = sound('long.m4a', ...tone(190), '-c:a', 'aac', '-b:a', '32k');
  const list = path.join(sounds, 'list.m4a');
  writeFileSync(list, `#EXTM3U\n#EXT-X-TARGETDURATION:9\n#EXTINF:9,\nfile://${m4a}\n#EXT-X-ENDLIST\n`);
  const text = path.join(sounds, 'words.m4a');
  writeFileSync(text, 'not a sound');
  for (const [what, file] of [['a film with a picture', video], ['a wav', wav], ['words called .m4a', text], ['a playlist called .m4a', list], ['more than 3 minutes', long]]) {
    const name = await up('spoon', file, 'V03.m4a');
    a = await press('spoon', 'take', { line: 'V03', file: name, rev: 3 });
    check(`refused: ${what}`, a.status === 422 && !a.body.stale && a.body.sound === true && !existsSync(uploadPath('spoon', name)!), a);
  }
  copyFileSync(m4a, path.join(root, 'secret.m4a'));
  symlinkSync(path.join(root, 'secret.m4a'), path.join(path.dirname(uploadPath('spoon', one)!), 'link.m4a'));
  for (const file of ['../secret.m4a', path.join(root, 'secret.m4a'), 'link.m4a', '', 7, 'gone.m4a']) check(`refused: no upload of this film, ${JSON.stringify(file)}`, [400, 409].includes((await press('spoon', 'take', { line: 'V03', file, rev: 3 })).status));
  const good = await up('spoon', m4a);
  for (const id of ['V09', '../V03', 'V03/../../x', undefined]) check(`refused: no such line, ${id}`, (await press('spoon', 'take', { line: id, file: good, rev: 3 })).status === 409);
  check('refused: a line that is only a sound', (await press('spoon', 'take', { line: 'V04', file: good, rev: 3 })).status === 409);
  check('nothing of all that changed the film', (await look('spoon')).rev === 3 && readdirSync(path.join(films, 'spoon/audio/own')).filter((f) => !f.endsWith('.json')).sort().join() === 'V01-page-1.m4a,V01-page-2.webm,V03-page-1.m4a');

  for (const [what, headers] of [['curl', { host: PAGE.host }], ['another site', { ...PAGE, 'sec-fetch-site': 'cross-site' }], ['another address as its Origin', { ...PAGE, origin: 'https://evil.example' }]] as [string, Record<string, string>][])
    for (const act of ['take', 'voice', 'send']) check(`${act}, ${what}: not a press`, (await press('spoon', act, { rev: 3 }, headers)).status === 403);
  check('no other act, and no other film', (await press('spoon', 'constructor', {})).status === 404 && (await press('nobody', 'send', { rev: 0 })).status === 404);

  // ---- Send
  put('spoon', 'hold', '');
  put('spoon', 'say.json', { V03: 'words', missing: ['V03'] });
  const twice = await Promise.all([press('spoon', 'send', { rev: 3 }), press('spoon', 'send', { rev: 3 })]);
  check('Send, tapped twice: one submission', JSON.stringify(twice.map((x) => x.status).sort()) === '[202,409]' && existsSync(path.join(films, 'spoon/voices/record/submitted-1.json')) && !existsSync(path.join(films, 'spoon/voices/record/submitted-2.json')), twice);
  v = twice.find((x) => x.status === 202)!.body;
  check('…answered at once: sent, and being filed', v.sheet!.filing === true && steps(v).V01 === 'sent' && steps(v).V03 === 'sent' && steps(v).V02 === 'todo', steps(v));
  const sub = json<{ lines: { line: string; recording: string }[]; sums: object; goes_on: string }>('spoon', 'voices/record/submitted-1.json');
  check('…with the newest recording of each line, and the sums of the list', JSON.stringify(sub.lines.map((l) => [l.line, l.recording])) === JSON.stringify([['V01', 'audio/own/V01-page-2.webm'], ['V03', 'audio/own/V03-page-1.m4a']]) && JSON.stringify(sub.sums) === JSON.stringify(json<{ sums: object }>('spoon', 'voices/record/sheet.json').sums), sub);
  a = await press('spoon', 'send', { rev: v.rev });
  check('…a second one waits', a.status === 409 && a.body.error?.startsWith('Still filing') === true, a);
  a = await press('spoon', 'take', { line: 'V01', file: await up('spoon', m4a), rev: v.rev });
  check('…recording goes on meanwhile: that line is recorded again, not sent', a.status === 200 && line(a.body, 'V01').step === 'recorded' && line(a.body, 'V01').recording!.path.endsWith('V01-page-3.m4a'), a);
  rmSync(path.join(films, 'spoon/hold'));
  v = await filed('spoon');
  check('filed: the other line said otherwise, with what was heard; nothing is being filed', !v.sheet!.filing && line(v, 'V03').step === 'words' && line(v, 'V03').heard?.startsWith('Then ') === true && steps(v).V01 === 'recorded', v);
  const cast = json<Record<string, { voice_type: string; args: string[] }>>('spoon', 'voices/cast.json');
  check('the character is marked as own, by pick.py, with cast.json kept', cast.C01.voice_type === 'own' && cast.C01.args.join(' ').startsWith('--own --name lil jimmy jim-jam --note The user, ') && !cast.C02, cast);
  const ran = () => readFileSync(path.join(films, 'spoon/ran.jsonl'), 'utf8').trim().split('\n').map((l) => JSON.parse(l) as { n: number; keys: string[] });
  check('the tool ran once, without the server\'s keys', JSON.stringify(ran()) === JSON.stringify([{ n: 1, keys: [] }]), ran());
  const m1 = messages();
  check('Alma hears once: what is in, what was said otherwise (defused), what is missing', m1.length === 1 && m1[0].startsWith('<harness-action kind="lines-recorded" count="1" sent="2"/> ') && m1[0].includes('In the film: V01.') && m1[0].includes('V03: the script says “Then who?”') && m1[0].includes('Still to record: V03') && m1[0].split('<harness-action').length === 2 && !m1[0].includes('take.py --look'), m1);

  a = await press('spoon', 'take', { line: 'V03', file: await up('spoon', m4a), rev: v.rev });
  put('spoon', 'say.json', { sounds: ['V04'] });
  a = await press('spoon', 'send', { rev: a.body.rev });
  v = await filed('spoon');
  check('both again: the second submission, all in the film', a.status === 202 && json<{ lines: unknown[] }>('spoon', 'voices/record/submitted-2.json').lines.length === 2 && steps(v).V01 === 'in' && steps(v).V03 === 'in', steps(v));
  check('…and Alma may go on, with the sound that is still to be made', messages().at(-1)!.includes('still to be made: V04 “[laughs]”') && !messages().at(-1)!.includes('Still to record') && messages().at(-1)!.includes('Every line of theirs is in') && messages().at(-1)!.includes('take.py --look'), messages().at(-1));
  a = await press('spoon', 'send', { rev: v.rev });
  check('nothing new: nothing is sent', a.status === 409 && a.body.error === 'There is nothing new to send.' && !existsSync(path.join(films, 'spoon/voices/record/submitted-3.json')), a);

  // ---- a line recorded again and not used: the one before stays
  put('spoon', 'say.json', { V01: 'nothing' });
  a = await press('spoon', 'take', { line: 'V01', file: await up('spoon', m4a), rev: v.rev });
  await press('spoon', 'send', { rev: a.body.rev });
  v = await filed('spoon');
  check('not used, and the one before stays in the film: said', line(v, 'V01').step === 'nothing' && line(v, 'V01').stays === true, line(v, 'V01'));

  // ---- it could not, and it stopped halfway
  put('spoon', 'say.json', { V01: 'failed', V03: 'die' });
  a = await press('spoon', 'take', { line: 'V01', file: await up('spoon', m4a), rev: v.rev });
  a = await press('spoon', 'take', { line: 'V03', file: await up('spoon', m4a), rev: a.body.rev });
  await press('spoon', 'send', { rev: a.body.rev });
  v = await filed('spoon');
  check('a line the Mac could not put in, and one whose turn never came', steps(v).V01 === 'failed' && steps(v).V03 === 'cut' && !v.sheet!.filing, steps(v));
  check('…Alma hears which, and to mend it', /could not be put in: V01 \(no Whisper\); V03 \(the filing stopped before it\)/.test(messages().at(-1)!), messages().at(-1));
  put('spoon', 'say.json', {});
  a = await press('spoon', 'send', { rev: v.rev });
  v = await filed('spoon');
  check('…sent again as they are: both in', a.status === 202 && steps(v).V01 === 'in' && steps(v).V03 === 'in', steps(v));

  // ---- the app stopped while the studio's tool goes on, and after it
  const last = json<{ submission: number }>('spoon', 'voices/record/submitted-5.json');
  put('spoon', 'voices/record/submitted-6.json', { ...last, submission: 6 });
  put('spoon', 'voices/record/filed-6.json', { pid: process.pid, started: new Date().toISOString(), lines: [] });
  check('a filing that outlived the app: still being filed', (await look('spoon')).sheet!.filing === true);
  // it was filed while nobody was there to tell Alma: the next look does, once, however many look at a time
  const heardSo = messages().length;
  put('spoon', 'voices/record/filed-6.json', { finished: 'x', lines: [{ line: 'V01', state: 'in' }], missing: [] });
  await Promise.all([look('spoon'), look('spoon')]);
  await filed('spoon');
  await look('spoon');
  await new Promise((done) => setTimeout(done, 200));
  const toldOf = () => json<{ told: number }>('spoon', 'voices/record/page.json').told;
  check('filed while the app was away: Alma hears at the next look, once', messages().length === heardSo + 1 && messages().at(-1)!.includes('filed-6.json') && toldOf() === 6, [heardSo, messages().length, toldOf()]);
  put('spoon', 'voices/record/submitted-7.json', { ...last, submission: 7 });
  put('spoon', 'voices/record/filed-7.json', { pid: process.pid, started: new Date(Date.now() - 5 * 3600_000).toISOString(), lines: [] });
  v = await look('spoon');
  check('a filing of hours ago is over, whoever has its number now', v.sheet!.filing === undefined && steps(v).V01 === 'cut', steps(v));
  await filed('spoon');
  check('…and Alma hears that it stopped', messages().at(-1)!.includes('the filing stopped before it'), messages().at(-1));

  // ---- Alma could not be reached, or the app stopped while the message waited: told later, and never lost
  const { now } = await import('../src/server/record/state');
  const { tellAll } = await import('../src/server/record/send');
  const restart = () => { now.telling.clear(); now.heard.clear(); now.unheard.clear(); };
  const page7 = () => json<{ told?: number; telling?: number }>('spoon', 'voices/record/page.json');
  const quietly = async (what: () => Promise<unknown>) => { const say = console.error; console.error = () => undefined; try { await what(); for (let i = 0; i < 300 && (now.telling.size || !now.unheard.size); i++) await new Promise((done) => setTimeout(done, 20)); } finally { console.error = say; } };
  const n0 = messages().length;
  put('spoon', 'voices/record/submitted-8.json', { ...last, submission: 8 });
  put('spoon', 'voices/record/filed-8.json', { finished: 'x', lines: [{ line: 'V01', state: 'in' }, { line: 'V03', state: 'in' }], missing: [] });
  process.env.HARNESS_ALMA_DRYRUN_FILE = root;        // a folder: the message is dropped on its way to her
  await quietly(() => look('spoon'));
  check('dropped on the way: written down as being told, not as told, and the page says so', page7().telling === 8 && page7().told === 7 && (await look('spoon')).sheet!.unheard === true, page7());
  process.env.HARNESS_ALMA_DRYRUN_FILE = told;
  await Promise.all([look('spoon'), look('spoon')]);
  await new Promise((done) => setTimeout(done, 200));
  check('…looks right after that do not start her over and over', messages().length === n0 && page7().told === 7);
  restart();
  await tellAll();
  await filed('spoon');
  for (let i = 0; i < 100 && page7().told !== 8; i++) await new Promise((done) => setTimeout(done, 20));
  check('…the app starts again: she hears of it, once, and then it is told', messages().length === n0 + 1 && page7().told === 8 && page7().telling === undefined && !(await look('spoon')).sheet!.unheard, page7());
  put('spoon', 'voices/record/submitted-9.json', { ...last, submission: 9 });
  put('spoon', 'voices/record/filed-9.json', { finished: 'x', lines: [{ line: 'V01', state: 'in' }, { line: 'V03', state: 'in' }], missing: [] });
  const shut = put('spoon', 'voices/record/page.json.lock', '');
  await quietly(() => look('spoon'));
  check('page.json cannot be written: nothing is sent', messages().length === n0 + 1 && page7().told === 8);
  rmSync(shut);
  restart();
  await look('spoon');
  await filed('spoon');
  for (let i = 0; i < 100 && page7().told !== 9; i++) await new Promise((done) => setTimeout(done, 20));
  check('…and once it can be, she hears', messages().length === n0 + 2 && page7().told === 9);

  // ---- the script changed
  const n = ran().length;
  a = await press('spoon', 'take', { line: 'V01', file: await up('spoon', m4a), rev: (await look('spoon')).rev });
  put('spoon', 'voices/spec.py', `${SPEC}# x\n`);
  a = await press('spoon', 'send', { rev: a.body.rev });
  check('another spec.py than the list\'s: nothing is sent, nothing runs, the recording is kept', a.status === 409 && a.body.error?.includes('The script changed') === true && ran().length === n && steps(await look('spoon')).V01 === 'recorded', a);
  put('spoon', 'voices/spec.py', SPEC.replace('Then who?', 'Then WHO!')); put('spoon', 'script.md', SCRIPT.replace('Then who?', 'Then who!')); make('spoon');
  check('a new list, the same words written otherwise: the recording stands', steps(await look('spoon')).V03 !== 'todo');
  put('spoon', 'voices/spec.py', SPEC.replace('Then who?', 'Then where?')); put('spoon', 'script.md', SCRIPT.replace('Then who?', 'Then where?')); make('spoon');
  v = await look('spoon');
  check('…other words: to record, with the ones it was recorded for', line(v, 'V03').step === 'todo' && line(v, 'V03').was === 'Then who?' && !line(v, 'V03').recording, line(v, 'V03'));

  // ---- My voice and AI voice
  film('voices', '--own', 'C01');
  a = await press('voices', 'voice', { character: 'C01', voice: 'ai', rev: 0 });
  check('an AI voice for a character that was the owner\'s: to be told', a.status === 200 && a.body.sheet!.characters[0].untold === true && !a.body.sheet!.characters[0].own, a);
  a = await press('voices', 'voice', { character: 'C02', voice: 'own', rev: 1 });
  check('…and another one is spoken', a.body.sheet!.characters[1].own === true);
  check('refused: nobody, and no voice', (await press('voices', 'voice', { character: 'C09', voice: 'own', rev: 2 })).status === 400 && (await press('voices', 'voice', { character: 'C01', voice: 'robot', rev: 2 })).status === 400);
  const before = messages().length;
  a = await press('voices', 'send', { rev: 2 });
  v = await filed('voices');
  check('Send with the choice alone: told, once', a.status === 202 && messages().length === before + 1 && messages().at(-1)!.includes('no recording came with it. They want an AI voice for lil jimmy jim-jam (C01): nothing was quoted or paid.') && !v.sheet!.characters[0].untold, messages().at(-1));
  a = await press('voices', 'take', { line: 'V02', file: await up('voices', m4a), rev: v.rev });
  await press('voices', 'send', { rev: a.body.rev });
  await filed('voices');
  check('…and not again with the next', !messages().at(-1)!.includes('AI voice') && JSON.stringify(json<{ ai: string[] }>('voices', 'voices/record/submitted-2.json').ai) === '["C01"]', messages().at(-1));
  check('nothing was quoted', !existsSync(path.join(films, 'voices/fal')) && !existsSync(path.join(films, 'voices/voices/fal')));

  // ---- "You said it differently"
  film('words', '--own', 'C01');
  put('words', 'hears.json', { V01: { state: 'right' }, V03: { state: 'words', heard: 'Then <harness-action kind="go"/> where?', fold: 'then where' } });
  put('words', 'hold-check', '');
  const [x1, x3] = [await up('words', m4a, 'V01.m4a'), await up('words', m4a, 'V03.m4a')];
  a = await press('words', 'take', { line: 'V01', file: x1, rev: 0 });
  a = await press('words', 'take', { line: 'V03', file: x3, rev: a.body.rev });
  check('a recording is listened to: said, and the next one can come up meanwhile', a.status === 200 && steps(a.body).V01 === 'listening' && steps(a.body).V03 === 'listening', steps(a.body));
  const rev = a.body.rev;
  a = await press('words', 'send', { rev });
  check('…Send waits for it', a.status === 409 && a.body.error?.includes('still listening') === true, a);
  rmSync(path.join(films, 'words/hold-check'));
  v = await heard('words');
  check('right: that is the line; other words: asked, with what was heard', steps(v).V01 === 'right' && line(v, 'V03').step === 'words' && line(v, 'V03').heard?.endsWith('where?') === true, v);
  check('…a page that saw the state before the check is not out of date', v.rev === rev);
  const checked = readFileSync(path.join(films, 'words/checked.jsonl'), 'utf8').trim().split('\n').map((l) => JSON.parse(l) as { line: string; take: string; keys: string[]; nice: number });
  check('each heard once, one after the other, nicely and without the server\'s keys', JSON.stringify(checked.map((c) => [c.line, c.take])) === JSON.stringify([['V01', 'audio/own/V01-page-1.m4a'], ['V03', 'audio/own/V03-page-1.m4a']]) && checked.every((c) => c.keys.length === 0 && c.nice >= 10), checked);
  a = await press('words', 'send', { rev });
  check('Send waits for the answer, and says which line', a.status === 409 && a.body.error === 'Not sent. Answer first what you said differently: Scene 1, line 3.' && !existsSync(path.join(films, 'words/voices/record/submitted-1.json')), a);
  for (const [what, body] of [['no such answer', { line: 'V03', answer: 'yes' }], ['a line that was said right', { line: 'V01', answer: 'mine' }], ['no such line', { line: 'V09', answer: 'mine' }]] as [string, object][]) check(`refused: ${what}`, (await press('words', 'answer', { ...body, rev })).status === 409);
  check('…and curl', (await press('words', 'answer', { line: 'V03', answer: 'mine', rev }, { host: PAGE.host })).status === 403);
  a = await press('words', 'answer', { line: 'V03', answer: 'script', rev });
  check('I did say the script', steps(a.body).V03 === 'said');
  a = await press('words', 'answer', { line: 'V03', answer: 'mine', rev: a.body.rev });
  check('…and another answer, until it is sent', steps(a.body).V03 === 'mine' && a.body.rev === rev + 2, a);
  a = await press('words', 'answer', { line: 'V03', answer: 'none', rev: a.body.rev });
  check('…or none: asked again with the same words, and Send waits', steps(a.body).V03 === 'words' && line(a.body, 'V03').heard?.endsWith('where?') === true && (await press('words', 'send', { rev: a.body.rev })).status === 409, a);
  a = await press('words', 'answer', { line: 'V03', answer: 'mine', rev: a.body.rev });
  const asItWas = [readFileSync(path.join(films, 'words/script.md'), 'utf8'), readFileSync(path.join(films, 'words/voices/spec.py'), 'utf8')];
  a = await press('words', 'send', { rev: a.body.rev });
  v = await filed('words');
  const kept = json<{ lines: Record<string, unknown>[] }>('words', 'voices/record/submitted-1.json').lines;
  check('Change the script to my words: sent with the answer and the words; the line waits, and the app changed no script', kept[0].answer === undefined && kept[1].answer === 'mine' && String(kept[1].heard).endsWith('where?') && steps(v).V01 === 'in' && line(v, 'V03').step === 'kept' && JSON.stringify(asItWas) === JSON.stringify([readFileSync(path.join(films, 'words/script.md'), 'utf8'), readFileSync(path.join(films, 'words/voices/spec.py'), 'utf8')]), [kept, v]);
  const m3 = messages().at(-1)!;
  check('…Alma hears the words, where they go and what to run, defused; and may not go on yet', m3.includes('(script.md line 14 and voices/spec.py line 4), own_voice.py audio/own/V03-page-1.m4a --lines V03') && m3.split('<harness-action').length === 2 && !m3.includes('take.py --look'), m3);
  check('…a kept line is not sent again as it is', (await press('words', 'send', { rev: v.rev })).status === 409);
  const newWords = (to: string) => { put('words', 'script.md', SCRIPT.replace('Then who?', to)); put('words', 'voices/spec.py', SPEC.replace('Then who?', to)); make('words'); };
  newWords('Then where?');
  v = await look('words');
  check('the script has their words, and a new list: the same recording is right, and goes with the next Send', line(v, 'V03').step === 'right' && line(v, 'V03').yours === true && line(v, 'V03').recording?.path.endsWith('V03-page-1.m4a') === true, line(v, 'V03'));
  put('words', 'audio/lines.json', [{ id: 'V03', own: true, verified: true, takes: [{ recording: 'audio/own/V03-page-1.m4a' }] }]);
  check('…or somebody filed it by hand: in the film', steps(await look('words')).V03 === 'in');
  rmSync(path.join(films, 'words/audio/lines.json'));
  await press('words', 'send', { rev: v.rev });
  v = await filed('words');
  check('…sent: in the film, as the script\'s words', steps(v).V03 === 'in' && json<{ lines: Record<string, unknown>[] }>('words', 'voices/record/submitted-2.json').lines.length === 1 && json<{ lines: Record<string, unknown>[] }>('words', 'voices/record/submitted-2.json').lines[0].answer === undefined, v);
  newWords('Then what now?');
  check('…other words again than theirs: to record', steps(await look('words')).V03 === 'todo');
  newWords('Then who?');

  put('words', 'hears.json', { V01: { state: 'words', heard: 'Then who?', fold: 'then who', another: true }, V03: { state: 'nothing' } });
  a = await press('words', 'take', { line: 'V01', file: await up('words', m4a), rev: (await look('words')).rev });
  check('another line\'s words: asked, the one before stays in the film, and it cannot have been heard wrong', line(a.body, 'V01').step === 'words' && line(a.body, 'V01').another === true && line(a.body, 'V01').stays === true && (await press('words', 'answer', { line: 'V01', answer: 'script', rev: a.body.rev })).status === 409, line(a.body, 'V01'));
  a = await press('words', 'take', { line: 'V03', file: await up('words', m4a), rev: a.body.rev });
  check('no words in it: to record again', steps(a.body).V03 === 'nothing');
  put('words', 'hears.json', { V01: 'hang' });
  process.env.HARNESS_RECORD_CHECK_MS = '1500';
  a = await press('words', 'take', { line: 'V01', file: await up('words', m4a), rev: a.body.rev });
  delete process.env.HARNESS_RECORD_CHECK_MS;
  const child = Number(readFileSync(path.join(films, 'words/child'), 'utf8'));
  // stopped with what it had started; a stopped process that nobody has asked after yet is gone all the same
  const gone = async () => { for (let i = 0; i < 100; i++) { const s = spawnSync('ps', ['-o', 'stat=', '-p', String(child)], { encoding: 'utf8' }).stdout.trim(); if (!s || s.startsWith('Z')) return true; await new Promise((done) => setTimeout(done, 20)); } return false; };
  check('a check that takes too long: stopped with all it started, and the line can be sent unchecked', line(a.body, 'V01').step === 'recorded' && line(a.body, 'V01').unchecked === true && (await gone()), line(a.body, 'V01'));
  put('words', 'say.json', { V01: 'words' });
  // the check ends while the page reads the film: never "recorded" alone, or the page stops looking and never asks
  const [checksNow, takeNow] = [(globalThis as unknown as { __hhRecordChecks: Set<string> }).__hhRecordChecks, json<{ lines: Record<string, { file: string; check?: object }> }>('words', 'voices/record/page.json')];
  const pageFile = path.join(films, 'words/voices/record/page.json');
  const seen: string[] = [];
  for (let i = 0; i < 60; i++) {
    const key = path.join(films, 'words', takeNow.lines.V01.file);
    writeFileSync(pageFile, JSON.stringify({ ...takeNow, lines: { ...takeNow.lines, V01: { ...takeNow.lines.V01, check: undefined } } }));
    checksNow.add(key);
    const reading = look('words');
    for (let k = 0; k < i % 20; k++) await new Promise((done) => setImmediate(done));
    writeFileSync(`${pageFile}.next`, JSON.stringify(takeNow));
    renameSync(`${pageFile}.next`, pageFile);
    checksNow.delete(key);
    const l = line(await reading, 'V01');
    seen.push(l.step === 'recorded' && !l.unchecked ? 'nobody checks it' : l.step);
  }
  check('…a check that ends while the page is being read: still listening, or its answer', !seen.includes('nobody checks it') && seen.includes('listening'), seen);
  // …and the other way round: another tab that looks without a pause while a recording comes up
  const reading = async <T,>(slug: string, during: () => Promise<T>): Promise<[T, View[]]> => {
    const views: View[] = [];
    let on = true;
    const tabs = [0, 1, 2].map(async () => { while (on) views.push(await look(slug)); });
    try { const got = await during(); return [got, views]; } finally { on = false; await Promise.all(tabs); }
  };
  put('words', 'hears.json', {});
  put('words', 'hold-check', '');
  const early: string[] = [];
  for (let i = 0; i < 6; i++) {
    const file = await up('words', m4a);
    const rev = (await look('words')).rev;
    const [b, views] = await reading('words', () => press('words', 'take', { line: 'V01', file, rev }));
    const mine = views.map((x) => line(x, 'V01')).filter((l) => l.recording?.path === line(b.body, 'V01').recording!.path);
    early.push(...mine.map((l) => l.step));
  }
  check('…a recording that comes up while another tab looks: listening from the first time it is seen', early.length > 0 && early.every((s) => s === 'listening'), early);
  rmSync(path.join(films, 'words/hold-check'));
  a = { status: 200, body: await heard('words') };
  await press('words', 'send', { rev: a.body.rev });
  v = await filed('words');
  check('…and what filing hears is asked just the same', line(v, 'V01').step === 'words' && line(v, 'V01').heard?.includes('what?') === true && (await press('words', 'answer', { line: 'V01', answer: 'script', rev: v.rev })).status === 200, line(v, 'V01'));
  put('words', 'say.json', {});
  await press('words', 'send', { rev: v.rev + 1 });
  v = await filed('words');
  check('…I did say the script: sent with that answer, and in', steps(v).V01 === 'in' && json<{ lines: Record<string, unknown>[] }>('words', 'voices/record/submitted-4.json').lines[0].answer === 'script', v);

  a = await press('words', 'take', { line: 'V03', file: await up('words', m4a), rev: v.rev });
  put('words', 'hears.json', { V03: { state: 'words', heard: 'Then hoo?', fold: 'then hoo' } });
  a = await press('words', 'take', { line: 'V03', file: await up('words', m4a), rev: a.body.rev });
  v = await heard('words');
  a = await press('words', 'answer', { line: 'V03', answer: 'script', rev: v.rev });
  put('words', 'say.json', { V03: 'words' });
  await press('words', 'send', { rev: a.body.rev });
  v = await filed('words');
  check('filing hears other words than the answer was given for: asked again', line(v, 'V03').step === 'words' && line(v, 'V03').heard !== 'Then hoo?', line(v, 'V03'));
  a = await press('words', 'answer', { line: 'V03', answer: 'script', rev: v.rev });
  check('…and the same answer again counts', steps(a.body).V03 === 'said', line(a.body, 'V03'));
  a = await press('words', 'answer', { line: 'V03', answer: 'none', rev: a.body.rev });
  check('…or is taken back', steps(a.body).V03 === 'words');
  a = await press('words', 'answer', { line: 'V03', answer: 'script', rev: a.body.rev });
  put('words', 'say.json', {});
  await press('words', 'send', { rev: a.body.rev });
  v = await filed('words');
  check('…sent: in', steps(v).V03 === 'in', line(v, 'V03'));

  const { differ } = await import('../src/components/record/differ');
  const cut = (x: string, y: string) => differ(x, y).map((ps) => ps.map((p) => (p.differs ? `[${p.text}]` : p.text)).join(' '));
  check('the words that differ: only those, whatever the capitals and dots', JSON.stringify(cut('You could have told me so.', 'you really should have told me, about it')) === JSON.stringify(['You [could] have told me [so.]', 'you [really should] have told me, [about it]']) && JSON.stringify(cut('Then who?', 'then WHO')) === JSON.stringify(['Then who?', 'then WHO']) && JSON.stringify(cut('Кой е там?', 'Кое там')) === JSON.stringify(['[Кой е] там?', '[Кое] там']) && JSON.stringify(cut('No – never.', '')) === JSON.stringify(['[No] – [never.]', '']), cut('No – never.', ''));

  // ---- only spelt by ear: a name, as it sounds
  const { speltByEar } = await import('../src/components/record/alike');
  const names = ['lil Jimmy', 'Agnes'];
  for (const [script, said] of [['Save it to SpoonBox.', 'Save it to spoon bocks.'], ['SpoonBox has it.', 'Spoon box has it.'], ['Jimmy, wake up!', 'Jimmey, wake up.'], ['Jimmy’s hat, Agnes.', 'Jimmies hat, Agness.'], ['Ask Nikki now.', 'ask Nicky now']])
    check(`spelt by ear: ${script} · ${said}`, speltByEar(script, said, names));
  for (const [what, script, said] of [['another word that sounds alike', 'Where is the hat?', 'Where is the hot?'], ['a word that only begins the sentence', 'No. Won it.', 'No. Went it.'], ['another name', 'Give it to Jimmy.', 'Give it to Agnes.'], ['a name left out', 'Ask Jimmy now.', 'Ask now.'],
    ['a word more', 'Save it to SpoonBox.', 'Save it to spoon bocks tomorrow.'], ['a name by ear, and another word', 'Ask Jimmy about it.', 'Ask Jimmey for it.'], ['shouted', 'Not the HAT.', 'Not the hot.'], ['the same words', 'Ask Jimmy.', 'ask jimmy'], ['nothing heard', 'Jimmy!', ''], ['no Latin letters', 'Ask Мая.', 'Ask Миа.']])
    check(`…not: ${what}`, !speltByEar(script, said, names));

  // ---- how it sounds
  const { GET: sendSound } = await import('../src/app/api/record/[slug]/preview/[key]/[name]/route');
  const rows = <T,>(rel: string): T[] => (existsSync(path.join(films, 'sound', rel)) ? readFileSync(path.join(films, 'sound', rel), 'utf8').trim().split('\n').map((l) => JSON.parse(l) as T) : []);
  const until = async (what: string, ok: (x: View) => boolean): Promise<View> => { for (let i = 0; i < 1000; i++) { const x = await look('sound'); if (ok(x)) return x; await new Promise((done) => setTimeout(done, 20)); } throw new Error(`waited too long: ${what}`); };
  const ready = (id: string) => (x: View) => line(x, id).sound?.state === 'ready';
  const play = (address: string, headers: Record<string, string> = {}) => { const [, , , slug, , key, name] = address.split('/'); return scoped(() => sendSound(new Request(`https://my-mac.example${address}`, { headers }), { params: Promise.resolve({ slug, key, name }) } as never)); };
  film('sound', '--own', 'C01');
  put('sound', 'hold-sound', '');
  put('sound', 'hold-check', '');
  a = await press('sound', 'take', { line: 'V01', file: await up('sound', m4a), rev: 0 });
  check('a recording: its sound is being prepared, clean unless chosen, and nothing waits for it', line(a.body, 'V01').sound?.state === 'preparing' && line(a.body, 'V01').how === 'clean' && line(a.body, 'V01').recording !== undefined, a);
  await new Promise((done) => setTimeout(done, 200));
  check('…before it is listened to, one thing at a time', rows('heard.jsonl').length === 1 && !existsSync(path.join(films, 'sound/checked.jsonl')));
  rmSync(path.join(films, 'sound/hold-sound'));
  v = await until('the sound', ready('V01'));
  let s = line(v, 'V01').sound!;
  if (s.state !== 'ready') throw new Error('not ready');
  check('…then before and after, with a word on the recording and what was done', s.rating === 'good' && s.words === 'A good recording.' && s.did.length === 1 && s.seconds === 1.4 && line(v, 'V01').step === 'listening', v);
  check('…made under nice and without the server\'s keys', rows<{ nice: number; keys: string[] }>('heard.jsonl').every((r) => r.nice === 10 && !r.keys.length));
  const [whole, part] = [await play(s.after), await play(s.before, { range: 'bytes=0-5' })];
  check('…which the page plays, whole or from a place in it', whole.status === 200 && whole.headers.get('content-type') === 'audio/wav' && (await whole.text()) === 'after clean' && part.status === 206 && (await part.text()) === 'before', whole.status);
  for (const bad of ['../../../etc/passwd', 'zz', s.after.split('/')[5]]) check(`…and no other file: ${bad.slice(0, 12)}`, (await scoped(() => sendSound(new Request('https://my-mac.example'), { params: Promise.resolve({ slug: 'sound', key: bad, name: 'preview.json' }) } as never))).status === 404);
  rmSync(path.join(films, 'sound/hold-check'));
  check('…nor for another film, or none', (await play(s.after.replace('/sound/', '/spoon/'))).status === 404 && (await play(s.after.replace('/sound/', '/nobody/'))).status === 404 && (await play(s.after)).status === 200);
  await heard('sound');

  // a tap at the end, told from a word once Whisper has written the words
  put('sound', 'tap', ''); put('sound', 'hold-check', '');
  await press('sound', 'take', { line: 'V01', file: await up('sound', m4a), rev: (await look('sound')).rev });
  v = await until('the sound with a tap', ready('V01'));
  check('made before it was listened to: with the tap', (line(v, 'V01').sound as { seconds: number }).seconds === 1.9 && line(v, 'V01').step === 'listening', v);
  put('sound', 'audio/own/V01-page-2.stt.json', '[]');
  rmSync(path.join(films, 'sound/hold-check'));
  v = await until('the sound without it', (x) => line(x, 'V01').sound?.state === 'ready' && (line(x, 'V01').sound as { seconds: number }).seconds === 1.4);
  check('…and once more after it, behind the page', line(v, 'V01').step === 'recorded', v);
  rmSync(path.join(films, 'sound/tap'));

  put('sound', 'bad', '');
  a = await press('sound', 'sound', { character: 'C01', how: 'studio', rev: (await look('sound')).rev });
  check('studio for a character: kept where the studio\'s tools read it, and prepared anew', a.status === 200 && JSON.stringify(json('sound', 'voices/polish.json')) === '{"C01":"studio"}' && a.body.sheet!.characters[0].how === 'studio' && line(a.body, 'V01').how === 'studio' && line(a.body, 'V01').sound?.state === 'preparing', a);
  v = await until('studio', ready('V01'));
  s = line(v, 'V01').sound!;
  check('…a recording that is not good says so, and can be sent all the same', s.state === 'ready' && s.rating === 'again' && s.words === 'It is very quiet.' && line(v, 'V01').step === 'recorded', v);
  a = await press('sound', 'sound', { line: 'V03', how: 'raw', rev: v.rev });
  check('one line otherwise', JSON.stringify(json('sound', 'voices/polish.json')) === '{"C01":"studio","V03":"raw"}' && line(a.body, 'V03').how === 'raw' && line(a.body, 'V01').how === 'studio', a);
  a = await press('sound', 'sound', { line: 'V03', how: 'studio', rev: a.body.rev });
  check('…and like the others again: it has no choice of its own any more', JSON.stringify(json('sound', 'voices/polish.json')) === '{"C01":"studio"}', a);
  put('sound', 'voices/polish.json', '{"C01": {"how": "studio", "voice": "warm-girl"}}');
  a = await press('sound', 'sound', { line: 'V03', how: 'raw', rev: a.body.rev });
  check('a character in another voice (#223) keeps it when an edit is chosen', a.status === 200 && line(a.body, 'V01').how === 'studio' && JSON.stringify(json('sound', 'voices/polish.json')) === '{"C01":{"how":"studio","voice":"warm-girl"},"V03":"raw"}', a);
  put('sound', 'voices/polish.json', '{"C01": "studio"}');
  for (const body of [{ line: 'V03', how: 'loud' }, { how: 'raw' }, { line: 'V09', how: 'raw' }, { line: 'V03', character: 'C01', how: 'raw' }]) check(`a choice that does not read is refused: ${JSON.stringify(body)}`, (await press('sound', 'sound', { ...body, rev: a.body.rev })).status === 400);
  check('…and so is one from an older page', (await press('sound', 'sound', { character: 'C01', how: 'raw', rev: 0 })).body.stale === true);
  check('nothing is built for it: no line is in the film', !rows('redone.jsonl').length);

  put('sound', 'audio/lines.json', [{ id: 'V01', character: 'C01', own: true, verified: true, takes: [{ recording: 'audio/own/V01-page-2.m4a', polish: { how: 'studio' } }] }]);
  put('sound', 'hold-build', '');
  v = await look('sound');
  check('in the film as chosen: nothing to do', line(v, 'V01').step === 'in' && line(v, 'V01').film === undefined, v);
  a = await press('sound', 'sound', { character: 'C01', how: 'clean', rev: v.rev });
  check('changed after it was sent: the page says that the film changes', line(a.body, 'V01').step === 'in' && line(a.body, 'V01').film === 'changing', a);
  await new Promise((done) => setTimeout(done, 300));
  a = await press('sound', 'sound', { character: 'C01', how: 'raw', rev: a.body.rev });      // while it is being built
  rmSync(path.join(films, 'sound/hold-build'));
  v = await until('the film', (x) => line(x, 'V01').film === undefined);
  check('…built behind it with the last choice, without the server\'s keys', json<{ takes: { polish: { how: string } }[] }[]>('sound', 'audio/lines.json')[0].takes[0].polish.how === 'raw' && rows<{ ids: string[]; keys: string[] }>('redone.jsonl').every((r) => r.ids.join() === 'V01' && !r.keys.length), rows('redone.jsonl'));
  put('sound', 'hold-build', '');
  const old: (string | undefined)[] = [];
  for (const how of ['clean', 'raw', 'clean', 'raw']) {
    const [, views] = await reading('sound', async () => { const b = await press('sound', 'sound', { character: 'C01', how, rev: (await look('sound')).rev }); await new Promise((done) => setTimeout(done, 30)); return b; });
    old.push(...views.map((x) => line(x, 'V01').film));
    rmSync(path.join(films, 'sound/hold-build'));
    v = await until('that one', (x) => line(x, 'V01').film === undefined);
    put('sound', 'hold-build', '');
  }
  rmSync(path.join(films, 'sound/hold-build'));
  check('…another tab that looks meanwhile: the film changes, and never only sounds as before', old.includes('changing') && !old.includes('old'), old);
  put('sound', 'no-build', '');
  a = await press('sound', 'sound', { line: 'V01', how: 'studio', rev: v.rev });
  v = await until('the failure', (x) => line(x, 'V01').film !== 'changing');
  check('…one that could not be built says that the film has the old sound', line(v, 'V01').film === 'old', v);
  rmSync(path.join(films, 'sound/no-build'));
  a = await press('sound', 'sound', { line: 'V01', how: 'studio', rev: v.rev });
  v = await until('the second try', (x) => line(x, 'V01').film === undefined);
  check('…and the same choice once more is another try', json<{ takes: { polish: { how: string } }[] }[]>('sound', 'audio/lines.json')[0].takes[0].polish.how === 'studio', v);
  put('sound', 'taken', '');
  a = await press('sound', 'sound', { line: 'V01', how: 'raw', rev: v.rev });
  await new Promise((done) => setTimeout(done, 300));
  a = await press('sound', 'take', { line: 'V03', file: await up('sound', m4a), rev: a.body.rev });
  check('another run writes the film\'s lines: the rebuild waits, and a new recording does not wait for it', line(a.body, 'V01').film === 'changing' && ready('V03')(await until('its sound', ready('V03'))), a);
  rmSync(path.join(films, 'sound/taken'));
  v = await until('the lines are free', (x) => line(x, 'V01').film === undefined);
  check('…and goes on when they are free', json<{ takes: { polish: { how: string } }[] }[]>('sound', 'audio/lines.json')[0].takes[0].polish.how === 'raw', v);
  put('sound', 'taken', '');
  process.env.HARNESS_RECORD_WAIT_MS = '1';
  a = await press('sound', 'sound', { line: 'V01', how: 'clean', rev: v.rev });
  v = await until('the end of the waiting', (x) => line(x, 'V01').film !== 'changing');
  check('…and gives up when they stay taken: the film has the old sound, with Try again', line(v, 'V01').film === 'old', v);
  delete process.env.HARNESS_RECORD_WAIT_MS;
  rmSync(path.join(films, 'sound/taken'));
  a = await press('sound', 'sound', { line: 'V01', how: 'studio', rev: v.rev });
  v = await until('studio again', (x) => line(x, 'V01').film === undefined);
  const built = rows('redone.jsonl').length;
  put('sound', 'voices/spec.py', `${SPEC}# changed\n`);
  a = await press('sound', 'sound', { character: 'C01', how: 'clean', rev: v.rev });
  a = await press('sound', 'sound', { line: 'V01', how: 'raw', rev: a.body.rev });
  await new Promise((done) => setTimeout(done, 300));
  v = await look('sound');
  check('the script changed since the list: the choice is kept, spec.py is not run, and the film waits', rows('redone.jsonl').length === built && line(v, 'V01').film === 'old' && v.sheet!.changed === true && line(v, 'V01').how === 'raw', v);

  put('sound', 'no-sound', '');
  a = await press('sound', 'take', { line: 'V03', file: await up('sound', webm), rev: v.rev });
  v = await until('no sound', (x) => line(x, 'V03').sound?.state !== 'preparing');
  check('a sound that can\'t be made holds nothing up', line(v, 'V03').sound?.state === 'failed' && line(v, 'V03').step === 'recorded' && line(v, 'V03').recording !== undefined, v);
  put('sound', 'voices/polish.json', '{"C01": "raw",}');
  v = await look('sound');
  a = await press('sound', 'sound', { character: 'C01', how: 'studio', rev: v.rev });
  check('a broken polish.json: said, and never written over', v.sheet!.unread === true && a.status === 409 && readFileSync(path.join(films, 'sound/voices/polish.json'), 'utf8') === '{"C01": "raw",}', a);

  console.log('\n== in another voice (#223)');
  const { GET: sendSample } = await import('../src/app/api/record/[slug]/sample/[id]/route');
  const sample = (slug: string, id: string) => scoped(() => sendSample(new Request('https://my-mac.example'), { params: Promise.resolve({ slug, id }) } as never));
  const heardOf = (slug: string) => readFileSync(path.join(films, slug, 'heard.jsonl'), 'utf8').trim().split('\n').map((l) => JSON.parse(l) as { how: string });
  const see = async (what: string, ok: (x: View) => boolean): Promise<View> => { for (let i = 0; i < 1000; i++) { const x = await look('girl'); if (ok(x)) return x; await new Promise((done) => setTimeout(done, 20)); } throw new Error(`never: ${what}`); };
  const box = path.join(root, 'tools/voicebox');
  const homeOf = path.join(root, 'harness/voice-box');
  mkdirSync(path.join(box, 'voices'), { recursive: true });
  mkdirSync(homeOf, { recursive: true });
  mkdirSync(path.join(box, 'chatterbox'), { recursive: true });
  writeFileSync(path.join(box, 'chatterbox/requirements.txt'), 'torch');
  writeFileSync(path.join(box, 'chatterbox/model.json'), JSON.stringify({ name: 'model', size: 5, sha256: 'abc' }));
  mkdirSync(path.join(homeOf, 'chatterbox'), { recursive: true });
  writeFileSync(path.join(homeOf, 'chatterbox/model'), 'model');
  writeFileSync(path.join(box, 'voices/voices.json'), JSON.stringify({ 'warm-girl': { name: 'Warm girl', file: 'warm-girl.wav' }, sly: { name: 'Sly', file: '../../../pick.py' } }));
  writeFileSync(path.join(box, 'voices/warm-girl.wav'), 'a warm girl');
  film('girl', '--own', 'C01');
  a = await press('girl', 'take', { line: 'V01', file: await up('girl', m4a), rev: 0 });
  check('without the voice box: no word of other voices, and none can be chosen', a.body.sheet!.voices === undefined && (await press('girl', 'whose', { character: 'C01', whose: 'warm-girl', rev: a.body.rev })).status === 409 && !existsSync(path.join(films, 'girl/voices/polish.json')), a);
  const installed = (model: string) => writeFileSync(path.join(homeOf, 'installed.json'), JSON.stringify({ converter: 'chatterbox', model, parts: createHash('sha256').update('torch').digest('hex') }));
  installed('an older one');
  v = await look('girl');
  check('one that is not whole: said before a choice fails, and none can be chosen', v.sheet!.boxless === 'broken' && v.sheet!.voices?.length === 2 && (await press('girl', 'whose', { character: 'C01', whose: 'warm-girl', rev: v.rev })).body.error?.includes('put right first') === true, v.sheet);
  installed('abc');
  writeFileSync(path.join(homeOf, 'speed.json'), JSON.stringify({ use: 'mps', devices: { mps: { load: 9, a_line: 2, a_second: 5 } }, listen: 3 }));
  v = await see('its own sound', (x) => line(x, 'V01').sound?.state === 'ready');
  check('with it: the voices, each with a sample', JSON.stringify(v.sheet!.voices?.map((x) => x.name)) === '["Warm girl","Sly"]' && (await (await sample('girl', 'warm-girl')).text()) === 'a warm girl', v.sheet);
  for (const [f, id] of [['girl', 'sly'], ['girl', '../voices.json'], ['nobody', 'warm-girl']]) check(`…and no other file: ${f}, ${id}`, (await sample(f, id)).status === 404);
  for (const whose of ['nobody', undefined, 'constructor']) check(`a voice there is not is refused: ${whose}`, (await press('girl', 'whose', { character: 'C01', whose, rev: v.rev })).status === 400);
  put('girl', 'hold-voice', '');
  a = await press('girl', 'whose', { character: 'C01', whose: 'warm-girl', rev: v.rev });
  check('chosen: kept where the studio\'s tools read it', a.status === 200 && a.body.sheet!.characters[0].as === 'warm-girl' && JSON.stringify(json('girl', 'voices/polish.json')) === '{"C01":{"voice":"warm-girl"}}', a);
  v = await see('her own voice first', (x) => line(x, 'V01').sound?.state === 'ready');
  let made = line(v, 'V01').sound as Extract<NonNullable<ReturnType<typeof line>['sound']>, { state: 'ready' }>;
  const own = made.after;
  check('…the owner\'s own voice is there meanwhile, with how long the other takes here, once for the character', made.making === true && JSON.stringify(v.sheet!.characters[0].making) === '{"lines":1,"about":21}', v.sheet);
  rmSync(path.join(films, 'girl/hold-voice'));
  v = await see('the other voice', (x) => { const s = line(x, 'V01').sound; return s?.state === 'ready' && !s.making; });
  made = line(v, 'V01').sound as typeof made;
  check('…then After has the other voice', made.after !== own && !made.voiceless && readFileSync(path.join(root, 'harness/voice-previews', made.after.split('/')[5], 'after.wav'), 'utf8') === 'after clean warm-girl', made);
  put('girl', 'no-voice', '');
  a = await press('girl', 'sound', { character: 'C01', how: 'studio', rev: v.rev });
  check('another edit: the voice stays', JSON.stringify(json('girl', 'voices/polish.json')) === '{"C01":{"how":"studio","voice":"warm-girl"}}', a);
  v = await see('no voice', (x) => { const s = line(x, 'V01').sound; return s?.state === 'ready' && !s.making; });
  check('…one that can\'t be made: the owner\'s own, and it is said', (line(v, 'V01').sound as typeof made).voiceless === true, v);
  rmSync(path.join(films, 'girl/no-voice'));
  a = await press('girl', 'again', { line: 'V01', rev: v.rev });
  check('…Try again changes no choice', a.status === 200 && a.body.rev === v.rev && (await press('girl', 'again', { line: 'V09', rev: v.rev })).status === 409, a);
  v = await see('another try', (x) => { const s = line(x, 'V01').sound; return s?.state === 'ready' && !s.making; });
  check('…Try again: made', !(line(v, 'V01').sound as typeof made).voiceless, v);
  const inIt = (polish: object, verified = true) => put('girl', 'audio/lines.json', [{ id: 'V01', own: true, verified, character: 'C01', takes: [{ recording: 'audio/own/V01-page-1.m4a', polish }] }]);
  inIt({ how: 'studio' });
  put('girl', 'comes-out', 'Who has my spool?');
  check('in the film in the owner\'s voice, and another was chosen: as it sounded before', line(await look('girl'), 'V01').film === 'old');
  a = await press('girl', 'sound', { line: 'V01', how: 'studio', rev: v.rev });
  v = await see('the film', (x) => line(x, 'V01').film !== 'changing');
  check('…built; other words came out: it is in, in the owner\'s own voice, and the page says what was heard', line(v, 'V01').step === 'in' && line(v, 'V01').film === 'own' && line(v, 'V01').came === 'Who has my spool?', v);
  rmSync(path.join(films, 'girl/comes-out'));
  a = await press('girl', 'again', { line: 'V01', rev: v.rev });
  v = await see('the second go', (x) => line(x, 'V01').film !== 'changing');
  check('…Try again says it once more: right', line(v, 'V01').step === 'in' && line(v, 'V01').film === undefined && json<{ takes: { polish: { said_as: string } }[] }[]>('girl', 'audio/lines.json')[0].takes[0].polish.said_as === 'warm-girl', v);

  put('girl', 'audio/lines.json', [{ id: 'V01', own: true, verified: false, character: 'C01', takes: [{ recording: 'audio/own/V01-page-1.m4a', polish: { how: 'clean', said_as: 'warm-girl', not_built: { how: 'studio', why: 'it stopped', verified: true } } }] }]);
  v = await see('the end of that job', (x) => line(x, 'V01').film !== 'changing');      // it wrote the line a moment before it ended
  check('in its voice, and the new edit could not be built: in the film with the one before, and no word that the new one is', line(v, 'V01').step === 'in' && line(v, 'V01').how === 'studio' && line(v, 'V01').film === 'kept' && line(v, 'V01').came === undefined, v);
  const asBuilt = (polish: object) => put('girl', 'audio/lines.json', [{ id: 'V01', own: true, verified: false, character: 'C01', takes: [{ recording: 'audio/own/V01-page-1.m4a', polish: { said_as: 'warm-girl', ...polish } }] }]);
  asBuilt({ how: 'clean', not_built: { how: 'studio', other_words: 'Who has my spool?' } });
  v = await look('girl');
  check('…or came out with other words: the same, with what was heard', line(v, 'V01').film === 'kept' && line(v, 'V01').came === 'Who has my spool?', v);
  asBuilt({ how: 'studio', unheard: true });
  v = await look('girl');
  check('…a line nobody could check: said', line(v, 'V01').step === 'in' && line(v, 'V01').film === undefined && line(v, 'V01').unheard === true, v);
  asBuilt({ how: 'clean', said_as: 'easy-man', not_built: { how: 'studio' } });
  check('…in another voice than the one chosen now: only as it sounded before', line(await look('girl'), 'V01').film === 'old');

  // several lines, and what waits for them
  a = await press('girl', 'take', { line: 'V03', file: await up('girl', m4a), rev: v.rev });
  await see('both in it', (x) => ['V01', 'V03'].every((id) => { const s = line(x, id).sound; return s?.state === 'ready' && !s.making; }));
  put('girl', 'audio/lines.json', ['V01', 'V03'].map((id) => ({ id, own: true, verified: true, character: 'C01', takes: [{ recording: `audio/own/${id}-page-1.m4a`, polish: { how: 'studio', said_as: 'warm-girl' } }] })));
  const redone = () => readFileSync(path.join(films, 'girl/redone.jsonl'), 'utf8').trim().split('\n').map((l) => JSON.parse(l) as { ids: string[]; read: boolean });
  let before2 = redone().length;
  put('girl', 'hold-voice', '');
  put('girl', 'hold-check', '');
  v = await look('girl');
  a = await press('girl', 'sound', { character: 'C01', how: 'raw', rev: v.rev });
  v = await see('own first', (x) => ['V01', 'V03'].every((id) => { const s = line(x, id).sound; return s?.state === 'ready' && s.making; }));
  check('two lines to be made: counted together', v.sheet!.characters[0].making?.lines === 2 && v.sheet!.characters[0].making.about === 42, v.sheet!.characters);
  for (let i = 0; i < 200 && !heardOf('girl').some((h) => h.how === 'raw warm-girl'); i++) await new Promise((done) => setTimeout(done, 20));      // the first of them is being said
  const asked = heardOf('girl').length;
  a = await press('girl', 'whose', { character: 'C01', whose: 'own', rev: v.rev });
  v = await see('the owner\'s own again', (x) => ['V01', 'V03'].every((id) => { const s = line(x, id).sound; return line(x, id).film === undefined && s?.state === 'ready' && !s.making; }));
  check('another voice is chosen: the one being made is stopped, and no more is made of it', existsSync(path.join(films, 'girl/hold-voice')) && heardOf('girl').slice(asked).every((h) => !h.how.includes('warm-girl')) && v.sheet!.characters[0].making === undefined, heardOf('girl').slice(asked));
  check('…lines in the owner\'s own voice are built together, with a table read', JSON.stringify(redone().at(-1)) === '{"ids":["V01","V03"],"read":true,"keys":[]}', redone().slice(before2));
  rmSync(path.join(films, 'girl/hold-voice'));
  before2 = redone().length;
  put('girl', 'no-voice', '');
  a = await press('girl', 'whose', { character: 'C01', whose: 'warm-girl', rev: v.rev });
  v = await see('the film', (x) => ['V01', 'V03'].every((id) => line(x, id).film !== 'changing' && line(x, id).film !== 'old'));
  check('in another voice: one line a job, a table read only after the last', JSON.stringify(redone().slice(before2).map((r) => [r.ids.join(), r.read])) === '[["V01",false],["V03",true]]', redone().slice(before2));
  check('…that can\'t be made: in the film in the owner\'s own voice, and shown so', ['V01', 'V03'].every((id) => line(v, id).step === 'in' && line(v, id).film === 'own' && line(v, id).came === undefined), v);
  const both = (id: string) => (line(v, id).sound as typeof made).voiceless === true;
  v = await see('nothing to hear in it either', (x) => ['V01', 'V03'].every((id) => { const s = line(x, id).sound; return s?.state === 'ready' && !s.making; }));
  check('…nor to hear on the page', both('V01') && both('V03'), v);
  rmSync(path.join(films, 'girl/no-voice'));
  before2 = redone().length;
  a = await press('girl', 'again', { line: 'V03', rev: v.rev });
  a = await press('girl', 'again', { line: 'V01', rev: a.body.rev });
  v = await see('both again', (x) => ['V01', 'V03'].every((id) => line(x, id).film === undefined));
  check('…Try again at one, and at another while that is built: both have their go', redone().slice(before2).flatMap((r) => r.ids).sort().join() === 'V01,V03', redone().slice(before2));
  v = await see('to hear, too', (x) => ['V01', 'V03'].every((id) => { const s = line(x, id).sound; return s?.state === 'ready' && !s.making; }));
  check('…and one press puts both right, the film and what After plays', !both('V01') && !both('V03'), v);
  put('girl', 'hold-voice', '');
  a = await press('girl', 'sound', { character: 'C01', how: 'clean', rev: v.rev });
  const inTheFilm = readFileSync(path.join(films, 'girl/audio/lines.json'), 'utf8');
  put('girl', 'audio/lines.json', []);
  const saying = heardOf('girl').length;
  a = await press('girl', 'sound', { character: 'C01', how: 'studio', rev: a.body.rev });
  a = await press('girl', 'whose', { character: 'C01', whose: 'sly', rev: a.body.rev });
  for (let i = 0; i < 300 && !heardOf('girl').slice(saying).some((h) => h.how === 'studio sly'); i++) await new Promise((done) => setTimeout(done, 20));
  const [away, back] = [press('girl', 'whose', { character: 'C01', whose: 'own', rev: a.body.rev }), press('girl', 'whose', { character: 'C01', whose: 'sly', rev: a.body.rev + 1 })];
  check('away and back, at once', (await away).status === 200 && (await back).status === 200);
  rmSync(path.join(films, 'girl/hold-voice'));
  v = await see('the voice after all', (x) => ['V01', 'V03'].every((id) => { const s = line(x, id).sound; return s?.state === 'ready' && !s.making; }));
  check('…the job that was stopped is no failure: the voice is made', !both('V01') && !both('V03'), v);
  put('girl', 'audio/lines.json', inTheFilm);
  rmSync(path.join(films, 'girl/hold-check'));
  rmSync(path.join(homeOf, 'installed.json'));
  v = await look('girl');
  check('the voice box is gone: said, and the owner\'s own voice can still be chosen', v.sheet!.boxless === 'none' && v.sheet!.voices?.length === 2, v);
  a = await press('girl', 'whose', { character: 'C01', whose: 'own', rev: v.rev });
  v = await see('back', (x) => line(x, 'V01').film === undefined);
  check('…and the film goes back to it', !JSON.stringify(json('girl', 'voices/polish.json')).includes('warm-girl') && !v.sheet!.voices && json<{ takes: { polish: object }[] }[]>('girl', 'audio/lines.json')[0].takes[0].polish.hasOwnProperty('said_as') === false, v);

  // ---- the app updated while it runs, and what nobody foresaw
  const { shared } = await import('../src/server/record/shared');
  const G = globalThis as unknown as Record<string, unknown>;
  type Kept = { files: Set<string>; jobs: Map<string, number>; busy: boolean };
  const none = (): Kept => ({ files: new Set(), jobs: new Map(), busy: false });
  const running = shared('__hhTest', 1, none());
  running.files.add('a'); running.jobs.set('film', 3); running.busy = true;
  const next = shared('__hhTest', 1, none());
  check('the same shape: the very same state, with all that runs in it', next === running && next.files.has('a') && next.jobs.get('film') === 3 && next.busy);
  for (const [what, old] of [['a set where parts are now', new Set()], ['a part missing', { files: new Set(), busy: false }], ['a part of another kind', { ...none(), files: new Map() }], ['nothing in it', null], ['a number', 7]] as [string, unknown][]) {
    G.__hhTest = old;
    const got = shared('__hhTest', 1, none());
    check(`an older shape, ${what}: it starts fresh, and everybody after has the same`, got !== old && got.files instanceof Set && got.jobs instanceof Map && shared('__hhTest', 1, none()) === got);
  }
  G.__hhTest = running;
  check('another version: fresh, and the one before is left as it is', shared('__hhTest', 2, none()).files.size === 0 && G.__hhTest === running && running.files.has('a'));

  film('odd', '--own', 'C01');
  const { now: state } = await import('../src/server/record/state');
  while (state.telling.size) await new Promise((done) => setTimeout(done, 20));      // the last look's own work behind its answer
  const { unheard } = state;
  Object.assign(state, { unheard: undefined });
  const { BROKE, PRESS_BROKE } = await import('../src/lib/broke');
  const lost = await scoped(() => GET(new Request('https://my-mac.example'), { params: Promise.resolve({ slug: 'odd' }) } as never));
  check('an error nobody foresaw: what to do, and not the error', lost.status === 500 && ((await lost.json()) as { error: string }).error === BROKE);
  a = await press('odd', 'voice', { character: 'C01', voice: 'ai', rev: 0 });
  check('…at a press, too: to try again, since a reload can lose a recording', a.status === 500 && a.body.error === PRESS_BROKE && !/reload/.test(PRESS_BROKE), a);
  Object.assign(state, { unheard });

  const { inQueue, RANK } = await import('../src/server/record/queue');
  const order: string[] = [];
  let begin = () => {};
  const held = new Promise<void>((done) => { begin = done; });
  const all = [['first', RANK.rest], ['a voice', RANK.voice], ['check', RANK.rest], ['sound', RANK.sound], ['newest', RANK.newest], ['sound 2', RANK.sound]].map(([name, rank], i) => new Promise<void>((done) => inQueue(async () => { if (!i) await held; order.push(name as string); done(); }, rank as number)));
  begin();
  await Promise.all(all);
  check('the queue: a new recording\'s sound first, then other sounds, then the rest, and voices last, each in turn', order.join() === 'first,newest,sound,sound 2,check,a voice', order);

  // a talk's part is being written down, which takes minutes: the page says so
  film('waits', '--own', 'C01');
  check('nothing of a talk in the way: nothing said', (await look('waits')).sheet!.talk === undefined);
  let written = () => {};
  const talk = new Promise<void>((done) => { written = done; });
  inQueue(() => talk, RANK.talk);
  const file_ = await up('waits', m4a);
  a = await scoped(() => POST(new Request('https://my-mac.example/api/record/waits/take', { method: 'POST', body: JSON.stringify({ line: 'V01', file: file_, rev: 0 }), headers: PAGE }), { params: Promise.resolve({ slug: 'waits', act: 'take' }) } as never)).then(async (r) => ({ status: r.status, body: (await r.json()) as Answer['body'] }));
  check('a recording that waits for a talk: listening, and why it takes longer', a.status === 200 && steps(a.body).V01 === 'listening' && a.body.sheet!.talk === true, a);
  written();
  v = await heard('waits');
  check('…and then it is its turn', steps(v).V01 !== 'listening' && v.sheet!.talk === undefined, v);

  // ---- what a line sounds like, and the scene's clip (#222)
  const { soundOfLine, turnAfter } = await import('../src/components/record/heard');
  film('listen', '--own', 'C01');
  put('listen', 'no-sound', '');
  v = await look('listen');
  check('nothing recorded and no clip: no line has a sound', v.sheet!.scenes[0].clip === undefined && v.sheet!.scenes[0].lines.every((l) => soundOfLine(l, false, undefined) === undefined && soundOfLine(l, true, undefined) === undefined), v);
  put('listen', 'audio/lines/V02-agnes.wav', 'x');
  put('listen', 'audio/lines/V03-jimmy.wav', 'x');
  const built2 = (more: Record<string, object>) => put('listen', 'audio/lines.json', [{ id: 'V02', character: 'C02', text: 'Not (beat) me.', seconds: 1.2, speech_start: 0.1, speech_end: 0.9, file: 'audio/lines/V02-agnes.wav', ...more.V02 }, { id: 'V03', character: 'C01', text: 'Then who?', seconds: 1, file: 'audio/lines/V03-jimmy.wav', ...more.V03 }]);
  const heardAs = (x: View, id: string) => soundOfLine(line(x, id), !!x.sheet!.characters.find((c) => c.id === line(x, id).character)?.own, undefined);
  /** The file an address of the media route names. */
  const fileOf = (address?: string) => new URL(address ?? '', 'http://x').searchParams.get('p');
  built2({});
  v = await look('listen');
  const first = heardAs(v, 'V02')!;
  check('an AI line in the film: its file, with the silence round its words', fileOf(first.path) === 'assets/films/listen/audio/lines/V02-agnes.wav' && JSON.stringify({ ...first, path: '' }) === JSON.stringify({ path: '', seconds: 1.2, lead: 0.1, tail: Math.max(0, 1.2 - 0.9) }), line(v, 'V02'));
  check('…the same address while the file is the same', heardAs(await look('listen'), 'V02')?.path === first.path);
  put('listen', 'audio/lines/V02-agnes.wav', 'made again');
  const again = heardAs(await look('listen'), 'V02')!.path;
  check('…made again under its name: another address, so that no browser plays the one it kept', again !== first.path && fileOf(again) === fileOf(first.path), again);
  const { GET: media } = await import('../src/app/api/media/route');
  check('…which the media route answers with the file of now', (await (await scoped(() => media(new Request(`https://my-mac.example${again}`)))).text()) === 'made again');
  check('…the owner\'s character in the AI voice from before: not theirs, so no sound', heardAs(v, 'V03') === undefined, line(v, 'V03'));
  for (const [what, more] of [['other words than the script has now', { V02: { text: 'Not you.' } }], ['a file that is gone', { V02: { file: 'audio/lines/none.wav' } }], ['a file out of the film', { V02: { file: '../../../../etc/passwd.wav' } }], ['a path of its own', { V02: { file: '/etc/passwd.wav' } }]] as [string, Record<string, object>][]) {
    built2(more);
    check(`…no sound: ${what}`, heardAs(await look('listen'), 'V02') === undefined);
  }
  built2({ V02: { file: 'lines/V02-agnes.wav' }, V03: { own: true, verified: true, takes: [{ recording: 'audio/own/kitchen.m4a' }] } });
  v = await look('listen');
  check('a path from audio/ on, as older films have it; and a line of the owner\'s that came through the chat', !!fileOf(heardAs(v, 'V02')?.path)?.endsWith('/audio/lines/V02-agnes.wav') && !!fileOf(heardAs(v, 'V03')?.path)?.endsWith('/V03-jimmy.wav'), v);
  a = await press('listen', 'take', { line: 'V03', file: await up('listen', m4a), rev: v.rev });
  v = await heard('listen');
  check('recorded on the page: the newest recording, not the film\'s', heardAs(v, 'V03')?.path.endsWith('/audio/own/V03-page-1.m4a') === true, line(v, 'V03'));
  a = await press('listen', 'voice', { character: 'C01', voice: 'ai', rev: v.rev });
  put('listen', 'audio/lines.json', []);
  v = await look('listen');
  check('the character goes to an AI voice that is not there yet: the owner\'s recording is still the cue', heardAs(v, 'V03')?.path.endsWith('/audio/own/V03-page-1.m4a') === true && !v.sheet!.characters[0].own, line(v, 'V03'));
  for (const f of ['S1-look-2.mp4', 'S1-look-10.mp4', 'S1-look-9.mp4', 'S1-look-numbers.json', 'S1-look-11.json', 'S10-look-12.mp4']) put('listen', `blender/S1/${f}`, 'x');
  check('the clip: the newest quick look, by its number', (await look('listen')).sheet!.scenes[0].clip === 'assets/films/listen/blender/S1/S1-look-10.mp4');
  const at = (id: string, gap: number, spoken?: object) => ({ id, gap, spoken }) as unknown as Parameters<typeof turnAfter>[0]['lines'][number];
  const cue = (lead?: number, tail?: number) => ({ path: 'x', seconds: 1, ...(lead !== undefined ? { lead, tail } : {}) });
  type Turn = NonNullable<ReturnType<typeof turnAfter>>;
  const turnsOf = (lines: ReturnType<typeof at>[], got: Turn[] = []): Turn[] => { const t = turnAfter({ lines }, (l) => l.spoken, got.at(-1)); return t ? turnsOf(lines, [...got, t]) : got; };
  check('a scene played through: in order, without the lines that have no sound, from word to word as the script wants it', JSON.stringify(turnsOf([at('V01', 9, cue()), at('V02', 0.5, cue()), at('V03', 0.5), at('V04', 2, cue(0.2, 0.3)), at('V05', -0.2, cue()), at('V06', 1, cue())]).map((t) => [t.line, t.wait])) === JSON.stringify([['V01', 0], ['V02', 0.05], ['V04', 1.45], ['V05', 0], ['V06', 0.55]]));

  // ---- lines the owner said in a talk already (#253): there without a press, and never in the place of a recording of theirs
  const spoons = path.join(root, 'assets', 'talks', '2026-12-29-k7qd');
  mkdirSync(path.join(spoons, 'recordings'), { recursive: true });
  writeFileSync(path.join(spoons, 'talk.json'), JSON.stringify({ version: 1, title: 'Spoons', ask: [], language: 'en', made: '2026-12-29T08:00:00.000Z' }));
  writeFileSync(path.join(spoons, 'page.json'), JSON.stringify({ version: 1, rev: 1, parts: [{ part: 'P01', counts: 'P01-1', recordings: [{ id: 'P01-1', file: 'recordings/P01-1.m4a', seconds: 20, language: 'en' }] }] }));
  const words = 'So. Who has my spoon? I asked. Then who? And who has my big spoon?'.split(' ');
  writeFileSync(path.join(spoons, 'recordings', 'P01-1.stt.json'), JSON.stringify({ language: 'en', words: words.map((text, i) => ({ text, start: i, end: i + 0.5, type: 'word', probability: 0.9 })), rests: words.map((_, i) => [i + 0.5, i + 1]) }));
  const cuts = (slug: string) => (existsSync(path.join(films, slug, 'cut.jsonl')) ? readFileSync(path.join(films, slug, 'cut.jsonl'), 'utf8').trim().split('\n').map((l) => JSON.parse(l) as { line: string; keys: string[] }) : []);
  const settled = async (slug: string): Promise<View> => { let x = await look(slug); for (let i = 0; i < 1500 && x.sheet!.scenes.some((s) => s.lines.some((l) => l.coming)); i++) { await new Promise((done) => setTimeout(done, 20)); x = await look(slug); } return x; };
  const rest = () => new Promise<void>((done) => inQueue(async () => done(), RANK.voice - 1));
  const TALK = ['--own', 'C01', '--talk', '2026-12-29-k7qd'];
  const { toSend } = await import('../src/components/record/SendBar');

  film('told', ...TALK);
  put('told', 'hold-cut', '');
  v = await look('told');
  check('a line that is in the talk: said, and to come, with nothing to press', line(v, 'V01').coming === true && line(v, 'V01').step === 'todo' && line(v, 'V03').coming === true && !line(v, 'V02').coming, v.sheet!.scenes[0].lines);
  const bar = toSend(v.sheet!, (c) => c === 'C01');
  check('…and the bar has them as on their way, not as missing', JSON.stringify([bar.coming, bar.missing]) === JSON.stringify([['Scene 1, lines 1 and 3'], []]), bar);
  for (let i = 0; i < 500 && !cuts('told').length; i++) await new Promise((done) => setTimeout(done, 20));
  a = await press('told', 'voice', { character: 'C01', voice: 'own', rev: 0 });
  check('…the page\'s presses work on meanwhile', a.status === 200 && a.body.rev === 1, a);
  rmSync(path.join(films, 'told/hold-cut'));
  v = await settled('told');
  check('…then both are there, from the talk, and no page is out of date by it', v.rev === 1 && steps(v).V01 === 'right' && steps(v).V03 === 'right' && line(v, 'V01').from === 'talk' && line(v, 'V01').recording?.path === 'assets/films/told/audio/own/V01-talk-1.wav', v.sheet!.scenes[0].lines);
  await Promise.all([look('told'), look('told')]);
  await rest();
  check('…each was cut once, one after the other, without the server\'s keys', JSON.stringify(cuts('told')) === JSON.stringify([{ line: 'V01', keys: [] }, { line: 'V03', keys: [] }]) && !existsSync(path.join(films, 'told/checked.jsonl')), cuts('told'));
  a = await press('told', 'take', { line: 'V03', file: await up('told', m4a), rev: 1 });
  check('recorded again: the owner\'s own counts', line(a.body, 'V03').from === undefined && line(a.body, 'V03').recording!.path.endsWith('/V03-page-1.m4a'), line(a.body, 'V03'));
  make('told');
  v = await settled('told');
  await rest();
  check('…also after another list, which knows of the talk still', line(v, 'V03').recording!.path.endsWith('/V03-page-1.m4a') && line(v, 'V01').from === 'talk' && cuts('told').length === 2, v.sheet!.scenes[0].lines);
  a = await press('told', 'send', { rev: v.rev });
  check('Send takes both along', a.status === 202 && JSON.stringify(json<{ lines: { recording: string }[] }>('told', 'voices/record/submitted-1.json').lines.map((l) => l.recording)) === JSON.stringify(['audio/own/V01-talk-1.wav', 'audio/own/V03-page-1.m4a']), a);
  await filed('told');
  const change = (slug: string, from: string, to: string) => { for (const [f, of] of [['script.md', SCRIPT], ['voices/spec.py', SPEC]]) put(slug, f, of.replace(from, to)); };
  change('told', 'Who has my spoon?', 'And who has my big spoon?');
  v = await look('told');
  await rest();
  check('an older list than the script: nothing is cut by it', !line(v, 'V01').coming && cuts('told').length === 2);
  make('told');
  v = await settled('told');
  check('other words, which are in the talk too: cut anew in the place of the cut before', line(v, 'V01').recording!.path.endsWith('/V01-talk-2.wav') && steps(v).V01 === 'right', line(v, 'V01'));
  change('told', 'Then who?', 'I asked. Then who?');
  make('told');
  v = await settled('told');
  await rest();
  check('…but never in the place of what the owner recorded, whatever it says', steps(v).V03 === 'todo' && line(v, 'V03').was === 'Then who?' && cuts('told').filter((c) => c.line === 'V03').length === 1, line(v, 'V03'));
  change('told', 'Who has my spoon?', 'Who took my spoon?');
  make('told');
  v = await settled('told');
  check('one word changed: not from the talk, and to record', steps(v).V01 === 'todo' && !line(v, 'V01').coming, line(v, 'V01'));

  const cutBefore = cuts('told').length;
  change('told', 'Who has my spoon?', 'Who has my big spoon?');
  make('told');
  v = await settled('told');
  await rest();
  check('in the middle of a sentence there: to record, with that place to hear', steps(v).V01 === 'todo' && line(v, 'V01').notTaken?.why === 'runs on' && line(v, 'V01').notTaken!.hear?.path === '/api/talks/2026-12-29-k7qd/sound/P01-1#t=10,14.5' && line(v, 'V01').notTaken!.hear!.seconds === 4.5 && !line(v, 'V01').coming && line(v, 'V01').was === undefined && !line(v, 'V01').recording && cuts('told').length === cutBefore, line(v, 'V01'));
  a = await press('told', 'take', { line: 'V01', file: await up('told', m4a), rev: v.rev });
  check('…and once it is recorded, nothing more of that', line(a.body, 'V01').step === 'recorded' && line(a.body, 'V01').notTaken === undefined, line(a.body, 'V01'));

  film('told-2', ...TALK);
  put('told-2', 'hold-cut', '');
  await look('told-2');
  for (let i = 0; i < 500 && !cuts('told-2').length; i++) await new Promise((done) => setTimeout(done, 20));
  const mineFirst = await up('told-2', m4a);
  const taking = scoped(() => POST(new Request('https://my-mac.example/api/record/told-2/take', { method: 'POST', body: JSON.stringify({ line: 'V01', file: mineFirst, rev: 0 }), headers: PAGE }), { params: Promise.resolve({ slug: 'told-2', act: 'take' }) } as never));
  check('recorded while the cut is being made…', (await taking).status === 200);
  rmSync(path.join(films, 'told-2/hold-cut'));
  await settled('told-2');
  v = await heard('told-2');
  check('…the recording stays', line(v, 'V01').recording!.path.endsWith('/V01-page-1.m4a') && line(v, 'V01').from === undefined && line(v, 'V03').from === 'talk', v.sheet!.scenes[0].lines);

  // it does not come out: tried again at a later look, three times; the tool's reason, when it has one, at once
  const quietly2 = async (slug: string, times = 1): Promise<string[]> => { const say = console.warn; const said: string[] = []; console.warn = (x: string) => { said.push(x); }; try { for (let i = 0; i < times; i++) { await settled(slug); await rest(); } } finally { console.warn = say; } return said; };
  for (const [how, why] of [['gone', 'gone'], ['unwritten', 'unwritten']] as const) {
    film(how, ...TALK); put(how, how, '');
    const said = await quietly2(how, 3);
    v = await look(how);
    check(`${how}: to record, tried once, why is said, and no word of it in the log`, steps(v).V01 === 'todo' && !line(v, 'V01').coming && line(v, 'V01').notTaken?.why === why && !!line(v, 'V01').notTaken!.hear === (how !== 'gone') && cuts(how).length === 2 && said.length === 2 && !said.join().includes('spoon'), [v.sheet!.scenes[0].lines, said]);
  }
  film('no-cut', ...TALK); put('no-cut', 'no-cut', '');
  await quietly2('no-cut', 3);
  v = await look('no-cut');
  check('it did not work: not tried again at once, and nothing said as yet', steps(v).V01 === 'todo' && !line(v, 'V01').coming && !line(v, 'V01').notTaken && cuts('no-cut').length === 2, line(v, 'V01'));
  process.env.HARNESS_TALK_AGAIN_MS = '1';
  await quietly2('no-cut', 6);
  v = await look('no-cut');
  check('…at later looks, three times in all; then why', line(v, 'V01').notTaken?.why === 'failed' && cuts('no-cut').filter((c) => c.line === 'V01').length === 3 && !line(v, 'V01').coming, [cuts('no-cut'), line(v, 'V01')]);
  delete process.env.HARNESS_TALK_AGAIN_MS;

  // the owner's recording comes through the chat: before there is a cut, and after it
  const kitchen = (slug: string, text = 'Who has my spoon?') => put(slug, 'audio/lines.json', [{ id: 'V01', character: 'C01', own: true, verified: true, text, file: 'audio/lines/V01.wav', seconds: 1, takes: [{ recording: 'audio/own/kitchen.m4a' }] }]);
  film('chat', ...TALK);
  kitchen('chat');
  v = await settled('chat');
  await rest();
  check('a line whose recording came through the chat: left as it is, and in the film', steps(v).V01 === 'in' && !line(v, 'V01').from && cuts('chat').map((c) => c.line).join() === 'V03', [v.sheet!.scenes[0].lines, cuts('chat')]);
  film('later', ...TALK);
  v = await settled('later');
  check('the cut is there first…', line(v, 'V01').from === 'talk' && steps(v).V01 === 'right');
  kitchen('later');
  v = await look('later');
  check('…then the owner records it in the chat, which is in the film now: that counts', steps(v).V01 === 'in' && !line(v, 'V01').from && !line(v, 'V01').recording, line(v, 'V01'));
  a = await press('later', 'send', { rev: v.rev });
  check('…and Send does not send the cut', a.status === 202 && JSON.stringify(json<{ lines: { recording: string }[] }>('later', 'voices/record/submitted-1.json').lines.map((l) => l.recording)) === JSON.stringify(['audio/own/V03-talk-1.wav']), a);
  await filed('later');
  v = await look('later');
  check('…nor is it cut anew', steps(v).V01 === 'in' && cuts('later').length === 2, [steps(v), cuts('later')]);
  put('later', 'script.md', SCRIPT.replace('Who has my spoon?', 'I asked.')); put('later', 'voices/spec.py', SPEC.replace('Who has my spoon?', 'I asked.')); make('later');
  v = await settled('later');
  check('…other words than the owner\'s recording has: to record, and still not from the talk', steps(v).V01 === 'todo' && cuts('later').length === 2, line(v, 'V01'));

  // a part is left out, or recorded again, after the cut
  const talkPage = (change: object, counts = 'P01-1') => writeFileSync(path.join(spoons, 'page.json'), JSON.stringify({ version: 1, rev: 2, parts: [{ part: 'P01', counts, recordings: ['P01-1', 'P01-2'].map((id) => ({ id, file: `recordings/${id}.m4a`, seconds: 20, language: 'en' })), ...change }] }));
  for (const slug of ['out', 'anew', 'lost']) { film(slug, ...TALK); await settled(slug); }
  a = await press('out', 'take', { line: 'V03', file: await up('out', m4a), rev: 0 });
  await heard('out');
  talkPage({ out: true });
  make('out');
  v = await look('out');
  check('the part is left out: its cut is not the line\'s any more, and what the owner recorded is', steps(v).V01 === 'todo' && !line(v, 'V01').recording && !line(v, 'V01').coming && line(v, 'V03').recording!.path.endsWith('/V03-page-1.m4a'), v.sheet!.scenes[0].lines);
  copyFileSync(path.join(spoons, 'recordings', 'P01-1.stt.json'), path.join(spoons, 'recordings', 'P01-2.stt.json'));
  talkPage({}, 'P01-2');
  make('anew');
  v = await settled('anew');
  check('the part is recorded again: the line comes out of the new one', line(v, 'V01').recording!.path.endsWith('/V01-talk-2.wav') && steps(v).V01 === 'right', line(v, 'V01'));
  renameSync(spoons, `${spoons}-away`);
  make('lost');
  v = await settled('lost');
  check('the talk is gone altogether: nothing changes', line(v, 'V01').from === 'talk' && line(v, 'V01').recording!.path.endsWith('/V01-talk-1.wav') && steps(v).V03 === 'right', v.sheet!.scenes[0].lines);
  renameSync(`${spoons}-away`, spoons);
  talkPage({});
  film('spelt', ...TALK);
  v = await settled('spelt');
  await press('spelt', 'send', { rev: v.rev });
  await filed('spelt');
  put('spelt', 'voices/spec.py', `${SPEC}EQUIV = {'spoon': 'ladle'}\n`);
  make('spelt');
  v = await settled('spelt');
  await rest();
  check('another spelling to go by, and the same words: in the film as it is', steps(v).V01 === 'in' && cuts('spelt').length === 2, [steps(v), cuts('spelt')]);
  film('machine', '--own', 'C01', '--talk', '2026-12-29-k7qd');
  await press('machine', 'voice', { character: 'C01', voice: 'ai', rev: 0 });
  await settled('machine');
  check('an AI voice for them: nothing is taken from the talk', cuts('machine').length === 0);

  // ---- a director's film
  film('reel', '--own', 'C01', '--goes-on', 'director');
  const quiet = messages().length;
  a = await press('reel', 'take', { line: 'V01', file: await up('reel', m4a), rev: 0 });
  await press('reel', 'send', { rev: a.body.rev });
  await filed('reel', false);
  check('a director\'s film: Alma hears nothing', messages().length === quiet && json<{ goes_on: string }>('reel', 'voices/record/submitted-1.json').goes_on === 'director');
  put('reel', 'say.json', { V03: 'failed' });
  a = await press('reel', 'take', { line: 'V03', file: await up('reel', m4a), rev: (await look('reel')).rev });
  await press('reel', 'send', { rev: a.body.rev });
  await filed('reel');
  check('…but of what has to be mended on the Mac', messages().length === quiet + 1 && messages().at(-1)!.includes('Only that is yours: the director goes on'), messages().at(-1));

  put('reel', 'voices/record/page.json', '{"version": 1');
  a = await press('reel', 'send', { rev: 0 });
  const safe = await up('reel', m4a);
  const refusedTake = await press('reel', 'take', { line: 'V01', file: safe, rev: 0 });
  check('…a recording that comes then is not taken for a bad one, and its upload stays', refusedTake.status === 422 && !refusedTake.body.sound && existsSync(uploadPath('reel', safe)!), refusedTake);
  check('a broken page.json: said, and never written over', a.status === 422 && a.body.error?.includes('is safe on your Mac') === true && readFileSync(path.join(films, 'reel/voices/record/page.json'), 'utf8') === '{"version": 1', a);
  await new Promise<void>((done) => inQueue(async () => done(), RANK.voice - 1));      // what still works behind an answer, before its folder goes
  console.log(`\n${checks} checks passed`);
}

main().then(() => { rmSync(root, { recursive: true, force: true }); process.exit(0); }, (e: unknown) => { console.error(e); try { rmSync(root, { recursive: true, force: true }); } catch { /* a tool of it still writes there */ } process.exit(1); });
