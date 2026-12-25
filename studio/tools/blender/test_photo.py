"""Offline tests of the owner's photo as a background, tools/blender/photo.py (#16): what phones make (turned by a note, Display
P3, HEIC, very large, lying wide) becomes a clean upright copy in the location's folder, and the photo itself is never changed.
    PYTHONDONTWRITEBYTECODE=1 .venv/bin/python tools/blender/test_photo.py [-v]
No network, no money. A HEIC is opened by a stand-in for the Mac's sips."""
import os, stat, struct, subprocess, sys, tempfile, unittest
from unittest import mock
sys.dont_write_bytecode = True
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path[:0] = [HERE, os.path.join(os.path.dirname(HERE), 'previz'), os.path.join(os.path.dirname(HERE), 'lib')]
import numpy as np
from PIL import Image, ImageCms
import photo
from filehash import sha1
from filmpath import location_dir, next_round
from kit import picture

TOOL = os.path.join(HERE, 'photo.py')


def scene(w=400, h=300):
    """red at the top left, blue at the bottom right, on grey"""
    im = Image.new('RGB', (w, h), (120, 120, 120)); im.paste((220, 30, 30), (0, 0, w // 4, h // 4)); im.paste((30, 30, 220), (w - w // 4, h - h // 4, w, h)); return im


def exif(turn):
    e = Image.Exif(); e[0x0112] = turn; e[0x010F] = 'A phone'; e.get_ifd(0x8825)[1] = 'N'; return e


class Photo(unittest.TestCase):
    def setUp(self):
        t = tempfile.TemporaryDirectory(); self.addCleanup(t.cleanup); self.d = t.name
        self.film = os.path.join(self.d, 'film'); os.makedirs(self.film)

    def add(self, name, im, **kw):
        """im saved as name and added; its copy, opened. The photo's bytes must be the same after"""
        p = os.path.join(self.d, name); im.save(p, **kw); before = sha1(p)
        self.rel, self.notes = photo.add(self.film, p, 'L01', 'Bakery')
        self.assertEqual(sha1(p), before)
        return Image.open(os.path.join(self.film, self.rel))

    def write(self, path, text):
        with open(path, 'w') as fh: fh.write(text)

    def near(self, im, at, rgb, by=12):
        self.assertTrue(all(abs(a - b) <= by for a, b in zip(im.getpixel(at), rgb)), (at, im.getpixel(at), rgb))

    def test_a_photo_turned_by_its_note_stands_upright(self):
        for turn, back in ((6, Image.ROTATE_90), (8, Image.ROTATE_270), (3, Image.ROTATE_180)):
            with self.subTest(turn=turn):                                   # as the phone stores it, and the note that turns it back
                im = self.add(f'IMG_{turn}.jpg', scene(300, 400).transpose(back), exif=exif(turn), quality=95)
                self.assertEqual((im.size, im.format), ((300, 400), 'JPEG'))
                self.near(im, (10, 10), (220, 30, 30)); self.near(im, (290, 390), (30, 30, 220))
                self.assertEqual(dict(im.getexif()), {})                    # nor where it was taken
                self.assertFalse(picture.lies(im.filename))                 # the kit takes it

    def test_a_very_large_photo_gets_smaller(self):
        im = self.add('big.jpg', scene(6000, 8000), quality=60); self.assertEqual(im.size, (2880, 3840)); self.near(im, (20, 20), (220, 30, 30))
        with mock.patch.object(photo, 'PIXELS', 1000), self.assertRaises(photo.Refused): photo.clean(os.path.join(self.d, 'big.jpg'))

    def test_wide_colours_become_srgb(self):
        icc = ImageCms.ImageCmsProfile(ImageCms.createProfile('sRGB')).tobytes()
        with mock.patch.object(ImageCms, 'profileToProfile', wraps=ImageCms.profileToProfile) as turned:
            im = self.add('p3.jpg', scene(), icc_profile=icc, quality=95)
        self.assertEqual(turned.call_count, 1); self.near(im, (10, 10), (220, 30, 30)); self.assertNotIn('icc_profile', im.info)
        self.near(self.add('odd.jpg', scene(), icc_profile=b'not a profile', quality=95), (10, 10), (220, 30, 30))

    def test_the_copy_says_what_to_know(self):
        self.add('wide.jpg', scene(4000, 3000)); self.assertEqual(len(self.notes), 1); self.assertIn('about 42% of its width', self.notes[0])
        self.add('small.jpg', scene(300, 400)); self.assertIn('small (300x400 px)', self.notes[0])
        self.add('good.jpg', scene(1080, 1920)); self.assertEqual(self.notes, [])

    def test_every_photo_is_a_new_round(self):
        first = self.add('a.png', scene()).tobytes(); self.assertEqual(self.rel, 'locations/L01-bakery/r1/L01-r1-1.jpg')      # as the Locations page reads one
        os.makedirs(os.path.join(self.film, 'locations/L01-bakery/r7-lanterns'))
        self.add('b.png', scene().convert('RGBA')); self.assertEqual(self.rel, 'locations/L01-bakery/r8/L01-r8-1.jpg')
        self.assertEqual(Image.open(os.path.join(self.film, 'locations/L01-bakery/r1/L01-r1-1.jpg')).tobytes(), first)

    def test_two_at_once_get_a_round_each(self):
        d = location_dir(self.film, 'L01', 'Bakery'); there = mock.patch('filmpath.os.listdir', return_value=[])              # both looked before either wrote
        with there: self.assertEqual([next_round(d)[1] for _ in range(3)], ['r1', 'r2', 'r3'])

    def test_what_cannot_be_read_or_written_is_said_in_a_line(self):
        def broken(name, share=0.5):
            p = os.path.join(self.d, name); Image.effect_noise((600, 900), 60).convert('RGB').save(p)
            with open(p, 'rb') as fh: b = fh.read()
            with open(p, 'wb') as fh: fh.write(b[:int(len(b) * share)])
            return p
        for name, share in (('cut.png', 0.5), ('cut.jpg', 0.5), ('cut.webp', 0.5), ('empty.png', 0), ('head.png', 0.00005)):
            with self.subTest(name=name), self.assertRaisesRegex(photo.Refused, 'is damaged|is not a picture'): photo.add(self.film, broken(name, share), 'L01', 'x')
        whole = os.path.join(self.d, 'whole.jpg'); scene().save(whole)
        for error in (ValueError('x'), struct.error('x'), SyntaxError('broken PNG file')):                                    # (a damaged note or chunk)
            with self.subTest(error=error), mock.patch.object(photo.ImageOps, 'exif_transpose', side_effect=error), self.assertRaisesRegex(photo.Refused, 'whole.jpg is damaged'): photo.clean(whole)
        self.assertEqual(os.listdir(self.film), [])
        p = os.path.join(self.d, 'ok.jpg'); scene().save(p)
        with mock.patch.object(photo.os, 'replace', side_effect=PermissionError(13, 'Permission denied')), self.assertRaisesRegex(photo.Refused, r'cannot be written in the film \(Permission denied\)'):
            photo.add(self.film, p, 'L01', 'x')
        self.assertEqual(os.listdir(os.path.join(self.film, 'locations/L01-x')), [])                                          # no empty round left
        out = os.path.join(self.d, 'outside'); os.makedirs(out); os.symlink(out, os.path.join(self.film, 'locations', 'L03-z'))
        with self.assertRaisesRegex(photo.Refused, 'link out of the film'): photo.add(self.film, p, 'L03')
        self.assertEqual(os.listdir(out), [])

    def test_a_photo_that_may_not_be_read_is_not_called_damaged(self):
        for name in ('mine.jpg', 'mine.heic'):
            with self.subTest(name=name), mock.patch('builtins.open', side_effect=PermissionError(13, 'Permission denied')), \
                    self.assertRaisesRegex(photo.Refused, name + ' cannot be opened: there is no permission'): photo.clean(os.path.join(self.d, name))

    def test_sixteen_bits_of_grey(self):
        im = Image.fromarray(np.full((30, 40), 40000, np.uint16)); self.near(self.add('g16.png', im), (5, 5), (156, 156, 156), by=1)

    def test_a_heic_goes_through_the_macs_own_tool(self):
        p = os.path.join(self.d, 'IMG_1.HEIC'); jpg = os.path.join(self.d, 'as.jpg'); self.write(p, 'a heic')
        scene(300, 400).transpose(Image.ROTATE_90).save(jpg, exif=exif(6), quality=95)
        sips = os.path.join(self.d, 'sips'); self.write(sips, f'#!/bin/sh\ncp "{jpg}" "${{9}}"\n'); os.chmod(sips, stat.S_IRWXU)
        with mock.patch.dict(sys.modules, pillow_heif=None):                # (none here: the Mac's way)
            with mock.patch.object(photo, 'SIPS', sips): im, size = photo.clean(p)
            self.assertEqual((im.size, size), ((300, 400), (300, 400))); self.near(im, (10, 10), (220, 30, 30))
            with mock.patch.object(photo, 'SIPS', '/nowhere/sips'), self.assertRaisesRegex(photo.Refused, 'save it as a JPEG first'): photo.clean(p)

    def test_the_command(self):
        run = lambda *a: subprocess.run([sys.executable, TOOL, *a], capture_output=True, text=True)
        p = os.path.join(self.d, 'x.jpg'); scene(1080, 1920).save(p); t = os.path.join(self.d, 'x.txt'); self.write(t, 'no picture')
        r = run(p, '--film', self.film, '--location', 'L02'); self.assertEqual((r.returncode, r.stderr), (1, 'L02 is a new location: say its name, as bakery\n'))
        r = run(p, '--film', self.film, '--location', 'L02', '--name', 'The Beach!')
        self.assertEqual((r.returncode, r.stdout), (0, "locations/L02-the-beach/r1/L02-r1-1.jpg (your photo is untouched)\nbackdrop(picture='locations/L02-the-beach/r1/L02-r1-1.jpg')\n"))
        self.assertEqual(run(t, '--film', self.film, '--location', 'L02').returncode, 1)
        self.assertEqual(run('nothing.jpg', '--film', self.film, '--location', 'L02').returncode, 2)


if __name__ == '__main__':
    unittest.main()
