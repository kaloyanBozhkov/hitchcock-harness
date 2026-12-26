"""The judge's test clips made (#155 J4), with one command and for nothing: every clip of clips.py rendered as a take is (its dialogue track and mouth cues, the
1080p beauty render, the clip with its sound, its numbers). No clip is kept in the repo.
    .venv/bin/python tools/blender/fixtures/judge/make.py --films <folder> [--only S1,S2] [--draft]
    .venv/bin/python tools/blender/fixtures/judge/make.py --films <folder> --owner <folder>     the owner's twelve, shuffled, as clip-01.mp4 on
The folder holds the two test films, cute and blocky: what the clips are made of and the repo doesn't have, two characters each with their cast list, the
recorded lines, the two backgrounds (README). Each clip lands as take 1 of its scene, as judge_pack.py, take_check.py and judge_report.py look for it. A clip that is
there already is left, unless --only names it or it is a draft and this run isn't. --draft: at 480p, to look at while a clip is worked on.
From a sandbox each render is a job of its own on the Mac's runner, so that another's can go between."""
import argparse, json, os, random, shutil, subprocess, sys
HERE = os.path.dirname(os.path.abspath(__file__)); TOOLS = os.path.dirname(os.path.dirname(HERE))
sys.dont_write_bytecode = True; sys.path[:0] = [HERE, TOOLS]
import take  # noqa: E402  (it puts the folders of the next one on the path)
import filehash
import clips as table
SCENE = os.path.join(HERE, 'scene.py'); MARK = 'made for the judge\'s test clips'      # in a test film's brief.md: takes are written over in no other film
OWNER = ('S2', 'S7', 'S10', 'S15', 'S21', 'S5', 'S17', 'S22', 'S3', 'S9', 'S12', 'S16')      # five good ones, three with a small thing, four bad ones; two of them with two characters, one blocky


def late(F, G, by):
    """a clip's mouth cues by that many seconds too late, before the scene is rendered: the mouth follows them, as it would if they were made wrong"""
    d = take.out_dir(F, G)
    for p in [os.path.join(d, x) for x in os.listdir(d) if x.startswith(f'{G}-mouth-')]:
        C = take.load(p); end = C['duration']; at = lambda t: round(min(end, t + by), 3)
        cues = [dict(c, start=at(c['start']) if i else 0.0, end=at(c['end'])) for i, c in enumerate(C['cues'])]; cues = [c for c in cues if c['end'] > c['start']]; cues[-1]['end'] = end
        take.write(p, dict(C, cues=cues, lines=[dict(l, sound=[at(t) for t in l['sound']]) for l in C['lines']]))


def make(F, G, level):
    """one clip: its records, its sound, its render, its folder"""
    C = table.CLIPS[G]; lines = take.load(os.path.join(F, 'audio', 'lines.json')); dur, said = table.timing(C, lines); cuts = [0.0] + ([C['cut']] if 'cut' in C else []) + [dur]; plan = [dict(label=str(i + 1), t0=a, t1=b) for i, (a, b) in enumerate(zip(cuts, cuts[1:]))]
    os.makedirs(os.path.join(F, 'generations', G), exist_ok=True); previz = os.path.join(F, 'previz', G, f'{G}-previz-take-1.json'); os.makedirs(os.path.dirname(previz), exist_ok=True)
    take.write(previz, dict(generation=G, take=1, fps=24, frames=round(dur * 24), duration=dur, ratio='9:16', shot_plan=plan, moves=[], lines=said))
    take.dialogue(F, G); take.cues(F, G, [])
    if 'mouth_late' in C['plant']: late(F, G, C['plant']['mouth_late']['seconds'])
    lines_, _ = take.render(F, G, SCENE, level, '--clip', G)
    name = next(l.split('WROTE ')[1].strip() for l in reversed(lines_) if l.startswith('WROTE ')); mp4 = os.path.join(F, 'previz', G, 'beauty', os.path.basename(name)); D = take.track(F, G)
    folder = folder_of(os.path.dirname(F), G); shutil.rmtree(folder, True); os.makedirs(folder); clip = take.clip_of(folder)
    take.mux(mp4, os.path.join(take.out_dir(F, G), f'{G}-dialogue.wav'), clip); take.write(os.path.join(folder, 'cuts.json'), dict(cuts=cuts[1:-1])); at = take.now(); T = take.load(mp4[:-4] + '.json')
    take.note(folder, draft=level == 'draft', beauty=os.path.relpath(mp4, F), previz=os.path.relpath(previz, F), script=SCENE, started=at, landed=at, flags=[], wav_sha1=filehash.sha1(os.path.join(take.out_dir(F, G), f'{G}-dialogue.wav')), **take.scene_file(F, mp4),
              recordings={l['id']: l['sha1'] for l in D['lines']}, cues_sha1={p: filehash.sha1(os.path.join(F, p)) for p in T['beauty']['lipsync']['cues']})
    take.verify(F, folder); take.count(F, G, os.path.join(folder, f'{G}-take1-numbers.json'), '--take', '1')


def marked(film):
    try:
        with open(os.path.join(film, 'brief.md'), encoding='utf-8') as fh: return MARK in fh.read()
    except OSError: return False


def folder_of(films, G): return os.path.join(films, table.CLIPS[G]['world'], 'generations', G, 'takes', 'take1')


def owner(films, folder):
    """the twelve the owner marks, in an order nobody can work out from here (another each time), with nothing in their names or their files that says which is which. The key lies beside the folder, <folder>-key.json, so that the folder can be sent as it is"""
    os.makedirs(folder, exist_ok=True); order = random.SystemRandom().sample(OWNER, len(OWNER)); truth = take.load(os.path.join(HERE, 'answers.json'))['clips']; key = {}
    for i, G in enumerate(order, 1):
        name = f'clip-{i:02d}'; src = take.clip_of(folder_of(films, G))
        subprocess.run(['ffmpeg', '-nostdin', '-y', '-v', 'error', '-i', src, '-map', '0:v:0', '-map', '0:a:0', '-map_metadata', '-1', '-c', 'copy', '-movflags', '+faststart', os.path.join(folder, name + '.mp4')], check=True)
        key[name] = dict(clip=G, sha1=filehash.sha1(src), **truth[G])
    take.write(folder.rstrip(os.sep) + '-key.json', key); return order


def main(argv=None):
    ap = argparse.ArgumentParser(prog='make.py', description='The judge\'s test clips.'); ap.add_argument('--films', required=True); ap.add_argument('--only'); ap.add_argument('--draft', action='store_true'); ap.add_argument('--owner')
    a = ap.parse_args(argv); films = os.path.abspath(a.films)
    real = [w for w in table.NAMES if not marked(os.path.join(films, w))]
    if real: print(f'make.py: {" and ".join(real)} in {films}: not a test film (no "{MARK}" in its brief.md), so nothing is made: its takes would be written over', file=sys.stderr); return 2
    if a.owner: owner(films, os.path.abspath(a.owner)); return 0
    only = a.only.split(',') if a.only else None; failed = []
    for G in only or table.CLIPS:
        at = folder_of(films, G)
        if not only and os.path.isfile(take.clip_of(at)) and (a.draft or not (take.load(take.journal_of(at)) or {}).get('draft')): continue
        try: make(os.path.join(films, table.CLIPS[G]['world']), G, 'draft' if a.draft else 'final')
        except (Exception, SystemExit) as e: print(f'{G}: {e if isinstance(e, take.Refused) else repr(e)}'); failed.append(G)       # (the others are still made)
    return 1 if failed else 0


if __name__ == '__main__': sys.exit(main())
