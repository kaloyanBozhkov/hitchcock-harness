"""Caption cards for the harness's cut render (src/server/edit/render.ts): one transparent PNG per cue and an ffmpeg
concat list that shows each card for exactly its cue (blank between), so the render overlays one stream instead of a
filter per cue. This ffmpeg has no drawtext, so the text is drawn here with PIL.

The style is the films' caption style (Poppins
Medium, champagne gold fill, thin dark outline and a soft shadow, centred, the block's bottom edge at 79% of the height,
46 px at 1080 wide, scaled with the width). The font is looked for under <studio>/assets/brand/fonts/ (or
<studio>/brand/fonts/), then Geist, then a system sans.

    python3 caption-cards.py JOB.json   (the app runs it with studio/.venv/bin/python)
JOB.json: {"width": 480, "height": 854, "duration": 179.3, "out_dir": "...", "font_roots": ["<film repo>"],
           "cues": [{"a": 1.2, "b": 3.4, "lines": ["…"], "steps": [{"a": 1.25, "n": 1}, …]}]}
Writes out_dir/c000.png…, out_dir/blank.png and out_dir/list.txt; prints the list path.

A cue with "steps" is a line drawn word by word as spoken: from second a of each step the first
n words of the cue show, nothing before the first step. The line is laid out ONCE, exactly as the whole line is (the
same font, wrapping, rows and anchoring); each word is drawn in its own place in that layout, so nothing moves when a
word comes and an earlier word's letters are the same in every step (only the soft shadow under a word's edge can
deepen when the next word's shadow comes in beside it, as it is in the whole line). One card per step: c000-01.png….
The steps' times come from the harness on whole frames (components/edit/wordSubs.ts); durations in the list are
written from the absolute times to the microsecond, so no error adds up over many cards.

A cue (or a step) with "fade" fades in: "fade" lists the strengths of its first frames, one a
frame, before full strength ([0.25, 0.5, 0.75] at 24 fps; the job then gives "fps"). Each of those frames gets a card of
its own, the card before it (blank, or the step before) mixed toward the full card by that strength, premultiplied, so
a whole line is its card at that opacity and word by word only the new words are faint; then the full card as always.
The strengths are worked out by the harness (wordSubs.ts fadeStrength), the same numbers the player draws. A cue whose
start is before 0 (a piece of the phone's stream that starts inside a line) is cut at 0 with its fade where it was.
Without "fade" nothing here changes: the same cards and the same list as before."""
import json, math, os, sys
from PIL import Image, ImageDraw, ImageFilter, ImageFont

STYLE = dict(size=46, pos=0.79, fill=(246, 214, 128, 255), outline=(20, 14, 8, 255), stroke=3)
FALLBACKS = ['/Library/Fonts/Geist-Medium.ttf', os.path.expanduser('~/Library/Fonts/Geist-Medium.ttf'),
             '/System/Library/Fonts/Supplemental/Arial.ttf', '/System/Library/Fonts/Helvetica.ttc',
             '/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf']


def listed(p):
    """A line of an ffmpeg concat list: the path in single quotes, a quote inside it written '\\''."""
    return "file '%s'" % p.replace("'", "'\\''")


def find_font(roots):
    for r in roots:
        for sub in (('assets', 'brand'), ('brand',)):
            p = os.path.join(r, *sub, 'fonts', 'Poppins-Medium.ttf')
            if os.path.isfile(p):
                return p
    for p in FALLBACKS:
        if os.path.isfile(p):
            return p
    return None


