#!/bin/bash
# scripts/words-setup.sh [--check] [--remove]
# Install the faster local word-times model, for a Mac with Apple Silicon only (it runs on MLX), into ONE folder outside
# the repo (any other computer gets word times from the studio's Whisper, which needs no setup here):
#   ~/Library/Application Support/hitchcock-harness/words/   (or $HARNESS_WORDS_HOME)
#     env/        the Python env (uv, from scripts/words/pyproject.toml and its pinned uv.lock; Python 3.12 managed by uv
#                 in python/, never the system's or Homebrew's)
#     hf/         the models from Hugging Face at pinned commits: wav2vec2-base-960h (378 MB); Parakeet's fp32 file is
#                 fetched, kept as bf16 in models/ (1.2 GB) and the fp32 copy deleted
#     ready.json  written last, after a self-test on a sentence macOS `say` speaks (no audio leaves the Mac)
# Safe to re-run: what is there and right is kept. Needs uv and ffmpeg on the PATH (installs neither). No background
# service, nothing left running. --check: say what is installed, change nothing. --remove: delete the folder (and say
# where the app's cache of word times is: harness/words/ in the app's folder, deleted separately).
set -euo pipefail
W="${HARNESS_WORDS_HOME:-$HOME/Library/Application Support/hitchcock-harness/words}"
REPO="$(cd "$(dirname "$0")/.." && pwd)"
SRC="$REPO/scripts/words"
PY="$W/env/.venv/bin/python"
export UV_CACHE_DIR="$W/uv-cache" UV_PYTHON_INSTALL_DIR="$W/python" UV_PYTHON_PREFERENCE=only-managed
export HF_HOME="$W/hf" HF_HUB_DISABLE_TELEMETRY=1 PYTHONDONTWRITEBYTECODE=1 WORDS_HOME="$W" WORDS_SRC="$SRC"

say_size() { du -sh "$1" 2>/dev/null | cut -f1; }

if [ "${1:-}" = "--remove" ]; then
  if [ ! -d "$W" ]; then echo "nothing at $W"
  elif [ -f "$W/env/pyproject.toml" ] || [ -f "$W/ready.json" ]; then echo "removing $W ($(say_size "$W"))"; rm -rf "$W"
  else echo "$W does not look like this model's folder (no env/pyproject.toml, no ready.json): nothing removed"; exit 2; fi
  echo "the app's cache of word times is separate: $REPO/harness/words/ (or \$HARNESS_WORDS_CACHE); delete it if wanted"
  exit 0
fi
if [ "${1:-}" = "--check" ]; then
  echo "home: $W"
  [ -x "$PY" ] && echo "env: $("$PY" -c 'import importlib.metadata as m; print("parakeet-mlx", m.version("parakeet-mlx"), "· mlx-audio", m.version("mlx-audio"), "· mlx", m.version("mlx"))')" || echo "env: not installed"
  [ -f "$W/models/parakeet-tdt-0.6b-v2-bf16/model.safetensors" ] && echo "parakeet bf16: $(say_size "$W/models")" || echo "parakeet bf16: missing"
  [ -d "$W/hf" ] && echo "hf cache: $(say_size "$W/hf")"
  [ -f "$W/ready.json" ] && echo "ready: $(cat "$W/ready.json")" || echo "ready: no (run scripts/words-setup.sh)"
  exit 0
fi

[ "$(uname -s)" = Darwin ] && [ "$(uname -m)" = arm64 ] || { echo "this model runs only on a Mac with Apple Silicon; this computer gets word times from the studio's Whisper (no setup needed here)"; exit 2; }
command -v uv >/dev/null || { echo "uv is needed (https://docs.astral.sh/uv/); not installed by this script"; exit 2; }
command -v ffmpeg >/dev/null || [ -x /opt/homebrew/bin/ffmpeg ] || { echo "ffmpeg is needed; not installed by this script"; exit 2; }
mkdir -p "$W/env" "$W/models"

# 1. the env, exactly as locked
cp "$SRC/pyproject.toml" "$SRC/uv.lock" "$W/env/"
echo "env: uv sync --frozen in $W/env"
nice -n 10 uv sync --frozen --no-dev --project "$W/env" --quiet

# 2. the models, at pinned commits; Parakeet kept as bf16
"$PY" - <<'EOF'
import os, sys, json
sys.path.insert(0, os.environ['WORDS_SRC'])
import words as W
from huggingface_hub import snapshot_download
snapshot_download(W.W2V, revision=W.W2V_REV, allow_patterns=['model.safetensors', 'config.json', 'vocab.json'])
dst = W.PARAKEET_BF16
if not os.path.isfile(os.path.join(dst, 'model.safetensors')):
    import mlx.core as mx, shutil
    # the published fp32 file goes to a scratch folder (not the shared cache), is kept as bf16, and is deleted
    tmp = os.path.join(os.environ['WORDS_HOME'], 'parakeet-fp32.part')
    p = snapshot_download(W.PARAKEET, revision=W.PARAKEET_REV, allow_patterns=['config.json', 'model.safetensors'], local_dir=tmp)
    a = mx.load(os.path.join(p, 'model.safetensors'))
    shutil.rmtree(dst + '.part', ignore_errors=True)
    os.makedirs(dst + '.part')
    mx.save_safetensors(os.path.join(dst + '.part', 'model.safetensors'), {k: v.astype(mx.bfloat16) if v.dtype == mx.float32 else v for k, v in a.items()})
    shutil.copyfile(os.path.join(p, 'config.json'), os.path.join(dst + '.part', 'config.json'))
    os.replace(dst + '.part', dst)
    del a
    shutil.rmtree(tmp, ignore_errors=True)
print('models: ready')
EOF


# 3. self-test: a sentence spoken by macOS, heard and placed offline
T="$(mktemp -d)"; trap 'rm -rf "$T"' EXIT
say -o "$T/test.aiff" "Wait a minute. Are you saying the lamp went out last night?" 2>/dev/null || { echo "macOS say failed: cannot self-test"; exit 1; }
HF_HUB_OFFLINE=1 nice -n 10 "$PY" "$SRC/words.py" "$T/test.aiff" --out "$T/w.json"
"$PY" - "$T/w.json" "$W/ready.json" <<'EOF'
import json, sys, time, importlib.metadata as m
j = json.load(open(sys.argv[1]))
heard = ' '.join(w['text'] for w in j['words']).lower()
ok = all(x in heard for x in ('wait', 'minute', 'night')) and all(w['end'] >= w['start'] for w in j['words'])
print(f"self-test: heard \"{' '.join(w['text'] for w in j['words'])}\" in {j['took']} s: {'ok' if ok else 'WRONG'}")
if not ok:
    sys.exit(1)
json.dump({'at': time.strftime('%Y-%m-%dT%H:%M:%S'), 'by': j['by'], 'parakeet-mlx': m.version('parakeet-mlx'), 'mlx-audio': m.version('mlx-audio'),
           'mlx': m.version('mlx'), 'selftest_seconds': j['took']}, open(sys.argv[2], 'w'), indent=1)
EOF
rm -rf "$W/uv-cache"
echo "installed in $W ($(say_size "$W")); the app's cache of word times: $REPO/harness/words/"
