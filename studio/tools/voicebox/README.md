# tools/voicebox

What the voice box is made of. The command is `tools/voices/voice_box.py`; how a film uses it is in `tools/voices/README.md`
(In another voice, on this Mac).

- `chatterbox/`: the converter, a part that can be swapped (`CONVERTER` in `voice_box.py`). Another one is another folder with the same
  files, that answers in the same way.
  - `say.py` runs in a Python of its own, never the studio's. It hears what is said and how (Chatterbox's speech tokens), says it
    again in the voice of a sample, and moves the result so that its sound lies where the line's does.
  - `model.json`: the model's name, size, checksum and address.
  - `requirements.txt`: that Python's parts, each at one version and with its checksum, for a Mac with Apple silicon (made from
    `requirements.in` and `overrides.txt`; its first lines say how, and how to try it). Chatterbox
    is no longer worked on by its makers (since August 2026), so the versions stay as they are.
- `voices/`: a sample of each voice, 9 s or so, and `voices.json`: `name`, `file`, `licence`, `source`, its `converter`, and `steps`, how
  often the converter goes over a line (more takes longer). A voice is called by its sound.

## Whose voice it may be

**A character's voice is made up, or a blend of several people: never one person who can be told.** That holds for people who
gave their voice away too (CC0, CC BY, a dataset of readers): their licence allows it, but a character would speak with a real
person's voice. One reader of such a set may be used to compare with, never in the app.

## Licences

| What | Licence | Where it is |
|---|---|---|
| Chatterbox, its code and its model `s3gen.safetensors` (Resemble AI) | MIT | downloaded to the Mac by `install`, not in this repo |
| The voices `warm-girl`, `easy-man`, `gentleman`, `deep-man`, `storyteller`, `soft-dreamer` | Apache-2.0 model (Kokoro-82M v1.0, hexgrad) | `voices/`, in this repo |

**Why the samples may be here:** they are sound that Kokoro made from words written for it. Its model and its voices are under
Apache-2.0, which allows any use, selling included, and says nothing against sharing what the model makes. No recording of a
person is in them. Kokoro's own page says what it learned from: speech that is in the public domain or freely licensed, and
speech of other companies' computer voices ("closed TTS models from large providers"). Those companies may not allow such
training. We know of no claim, but nobody has promised there is none.

**A new voice** needs a sample of 5 to 10 s of clean speech that keeps to the rule above, and a licence that allows it: a computer
voice like these, or a blend of recordings under CC0 or CC BY (all named in `source`).

Chatterbox puts a watermark in what it makes (Perth): nobody hears it, and its makers' tool can tell from it that a computer
made the voice.
