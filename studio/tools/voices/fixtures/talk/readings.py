"""The readings that learn_borders.py learns from and measure_cuts.py measures on: who is left out for that, and the word times."""
import os, re


def readers(root): return sorted(os.listdir(root))
def left_out(root): return readers(root)[::3][:12]


def word_times(path):
    """[(start, end, word)] of a TextGrid; '' for a silence."""
    with open(path, encoding='utf-8') as fh: words = fh.read().split('name = "phones"')[0]
    return [(float(a), float(b), w) for a, b, w in re.findall(r'xmin = ([\d.]+)\s+xmax = ([\d.]+)\s+text = "([^"]*)"', words)]
