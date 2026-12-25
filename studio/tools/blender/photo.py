"""The owner's own photo as a film's background: a clean copy in the location's folder. The photo itself is only read.

    python tools/blender/photo.py <photo> --film <film> --location L01 [--name bakery]

writes a new round of the location, locations/L01-bakery/r1/L01-r1-1.jpg (then r2, r3: nothing is written over), which the
Locations page shows to be picked, and prints the backdrop() line for the scene script. The copy stands upright (a phone keeps
the turn as a note in the file, which Blender does not read), has sRGB colours (iPhones write Display P3), is at most MOST px
on its long side, and carries no note of where or when it was taken. --name is needed for a new location only.
Takes jpg, png, webp and what else Pillow opens; HEIC (iPhones) through the Mac's own sips, or pillow-heif where there is one.
Says when a photo is small for a 1080x1920 frame, and when it lies wide, so that only its middle shows (backdrop's across=).
Exit 0 ok, 1 refused (not a picture, a location that needs a name), 2 no such film or photo.
Tested by tools/blender/test_photo.py."""
import argparse, io, os, shutil, struct, subprocess, sys, tempfile

sys.dont_write_bytecode = True
sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'lib'))
from filmpath import location_dir, next_round
import numpy as np
from PIL import Image, ImageCms, ImageOps, UnidentifiedImageError

MOST = 3840                                         # px of the copy's long side: twice the frame's height
PIXELS = 250_000_000                                # the biggest a phone makes is 200 megapixels
HEIC = ('.heic', '.heif', '.hif')
FRAME = (1080, 1920)
SIPS = '/usr/bin/sips'


class Refused(Exception):
    """A photo or a place that cannot be used: one plain line"""


def _open(path, tmp):
    """the photo, opened (a HEIC as the jpeg sips makes of it in tmp)"""
    if path.lower().endswith(HEIC):
        try:
            import pillow_heif
            pillow_heif.register_heif_opener()
        except ImportError:
            jpg = os.path.join(tmp, 'photo.jpg')
            if not os.path.exists(SIPS):
                raise Refused('a HEIC photo needs a Mac to open it: save it as a JPEG first')
            r = subprocess.run([SIPS, '-s', 'format', 'jpeg', '-s', 'formatOptions', '95', path, '--out', jpg], capture_output=True, text=True)
            if r.returncode or not os.path.exists(jpg):
                raise Refused(f'the Mac cannot open {os.path.basename(path)}: save it as a JPEG first')
            path = jpg
    return Image.open(path)


def clean(path):
    """(the photo upright, in sRGB, at most MOST px, with nothing noted in it; its own size in px, upright)"""
    name = os.path.basename(path)
    try:
        open(path, 'rb').close()
    except PermissionError:
        raise Refused(f'{name} cannot be opened: there is no permission to read it')
    limit, Image.MAX_IMAGE_PIXELS = Image.MAX_IMAGE_PIXELS, PIXELS
    try:
        with tempfile.TemporaryDirectory() as tmp:
            im = _open(path, tmp)
            size, turned = im.size, im.getexif().get(0x0112, 1) in (5, 6, 7, 8)
            icc = im.info.get('icc_profile')
            im.draft('RGB', (MOST, MOST))            # a big jpeg is read at a half or a quarter: seconds and memory saved
            im = ImageOps.exif_transpose(im)
        if im.mode.startswith('I'):                  # 16 bits of grey
            im = Image.fromarray((np.asarray(im).astype(float) / 257).clip(0, 255).astype('uint8'))
        im.thumbnail((MOST, MOST), Image.LANCZOS)
        if im.mode in ('RGBA', 'LA', 'PA', 'P'):     # see-through parts on white
            im = im.convert('RGBA')
            im = Image.alpha_composite(Image.new('RGBA', im.size, 'white'), im)
            icc = None
        if icc and im.mode in ('RGB', 'CMYK', 'L'):
            try:
                im = ImageCms.profileToProfile(im, ImageCms.ImageCmsProfile(io.BytesIO(icc)), ImageCms.createProfile('sRGB'), outputMode='RGB')
            except (ImageCms.PyCMSError, OSError):   # a broken profile: the colours as they are
                pass
        im = im.convert('RGB')
        im.info.clear()
        return im, size[::-1] if turned else size
    except (UnidentifiedImageError, Image.DecompressionBombError):
        raise Refused(f'{name} is not a picture that can be read')
    except (OSError, SyntaxError, ValueError, struct.error):      # what Pillow raises on a file cut short
        raise Refused(f'{name} is damaged: it cannot be read to its end')
    finally:
        Image.MAX_IMAGE_PIXELS = limit


def add(film, photo, lid, name=None):
    """the photo's clean copy as the location's next round: (its path from the film folder, [what to know about it])"""
    im, size = clean(photo)
    d = None
    try:
        d, n = next_round(location_dir(film, lid, name))
        out = os.path.join(d, f'{lid}-{n}-1.jpg')
        with open(out + '.part', 'wb') as fh:
            im.save(fh, 'JPEG', quality=93, subsampling=0)
        os.replace(out + '.part', out)
    except ValueError as e:
        raise Refused(str(e))
    except OSError as e:
        if d:
            shutil.rmtree(d, ignore_errors=True)
        raise Refused(f'the copy cannot be written in the film ({e.strerror or e})')
    w, h = size
    notes = []
    if min(w / FRAME[0], h / FRAME[1]) < 0.5:
        notes.append(f'it is small ({w}x{h} px): a scene may refuse it; {FRAME[0]}x{FRAME[1]} px or more looks best')
    if w > h:
        notes.append(f'it lies wide: about {round(100 * min(1, h * FRAME[0] / FRAME[1] / w))}% of its width shows behind an upright shot; '
                     'across= picks which part (0 the left end, 0.5 the middle, 1 the right end)')
    return os.path.relpath(out, film).replace(os.sep, '/'), notes


def main():
    ap = argparse.ArgumentParser(description=__doc__.split('\n')[0], formatter_class=argparse.RawDescriptionHelpFormatter,
                                 epilog=__doc__.split('\n\n', 1)[1])
    ap.add_argument('photo', help='the owner\'s photo; it is only read')
    ap.add_argument('--film', required=True, help='the film folder')
    ap.add_argument('--location', required=True, help='the location\'s id, L01')
    ap.add_argument('--name', help='a new location\'s name, bakery')
    A = ap.parse_args()
    for p, there, what in ((A.film, os.path.isdir, 'film folder'), (A.photo, os.path.isfile, 'photo')):
        if not there(p):
            print(f'no {what} {p}', file=sys.stderr)
            sys.exit(2)
    try:
        rel, notes = add(os.path.abspath(A.film), A.photo, A.location, A.name)
    except Refused as e:
        print(e, file=sys.stderr)
        sys.exit(1)
    print(f'{rel} (your photo is untouched)')
    for n in notes:
        print(f'note: {n}')
    print(f"backdrop(picture='{rel}')")


if __name__ == '__main__':
    main()
