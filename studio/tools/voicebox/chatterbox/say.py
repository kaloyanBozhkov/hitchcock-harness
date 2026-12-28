"""The voice changer itself: a spoken line in, the same acting out in another voice. It runs in an environment of its own
(tools/voices/voice_box.py starts it, and is the command); nothing here needs the network.
    say.py <model.safetensors> [--device cpu|mps]
One job a line on its input, {"line", "voice", "out" (files), "seed", "steps"}, one answer a line on its output: {"seconds", "moved", "took"}
or {"error"}; first {"loaded": s}. The converter is Chatterbox's (MIT). Nothing is sped up or shifted: what comes out is as long as the
line, its sound where the line's is, and as loud."""
import argparse, json, os, sys, time
ANSWERS = os.fdopen(os.dup(1), 'w', buffering=1); os.dup2(2, 1)               # the libraries print too: that goes to the errors
os.environ.update(HF_HUB_OFFLINE='1', TRANSFORMERS_OFFLINE='1', PYTORCH_ENABLE_MPS_FALLBACK='1')
START = time.time()
import librosa, numpy as np, soundfile as sf, torch
from safetensors.torch import load_file
from chatterbox.models.s3gen import S3Gen
from chatterbox.vc import ChatterboxVC

IN, OUT, PAD = 16000, 24000, 0.2          # Hz, Hz, and s of silence at both ends: the model blanks its start


def shape(x):
    """How loud x is between 300 and 3000 Hz every 5 ms, in dB: what the mouth cues hear."""
    h = OUT // 200; S = np.abs(librosa.stft(x, n_fft=4 * h, hop_length=h)) ** 2; f = librosa.fft_frequencies(sr=OUT, n_fft=4 * h)
    e = 10 * np.log10(S[(f >= 300) & (f <= 3000)].sum(0) + 1e-9); return np.maximum(e, np.percentile(e, 95) - 35)


def late(x, y):
    """By how many 5 ms steps the sound of y comes later than that of x, 60 ms at most."""
    n = min(len(x), len(y)); alike = lambda k: np.corrcoef(x[max(0, -k):n - max(0, k)], y[max(0, k):n - max(0, -k)])[0, 1]
    return max(range(-12, 13), key=lambda k: np.nan_to_num(alike(k), nan=-1))


def loud(x):
    e = librosa.feature.rms(y=x, frame_length=1024, hop_length=256)[0]; return max(float(np.sqrt(np.mean(e[e >= e.max() / 10] ** 2))), 1e-6)


def load(model, device):
    g = S3Gen(); g.load_state_dict(load_file(model), strict=False); g.to(device).eval(); return ChatterboxVC(g, device)


def say(vc, voice, line, out, seed, steps):
    """The line in the voice, into out; by how many ms it was moved to fit."""
    x, _ = librosa.load(line, sr=IN); whole, _ = librosa.load(line, sr=OUT); n, at = len(whole), int(PAD * OUT); torch.manual_seed(seed)
    with torch.inference_mode():
        sounds, _ = vc.s3gen.tokenizer(torch.from_numpy(np.pad(x, int(PAD * IN))).float()[None].to(vc.device))
        y = vc.s3gen.inference(speech_tokens=sounds, ref_dict=voice, n_cfm_timesteps=steps)[0].squeeze(0).cpu().numpy()
    y = np.pad(vc.watermarker.apply_watermark(y, sample_rate=OUT), (0, OUT)); k = late(shape(whole), shape(y[at:at + n]))
    y = y[at + k * OUT // 200:][:n]; y = y * loud(whole) / loud(y); sf.write(out, y * min(1, 0.89 / max(np.abs(y).max(), 1e-6)), OUT, 'PCM_24', format='WAV')
    return n / OUT, -k * 5


def main():
    ap = argparse.ArgumentParser(); ap.add_argument('model'); ap.add_argument('--device', default='cpu'); A = ap.parse_args(); voices = {}
    say_ = lambda **k: print(json.dumps(k), file=ANSWERS)
    if A.device == 'mps' and not torch.backends.mps.is_available(): say_(error='this Mac has no graphics chip that it can use'); return
    vc = load(A.model, A.device); say_(loaded=round(time.time() - START, 1))
    for text in sys.stdin:
        t = time.time()
        try:
            job = json.loads(text); ref = job['voice']
            if ref not in voices: vc.set_target_voice(ref); voices[ref] = vc.ref_dict
            s, moved = say(vc, voices[ref], job['line'], job['out'], job.get('seed', 7), job.get('steps', 10)); say_(seconds=round(s, 3), moved=moved, took=round(time.time() - t, 1))
        except Exception as e:
            say_(error=f'{type(e).__name__}: {e}'[:300])


if __name__ == '__main__': main()