def main():
    job = json.load(open(sys.argv[1]))
    W, H, out = int(job['width']), int(job['height']), job['out_dir']
    os.makedirs(out, exist_ok=True)
    k = W / 1080.0
    size = max(8, round(STYLE['size'] * k))
    path = find_font(job.get('font_roots', []))
    font = ImageFont.truetype(path, size) if path else ImageFont.load_default()
    lh = int(size * 1.22)
    stroke, sh_stroke = max(1, round(STYLE['stroke'] * k)), max(1, round(5 * k))
    sh_dy, blur = max(1, round(3 * k)), max(1, round(5 * k))

    def card(lines, p):
        y0 = int(H * STYLE['pos']) - lh * len(lines)
        shadow = Image.new('RGBA', (W, H))
        ds = ImageDraw.Draw(shadow)
        for i, l in enumerate(lines):
            ds.text((W / 2, y0 + i * lh + sh_dy), l, font=font, anchor='ma', fill=(0, 0, 0, 150), stroke_width=sh_stroke, stroke_fill=(0, 0, 0, 150))
        im = Image.alpha_composite(Image.new('RGBA', (W, H)), shadow.filter(ImageFilter.GaussianBlur(blur)))
        d = ImageDraw.Draw(im)
        for i, l in enumerate(lines):
            d.text((W / 2, y0 + i * lh), l, font=font, anchor='ma', fill=STYLE['fill'], stroke_width=stroke, stroke_fill=STYLE['outline'])
        im.save(p)
        return im

    def wrap(lines, maxw=0.84 * W):
        # a cue line wider than the safe width breaks at word boundaries into balanced lines
        out_lines = []
        for l in lines:
            if font.getlength(l) <= maxw:
                out_lines.append(l)
                continue
            words, n = l.split(), 2
            while True:
                per = max(1, -(-len(words) // n))
                rows = [' '.join(words[i:i + per]) for i in range(0, len(words), per)]
                if all(font.getlength(r) <= maxw for r in rows) or per == 1:
                    break
                n += 1
            out_lines += rows
        return out_lines

    probe = ImageDraw.Draw(Image.new('RGBA', (1, 1)))

    def layout(rows):
        # the whole line's layout, once: each row centred as the whole-line card centres it, each word at its own x
        y0 = int(H * STYLE['pos']) - lh * len(rows)
        placed = []
        for i, r in enumerate(rows):
            # where anchor 'ma' puts the row's left edge, as the whole-line card's own drawing places it (measured, not
            # worked out: its rounding depends on the row's length), so the words land on the very pixels
            left = probe.textbbox((W / 2, 0), r, font=font, anchor='ma')[0] - probe.textbbox((0, 0), r, font=font, anchor='la')[0]
            at = 0
            for w in r.split(' '):
                if w:
                    # the word's start as the row draws it: the row up to the word's end, less the word itself, so the
                    # kerning between the space before it and its first letter is counted as the whole row counts it
                    placed.append((left + font.getlength(r[:at + len(w)]) - font.getlength(w), y0 + i * lh, w))
                at += len(w) + 1
        return y0, placed

    def word_card(rows, upto, p, band):
        # the first `upto` words of the line, each in its place: the shadow of the words shown, blurred, then the words
        y0, placed = layout(rows)
        top, bot = band
        shadow = Image.new('RGBA', (W, bot - top))
        ds = ImageDraw.Draw(shadow)
        for x, y, w in placed[:upto]:
            ds.text((x, y - top + sh_dy), w, font=font, anchor='la', fill=(0, 0, 0, 150), stroke_width=sh_stroke, stroke_fill=(0, 0, 0, 150))
        part = Image.alpha_composite(Image.new('RGBA', (W, bot - top)), shadow.filter(ImageFilter.GaussianBlur(blur)))
        d = ImageDraw.Draw(part)
        for x, y, w in placed[:upto]:
            d.text((x, y - top), w, font=font, anchor='la', fill=STYLE['fill'], stroke_width=stroke, stroke_fill=STYLE['outline'])
        im = Image.new('RGBA', (W, H))
        im.paste(part, (0, top))
        if p:
            im.save(p, compress_level=1)
        return im

    blank = os.path.join(out, 'blank.png')
    Image.new('RGBA', (W, H)).save(blank)
    us = lambda x: int(round(float(x) * 1e6))
    lst, t = [], 0

    def seg(f, a, b):
        lst.extend(["file '%s'" % f, 'duration %.6f' % ((b - a) / 1e6)])

    fps = float(job.get('fps') or 0)

    def mix(prev, cur, s, band):
        # `prev` (None: nothing) toward `cur` by s, premultiplied: a card at s of the way in. Only the box
        # where the two differ is worked on (the new words and their shadow; a whole line's drawn box): elsewhere the
        # card is `cur` as it is, which there is `prev` too, since a step only adds
        import numpy as np
        from PIL import ImageChops
        top, bot = band
        box = (cur if prev is None else ImageChops.difference(cur.crop((0, top, W, bot)), prev.crop((0, top, W, bot)))).getbbox()
        if box is None:
            return cur
        if prev is not None:
            box = (box[0], box[1] + top, box[2], box[3] + top)
        c = np.asarray(cur.crop(box), dtype=np.float32)
        if prev is None:
            out = c.copy()
            out[..., 3] *= s
            im = Image.new('RGBA', (W, H))
        else:
            q = np.asarray(prev.crop(box), dtype=np.float32)
            qa, ca = q[..., 3:] / 255.0, c[..., 3:] / 255.0
            oa = qa + s * (ca - qa)
            om = q[..., :3] * qa + s * (c[..., :3] * ca - q[..., :3] * qa)
            out = np.concatenate([np.where(oa > 0, om / np.maximum(oa, 1e-6), 0), oa * 255.0], axis=-1)
            im = cur.copy()
        im.paste(Image.fromarray(np.clip(np.round(out), 0, 255).astype(np.uint8)), box[:2])
        return im

    def fade_in(ramp, start, lo, hi, prev, cur, base, band):
        # the frames of a fade from second `start` (one card each, inside [lo, hi)); returns where the full card starts
        at = lo
        for j, s in enumerate(ramp):
            fa, fb = max(us(start + j / fps), at), min(us(start + (j + 1) / fps), hi)
            if fb <= fa:
                continue
            p = '%s-f%d.png' % (base, j)
            mix(prev, cur, float(s), band).save(p, compress_level=1)
            seg(p, fa, fb)
            at = fb
        return at

    for n, c in enumerate(sorted(job['cues'], key=lambda c: c['a'])):
        a, b = max(us(c['a']), t), us(c['b'])
        if b <= a:
            continue
        if a > t:
            seg(blank, t, a)
        rows = wrap([l for l in c['lines'] if l.strip()])
        steps = [(us(s['a']), int(s['n'])) for s in (c.get('steps') or [])]
        if steps:
            # word by word: blank until the first word, then one card per step, all from the one layout
            y0 = int(H * STYLE['pos']) - lh * len(rows)
            band = (max(0, y0 - lh), min(H, y0 + lh * (len(rows) + 1)))
            ramps = [s.get('fade') or [] for s in c['steps']] if fps > 0 else [[] for _ in steps]
            at, prev = a, None
            for k, (sa, sn) in enumerate(steps):
                sb = steps[k + 1][0] if k + 1 < len(steps) else b
                s0 = float(c['steps'][k]['a'])
                sa, sb = max(sa, at), min(sb, b)
                if sb <= sa:
                    # a step cut off (before the piece's start): its card is still the one the next step fades from
                    prev = word_card(rows, sn, None, band) if k + 1 < len(steps) and ramps[k + 1] else prev
                    continue
                if sa > at:
                    seg(blank, at, sa)
                p = os.path.join(out, 'c%03d-%02d.png' % (n, k))
                im = word_card(rows, sn, p, band)
                if ramps[k]:
                    sa = fade_in(ramps[k], s0, sa, sb, prev, im, p[:-4], band)
                if sb > sa:
                    seg(p, sa, sb)
                at, prev = sb, im
            if b > at:
                seg(blank, at, b)
        else:
            p = os.path.join(out, 'c%03d.png' % n)
            im = card(rows, p)
            ramp = (c.get('fade') or []) if fps > 0 else []
            if ramp:
                # the band of rows the line (with its shadow) is drawn in, as word by word has it
                y0 = int(H * STYLE['pos']) - lh * len(rows)
                a = fade_in(ramp, float(c['a']), a, b, None, im, p[:-4], (max(0, y0 - lh), min(H, y0 + lh * (len(rows) + 1))))
            if b > a:
                seg(p, a, b)
        t = b
    end = max(t + 50000, us(job['duration']))
    seg(blank, t, end)
    lst.append("file '%s'" % blank)
    lp = os.path.join(out, 'list.txt')
    open(lp, 'w').write('\n'.join(lst) + '\n')
    print(lp)


if __name__ == '__main__':
    main()
