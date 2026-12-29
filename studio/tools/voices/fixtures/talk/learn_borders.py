#!/usr/bin/env -S uv run --quiet --script
# /// script
# requires-python = "==3.12.*"
# dependencies = ["torch==2.6.0", "numpy<3", "soundfile"]
# ///
"""Makes tools/voices/word_border.npz, the small net of word_border.py. Only for a change to that file: it is not run by the app.
    learn_borders.py <LibriSpeech/dev-clean> <word times/dev-clean> [--steps 12000]
The readings: openslr.org/12, dev-clean (337 MB; CC BY 4.0, V. Panayotov et al.; LibriVox, public domain). The word times: zenodo.org/records/2619474
(623 MB; CC BY 4.0, L. Lugosch et al., made with the Montreal Forced Aligner). Every third reader, twelve of them, is left out: they are for
measure_cuts.py. Each reading is heard with noise under it and a lean to high or low at random, as a phone in a room is no studio."""
import argparse, glob, os, random, re, sys
sys.dont_write_bytecode = True
HERE = os.path.dirname(os.path.abspath(__file__)); VOICES = os.path.dirname(os.path.dirname(HERE)); sys.path[:0] = [VOICES, os.path.join(os.path.dirname(VOICES), 'lib')]
import numpy as np, soundfile as sf, torch
import word_border as B


SHORT = 0.2                 # s: a longer pause than this is told by its silence (talk_lines.py), and needs no net


def readers(root): return sorted(os.listdir(root))
def left_out(root): return readers(root)[::3][:12]


def word_times(path):
    """[(start, end, word)] of a TextGrid; '' for a silence."""
    with open(path, encoding='utf-8') as fh: words = fh.read().split('name = "phones"')[0]
    return [(float(a), float(b), w) for a, b, w in re.findall(r'xmin = ([\d.]+)\s+xmax = ([\d.]+)\s+text = "([^"]*)"', words)]


def load(audio, times, who, R):
    X, items = [], []
    for s in who:
        for g in sorted(glob.glob(f'{times}/{s}/*/*.TextGrid')):
            x, r = sf.read(f'{audio}/{s}/{g.split("/")[-2]}/{os.path.basename(g)[:-9]}.flac'); x = np.interp(np.arange(0, len(x), r / B.RATE), np.arange(len(x)), x)
            x = x + R.normal(0, 1, len(x)) * np.sqrt((x ** 2).mean()) * 10 ** (-R.uniform(15, 50) / 20)
            E = B.sound(x) + R.uniform(-0.4, 0.4) * np.linspace(-1, 1, B.BANDS); i = len(X); X.append(E.astype(np.float32)); W = word_times(g)
            said = [w for w in W if w[2]]; items += [(i, p[1], q[0], B.ends(p[2]), B.begins(q[2])) for p, q in zip(said, said[1:]) if q[0] - p[1] < SHORT]
    return X, items


def batch(X, items, H=45):
    xs, ys = [], []
    for i, end, start, a, b in items:                                      # anywhere between the end of the one and the start of the other is right
        p, q = end / B.STEP, start / B.STEP; k = np.arange(-H, H + 1) + int(round((p + q) / 2)) + random.randint(-25, 25); y = np.exp(-((np.maximum(p - k, 0) + np.maximum(k - q, 0)) / 2) ** 2 / 2); xs.append(B.seen(X[i], k, a, b)); ys.append(y / y.sum())
    return torch.tensor(np.stack(xs), dtype=torch.float32), torch.tensor(np.stack(ys), dtype=torch.float32)


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('audio'); ap.add_argument('times'); ap.add_argument('--steps', type=int, default=12000); A = ap.parse_args()
    torch.manual_seed(0); random.seed(0); torch.set_num_threads(4)
    X, items = load(A.audio, A.times, [s for s in readers(A.audio) if s not in left_out(A.audio)], np.random.default_rng(0)); print(len(items), 'borders to learn from', flush=True)
    net = torch.nn.Sequential(torch.nn.Linear(len(B.AROUND) * B.BANDS + 2 * len(B.KINDS), 48), torch.nn.ReLU(), torch.nn.Linear(48, 24), torch.nn.ReLU(), torch.nn.Linear(24, 1))
    opt = torch.optim.AdamW(net.parameters(), 1e-3, weight_decay=1e-2); plan = torch.optim.lr_scheduler.OneCycleLR(opt, 3e-3, total_steps=A.steps)
    for n in range(A.steps):
        x, y = batch(X, random.sample(items, 64)); loss = -(y * torch.log_softmax(net(x)[..., 0], 1)).sum(1).mean(); opt.zero_grad(); loss.backward(); opt.step(); plan.step()
        if n % 1000 == 0: print(n, round(loss.item(), 3), flush=True)
    out = {}
    for i, layer in enumerate(net[::2]):
        w = layer.weight.detach().numpy(); s = np.abs(w).max() / 32767; out.update({f'w{i}': np.round(w / s).astype('<i2'), f's{i}': np.float32(s), f'b{i}': layer.bias.detach().numpy()})
    np.savez_compressed(os.path.join(VOICES, 'word_border.npz'), **out)


if __name__ == '__main__': main()
