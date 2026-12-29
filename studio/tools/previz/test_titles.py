"""Offline tests of how a title is broken into lines, kit/titles.py's plain half.
    PYTHONDONTWRITEBYTECODE=1 .venv/bin/python tools/previz/test_titles.py [-v]"""
import os, sys, unittest
sys.dont_write_bytecode = True
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from kit import titles as T

wide = lambda words: [0.6 * len(w) for w in words.split()]
def fill(words, box, extra=0.0):
    size, rows = T.broken(wide(words), 0.7, box, 0.3, extra=extra); w = wide(words); return size, rows, max(sum(w[i] for i in r) + 0.3 * (len(r) - 1) for r in rows) * size, 0.7 * size * (1 + T.LEAD * (len(rows) - 1 + extra))


class Lines(unittest.TestCase):
    def test_every_word_once_in_its_order_and_all_in_the_box(self):
        for words in ('KEYS', 'THE KEYS', 'THE BAKER WHO LOST HIS KEYS', 'A VERY LONG TITLE FOR SUCH A SMALL FRAME'):
            for box in ((0.4, 0.5), (1.6, 0.3), (0.3, 1.2)):
                for extra in (0.0, 0.6):
                    size, rows, w, h = fill(words, box, extra); self.assertEqual([i for r in rows for i in r], list(range(len(words.split())))); self.assertGreater(size, 0); self.assertLessEqual(w, box[0] + 1e-9); self.assertLessEqual(h, box[1] + 1e-9)

    def test_an_upright_frame_gets_more_lines_than_a_wide_one(self):
        words = 'THE BAKER WHO LOST HIS KEYS'; self.assertGreater(len(fill(words, (0.4, 0.5))[1]), len(fill(words, (1.6, 0.3))[1]))

    def test_a_line_more_only_when_it_is_worth_it(self):
        self.assertEqual(len(fill('OH NO', (1.0, 0.46))[1]), 1)


    def test_lines_that_are_given_stay(self):
        for lines in ([2, 4], [1, 2, 3], [5, 1]): self.assertEqual([len(r) for r in T.broken(wide('THE BAKER WHO LOST HIS KEYS'), 0.7, (0.4, 0.5), 0.3, lines=lines)[1]], lines)


if __name__ == '__main__':
    unittest.main()
