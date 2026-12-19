"""The pure parts of scripts/words/words.py, with no model: Parakeet's subword tokens to words (a new word
at a leading space, punctuation joining its word but not its time, the confidence a geometric mean), the CTC forced
alignment (a toy log-probability table whose best path is known), and the rule that drops a word both models doubt.
    python3 scripts/words/words-test.py   (part of npm run words:test; needs numpy)"""
import math, os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np
import words as W

n = bad = 0


def ok(name, cond, got=None):
    global n, bad
    n += 1
    if not cond:
        bad += 1
        print(f'✗ {name}: {got!r}')
    else:
        print(f'✓ {name}')


ws = W.tokens_to_words([(' W', 0.88, 0.96, 1.0), ('a', 0.96, 1.12, 1.0), ('it', 1.12, 1.28, 0.25), (' a', 1.28, 1.44, 1.0),
                        (' min', 1.44, 1.52, 1.0), ('ute', 1.52, 1.68, 1.0), ('.', 1.68, 2.0, 1.0), (' 10', 2.1, 2.3, 1.0)])
ok('tokens to words', [w['text'] for w in ws] == ['Wait', 'a', 'minute.', '10'], ws)
ok("punctuation does not stretch a word's end", ws[2]['end'] == 1.68, ws[2])
ok('confidence: the geometric mean of the tokens', abs(ws[0]['conf'] - 0.25 ** (1 / 3)) < 1e-9, ws[0])

ok('numbers said for the aligner', [W.say_number(x) for x in (60, 2026, 1905, 2005, 345, 12000)] == ['sixty', 'twenty twenty six', 'nineteen oh five', 'two thousand five', 'three hundred forty five', 'twelve thousand'])
ok('a word with digits spelt', W.spoken('60').strip() == 'sixty' and 'twenty twenty six' in W.spoken('2026.'))
g = W.tokens_to_words([(' remember', 1.0, 1.4, 1.0), ('?', 1.4, 1.5, 1.0), ('2026', 2.0, 2.5, 1.0), ('.', 2.5, 2.6, 1.0)])
ok('a token after a word ending in punctuation starts a new word', [w['text'] for w in g] == ['remember?', '2026.'], g)

# toy CTC: 3 letters a(1) b(2) over 8 frames, blank 0; the table puts a on frames 1-2, b on 5
lp = np.full((8, 3), math.log(0.05))
for t in range(8):
    lp[t, 0] = math.log(0.9)
lp[1, 1] = lp[2, 1] = math.log(0.9); lp[1, 0] = lp[2, 0] = math.log(0.05)
lp[5, 2] = math.log(0.9); lp[5, 0] = math.log(0.05)
path = W.ctc_viterbi(lp, [1, 2], 0)
ok('CTC alignment: letters on their frames', path == [(1, 0), (2, 0), (5, 1)], path)
# a long one (over 127 states: the back-pointers are small integers, the state index is not)
L = 150
big = np.full((2 * L + 10, 3), math.log(0.05)); big[:, 0] = math.log(0.9)
for k in range(L):
    big[2 * k + 1, 1 + k % 2] = math.log(0.9); big[2 * k + 1, 0] = math.log(0.05)
pb = W.ctc_viterbi(big, [1 + k % 2 for k in range(L)], 0)
ok('CTC alignment: 150 letters, each on its frame', pb is not None and [f for f, _ in pb] == [2 * k + 1 for k in range(L)], pb and pb[:5])
ok('CTC alignment: more letters than frames gives none', W.ctc_viterbi(lp[:1], [1, 2], 0) is None)

ok('a word both doubt is dropped', W.doubted({'conf': 0.85, 'score': -1.5}))
ok('a word the aligner is sure of is kept', not W.doubted({'conf': 0.3, 'score': -0.5}))
ok('a word Parakeet is sure of is kept', not W.doubted({'conf': 0.9, 'score': -6.0}))
print(f'\n{n - bad}/{n} passed')
sys.exit(1 if bad else 0)
