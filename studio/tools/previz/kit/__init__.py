"""The previz kit: a film's grey Blender previz from its own config (previz/film.json or brief.md), rooms from plans, plain
grey mannequins, props, lights and cameras by shot. A scene script:
    import os, sys; sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__)))); from kit import *
(adjust the path to reach tools/previz/), then setup(...), room(...), figure(...), shot(...), run(...). Guide: tools/previz/README.md.
Outside Blender kit.film (storyboard.py, assemble_film.py), kit.body and kit.cast (but cast.bind) are usable."""
try:
    import bpy  # noqa: F401
except ImportError:
    bpy = None
if bpy is not None:
    from .core import *
    from .lights import *
    from .rooms import *
    from .figures import *
    from .props import *
    from .cameras import *
    from .output import *
    from .shared import location
    from .backdrop import *
    from . import core as _core, lights as _lights, rooms as _rooms, figures as _figures, props as _props, cameras as _cameras, talk as _talk, movements as _movements, looks as _looks, moods as _moods, nametag as _nametag, bubble as _bubble, pour as _pour, cheer as _cheer, phone as _phone
    from . import speech as _speech
    from .speech import camera_style, camera_move
    from .talk import talk, close_up, two_shot, stand_together      # (after the module's own import above: kit.talk is the function from here on)
    from .movements import play
    from .looks import all_look_at
    from .nametag import nametag
    from .bubble import bubble, thinking_shot
    from .titles import *
    from .pour import pour_in
    from .cheer import cheer, confetti
    from .phone import phone
    from .moods import feel, close_eyes
    from .film import Film
    for _m in (_lights, _rooms, _figures, _props, _cameras, _talk, _movements, _speech, _moods, _nametag, _bubble, _pour, _phone):
        if _m._reset not in _core.RESET: _core.RESET.append(_m._reset)
    from mathutils import Vector, Matrix, Euler
    import math
