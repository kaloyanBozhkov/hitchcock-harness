"""Word-level speech-to-text with Whisper, run on this Mac (free). The one place every script gets its word times from.

    stt_words(path, language='en')  -> [{"text", "start", "end", "type": "word", "probability"}, ...]   (seconds, in the order spoken)
    stt_text(path)   -> the words joined into one string
    .venv/bin/python tools/lib/stt.py CLIP.mp4|LINE.wav ...     prints word[start-end] ...

Whisper is faster-whisper, started through uv (`tools/stt/whisper_words.py`), so it never depends on the studio's own
Python version. `tools/setup/install_local.sh` warms it. Set HARNESS_WHISPER_MODEL to use another model (default
small.en). Another language than English needs a model of many languages: MANY, which the first such run downloads, unless
HARNESS_WHISPER_MODEL names one of those. A run that fails stops the script with uv's last lines."""
import glob, json, os, shutil, subprocess, sys, tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
TOOLS = os.path.dirname(HERE)
HELPER = os.path.join(TOOLS, 'stt', 'whisper_words.py')
MODEL = os.environ.get('HARNESS_WHISPER_MODEL') or 'small.en'
MANY = 'large-v3-turbo'
PYTHON = '3.12'


def uv_bin():
    u = os.environ.get('HARNESS_UV') or shutil.which('uv')
    if not u:
        for c in (os.path.expanduser('~/.local/bin/uv'), os.path.expanduser('~/.cargo/bin/uv')):
            if os.path.isfile(c):
                return c
        sys.exit('uv is not installed: run  brew install uv  (or bash tools/setup/install_local.sh), then try again')
    return u


def model_for(language):
    return MODEL if language == 'en' or not MODEL.endswith('.en') else MANY


def whisper_cmd(audio, out_json, model=None, language='en', progress=None, only=None):
    """The exact command that runs Whisper on one file and writes the words to out_json."""
    return [uv_bin(), 'run', '--quiet', '--no-project', '--python', PYTHON, '--with', 'faster-whisper==1.2.1',
            'python', HELPER, audio, out_json, '--model', model or model_for(language)] + (['--language', language] if language != 'en' else []) \
        + (['--progress', progress] if progress else []) + (['--only', ','.join(f'{a:.2f}-{b:.2f}' for a, b in only)] if only else [])


# what a model takes on the disk, in GB, once
SIZES = {'small.en': 0.5, MANY: 1.6}


def is_here(model):
    """Whether a model has been downloaded: Hugging Face's cache has its folder, whoever converted it."""
    return bool(os.path.isdir(model) or glob.glob(os.path.join(cache_dir(), f'models--*--faster-whisper-{model}', 'snapshots', '*', 'model.bin')))


def cache_dir():
    return os.environ.get('HF_HUB_CACHE') or os.path.join(os.environ.get('HF_HOME') or os.path.expanduser('~/.cache/huggingface'), 'hub')


def fetch(model):
    """Downloads a model, and runs nothing. Stops the script when it does not come."""
    r = subprocess.run([uv_bin(), 'run', '--quiet', '--no-project', '--python', PYTHON, '--with', 'faster-whisper==1.2.1',
                        'python', '-c', 'import sys; from faster_whisper import download_model; download_model(sys.argv[1])', model], capture_output=True, text=True)
    if r.returncode != 0: sys.exit(f'the model {model} did not come: ' + ((r.stderr or r.stdout).strip().splitlines() or ['no word why'])[-1])


def stt_words(path, model=None, language='en', progress=None, only=None):
    """Word-level transcript of an audio or video file: a list of {text, start, end, type, probability}. progress: a file that
    says how far it is meanwhile. only: [(from, to)] in seconds, each heard for itself (whisper_words.py)."""
    fd, out = tempfile.mkstemp(suffix='.json', prefix='whisper-')
    os.close(fd)
    try:
        r = subprocess.run(whisper_cmd(os.path.abspath(path), out, model, language, progress, only), capture_output=True, text=True)
        if r.returncode != 0:
            tail = '\n'.join((r.stderr or r.stdout).strip().splitlines()[-6:])
            sys.exit(f'Whisper failed on {path} (exit {r.returncode}):\n{tail}')
        return json.load(open(out, encoding='utf-8'))
    finally:
        if os.path.exists(out):
            os.remove(out)


def stt_text(path, model=None):
    return ' '.join(w['text'] for w in stt_words(path, model) if w.get('type', 'word') == 'word')


if __name__ == '__main__':
    if len(sys.argv) < 2 or sys.argv[1] in ('-h', '--help'):
        print(__doc__)
        sys.exit(0)
    for p in sys.argv[1:]:
        print(p, ' '.join(f"{w['text']}[{w['start']:.2f}-{w['end']:.2f}]" for w in stt_words(p)))
