# tools/voicebox

What the voice box is made of. The command is `tools/voices/voice_box.py`; how a film uses it is in `tools/voices/README.md`
(In another voice, on this Mac).

- `say.py`: the changer. It runs in a Python of its own, never the studio's. It hears what is said and how (Chatterbox's
  speech tokens), says it again in the voice of a sample, and moves the result so that its sound lies where the line's does.
- `requirements.txt`: that Python's parts, each at one version and with its checksum, for a Mac with Apple silicon.
- `voices/`: a sample of each voice, 9 s or so, and `voices.json`: `name`, `file`, `licence`, `source`. A voice is called by its sound.

## Licences

| What | Licence | Where it is |
|---|---|---|
| Chatterbox, its code and its model `s3gen.safetensors` (Resemble AI) | MIT | downloaded to the Mac by `install`, not in this repo |
| The voices `warm-girl`, `easy-man` | Apache-2.0 model (Kokoro-82M v1.0, hexgrad) | `voices/`, in this repo |

**Why the samples may be here:** they are sound that Kokoro made from words written for it. Its model and its voices are under
Apache-2.0, which allows any use, selling included, and says nothing against sharing what the model makes. No recording of a
person is in them. Kokoro's own page says what it learned from: speech that is in the public domain or freely licensed, and
speech of other companies' computer voices.

**A new voice** needs a sample of 5 to 10 s of clean speech, and a licence that allows it: a computer voice like these, a
recording under CC0 or CC BY (with its name in `source`), or somebody who said yes. Never somebody else's voice without that.

Chatterbox puts a watermark in what it makes (Perth): nobody hears it, and its makers' tool can tell from it that a computer
made the voice.
