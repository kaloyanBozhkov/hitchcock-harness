"""Storyboard pages from previz panels (3300x2550 landscape, a layout note on page 1, per panel a title,
a camera line, the frame and a caption, a footer). Three panels a page, one row. The footer is one fixed line on
every page; board.json carries none.
The frame's ratio (9:16 or 16:9) comes from the film config (<film>/previz/film.json or brief.md; the film is the folder above
previz/, or --film), else from board.json's "ratio", else from the first panel image; the header, when board.json has none, from the
film's title. Reads <dir>/board.json + <dir>/panels.json, writes <dir>/page-N.png. A version folder with no board.json starts
from the newest earlier hand-edited one (kit/board.py: its layout note and header kept, each caption carried to the panel of the
same shot and time and marked "carried_from" until it is written again from the new frame).
    .venv/bin/python tools/previz/storyboard.py $FILM/previz/<G>/storyboard/v2 [--film $FILM]"""
import sys, os, json, textwrap, re
from PIL import Image, ImageDraw, ImageFont
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from kit.film import Film, find_film, RATIOS
if len(sys.argv) < 2 or sys.argv[1] in ('-h', '--help'): print(__doc__); sys.exit(0)
D = sys.argv[1]; P = json.load(open(os.path.join(D, 'panels.json')))
if not os.path.exists(os.path.join(D, 'board.json')):
    # a version without a board: start from the newest earlier hand-edited one, carried forward panel by panel
    from kit import board as _bd
    prev = _bd.previous_hand_board(D)
    if not prev: sys.exit('storyboard: no board.json in %s and no earlier hand-edited one to carry forward' % D)
    oldcap = {c['n']: c['caption'] for c in prev[1].get('captions', [])}
    kitb = dict(header=prev[1].get('header'), ratio=prev[1].get('ratio'), shots=prev[1].get('shots', []),
                captions=[dict(n=p['n'], caption='(caption)') for p in P])
    B, note = _bd.carry(kitb, prev[1], prev[2], [(p['n'], str(p['shot']), float(p['t']), None) for p in P], prev[0])
    json.dump(B, open(os.path.join(D, 'board.json'), 'w'), indent=1); print('storyboard: board.json', note)
else:
    B = json.load(open(os.path.join(D, 'board.json')))
for c in B.get('captions', []):
    if c.get('carried_from'): print('storyboard: panel %s caption carried from %s: write it again from its new frame' % (c['n'], c['carried_from']))
FD = sys.argv[sys.argv.index('--film') + 1] if '--film' in sys.argv else find_film(D)
FILM = Film(FD) if FD and os.path.isdir(FD) else None
if FILM: AW, AH = FILM.aspect
elif B.get('ratio') in RATIOS: AW, AH = RATIOS[B['ratio']]
else: AW, AH = Image.open(os.path.join(D, P[0]['file'])).size
W, H, M = 3300, 2550, 150; COLS = 3; PW = 840 if AH > AW else 960; PH = int(round(PW * AH / float(AW)))
WRAP_CAM, WRAP_CAP = (48, 50) if PW <= 840 else (55, 57)
if 'header' not in B: B['header'] = 'PROJECT: %s' % (FILM.title.upper() if FILM else os.path.basename(FD or D).upper())
REG = lambda s: ImageFont.truetype('/System/Library/Fonts/Supplemental/Arial.ttf', s)
BOLD = lambda s: ImageFont.truetype('/System/Library/Fonts/Supplemental/Arial Bold.ttf', s)
FOOTER = ("3D previz: mannequins and placeholder models. Follow each panel's composition, placement, camera angle, screen direction and action; "
          "every look comes from the reference images.")
cap = {c['n']: c for c in B['captions']}; shots = {str(s['shot']): s for s in B['shots']}
def wrap_px(text, font, maxw):
    """Wrap by measured width, not by letter count: capital tags (LAMP_KEEPER) are wide, and a line wrapped by count ran under
    the next panel's caption. A word wider than the column is left on a line of its own."""
    out = []
    for para in str(text).split('\n'):
        line = ''
        for w in para.split():
            t = (line + ' ' + w).strip()
            if line and font.getlength(t) > maxw: out.append(line); line = w
            else: line = t
        out.append(line)
    return out
pages = [P[i:i + COLS] for i in range(0, len(P), COLS)]
for pi, panels in enumerate(pages, 1):
    im = Image.new('RGB', (W, H), 'white'); d = ImageDraw.Draw(im)
    d.text((M, 70), B['header'], font=REG(40), fill='black'); d.text((W - M, 70), f'PAGE {pi} OF {len(pages)}', font=REG(40), fill='black', anchor='ra')
    y0 = 180
    if pi == 1 and B.get('layout_note'):   # optional: the pages stay simple (the layout is in the prompt)
        for line in wrap_px(B['layout_note'], REG(30), W - 2 * M): d.text((M, y0), line, font=REG(30), fill='black'); y0 += 40
        y0 += 30
    cw = (W - 2 * M) // COLS
    camlines = {p['n']: wrap_px(shots[str(p['shot'])]['camera'], BOLD(27), PW) for p in panels}
    camh = max(2, max(len(v) for v in camlines.values())) * 34   # every frame of the row starts under the longest camera line
    for i, p in enumerate(panels):
        x = M + i * cw + (cw - PW) // 2; y = y0; s = shots[str(p['shot'])]
        d.text((x, y), f"{p['n']}   SHOT {p['shot']}", font=BOLD(44), fill='black')
        for k_, line in enumerate(camlines[p['n']]): d.text((x, y + 60 + k_ * 34), line, font=BOLD(27), fill=(90, 90, 90))
        fy = y + 67 + camh
        fr = Image.open(os.path.join(D, p['file'])).convert('RGB').resize((PW, PH)); im.paste(fr, (x, fy)); d.rectangle([x - 1, fy - 1, x + PW, fy + PH], outline='black', width=2)
        ty = fy + PH + 24
        caption = re.sub(r'^\s*\d+(?:\.\d+)?\s*s\.\s*', '', cap[p['n']]['caption'])  # no clip time on a panel: panels are numbered by shot, not by second
        for line in wrap_px(caption, REG(31), PW): d.text((x, ty), line, font=REG(31), fill='black'); ty += 40
    for k_, line in enumerate(textwrap.wrap(FOOTER, 210)): d.text((M, H - 110 + k_ * 32), line, font=REG(24), fill=(70, 70, 70))
    im.save(os.path.join(D, f'page-{pi}.png')); print('page', pi, [p['n'] for p in panels])
