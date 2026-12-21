"""A file's SHA-1, read a megabyte at a time: the hex digest. Used by film/land.py (a landed clip's bytes),
higgsfield/upload.py (the upload registry), fal/fallib.py (a downloaded result) and blender/dialogue.py (a placed
line). Standard library only."""
import hashlib


def sha1(path):
    h = hashlib.sha1()
    with open(path, 'rb') as f:
        for b in iter(lambda: f.read(1 << 20), b''):
            h.update(b)
    return h.hexdigest()
