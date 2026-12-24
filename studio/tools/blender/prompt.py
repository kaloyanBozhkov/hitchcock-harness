"""The prompt for a model in a style, or for the picture behind it: the style's look words, the description, then its own words.

    python tools/blender/prompt.py <id | path> "<description>" [--kind character|creature|prop|backdrop] [--film <film>] [--json]

prints "prompt: <the prompt>" and, when the style has avoid words, "avoid: <them>"; generate.py sends those words to the
endpoint's negative prompt where it has one (its catalogue style_fields, tools/fal/endpoints.json). The parts are the style's
modelling.prompt_prefix, the description, then character_suffix (default), prop_suffix with --kind prop, or CREATURE with
--kind creature (a four-legged animal for an own rig, #76, rigged with Hyper3D's quadruped template: four legs,
standing, side on, legs apart, in place of the style's character words, which describe a person in a T-pose; a bird or
a dragon has no words of its own yet), or BACKDROP with --kind backdrop (the place behind a talking character, #16: the
description says the place, "a small bakery in the morning"; a picture model takes no avoid words, so none are given); each is stripped of spaces and of commas at its ends (the description also of a full stop at its end), an empty one is left out,
and the rest are joined with ", ". --film uses the film's frozen copy, blender/style.json (the style may then be left
out). --json prints {"style", "version", "kind", "prompt", "avoid", "generator"}, generator the style's preferred fal
endpoint or null; a backdrop's has "input" in place of the last two: the input file of its FLUX.2 quote (tools/fal/README.md,
A background picture), the prompt and UPRIGHT, the size the catalogue has a price for. Exit 0 ok, 1 an empty description or a style with problems, 2 no such style.

    assemble(style, description, kind='character') -> str   the prompt, for a resolved style (style.load); kind is one
                                                 of KINDS
    clean_description(s) -> str                 the description as it goes in: no spaces, commas or full stop at its ends
    avoid(style) -> str                          the style's avoid words as printed and sent ("" for none)
Standard library only. Tested by tools/blender/test_style.py and the app's scripts/style-presets-test.ts."""
import argparse, json, os, sys

sys.dont_write_bytecode = True
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import style as styles

KINDS = ('character', 'creature', 'prop', 'backdrop')
CREATURE = 'four-legged, standing on all fours, side on, legs apart, full body, plain background'   # --kind creature's words
BACKDROP = ('an empty place with nobody in it, seen at eye level from a few steps back, the middle of the picture calm and uncluttered, '
            'soft light from one side, upright 9:16 background picture, no people, no characters, no text, no signs, no logos')
UPRIGHT = {'width': 1056, 'height': 1888}   # just under 2 megapixels, in steps of 16; near enough 1080x1920 behind a blur


def _part(s):
    """A part without spaces and commas at its ends."""
    return s.strip(' \t\n,')


def clean_description(s):
    """The description as a part: also without a full stop at its end."""
    return _part(_part(s).removesuffix('.'))


def assemble(style, description, kind='character'):
    """prompt_prefix, the description (without a full stop at its end), then the kind's suffix (CREATURE, BACKDROP or the style's),
    joined with ", "."""
    m = style['modelling']
    suffix = {'creature': CREATURE, 'backdrop': BACKDROP}.get(kind) or m[f'{kind}_suffix']
    parts = (_part(m['prompt_prefix']), clean_description(description), _part(suffix))
    return ', '.join(p for p in parts if p)


def avoid(style):
    """The style's avoid words, as printed and sent: without spaces and commas at their ends."""
    return _part(style['modelling']['avoid'])


def main():
    ap = argparse.ArgumentParser(description=__doc__.split('\n')[0], formatter_class=argparse.RawDescriptionHelpFormatter,
                                 epilog=__doc__.split('\n\n', 1)[1])
    ap.add_argument('words', nargs='+', metavar='<id | path> "<description>"',
                    help='the style (left out with --film) and the description')
    ap.add_argument('--kind', choices=KINDS, default='character', help='a character (default), a creature (four legs, '
                    'an own rig), a prop or a backdrop (the place behind a character)')
    ap.add_argument('--film', help='the film folder: its frozen style, blender/style.json')
    ap.add_argument('--json', action='store_true', help='print the style, kind, prompt, avoid words and generator as JSON')
    A = ap.parse_args()
    if len(A.words) > 2 or (len(A.words) == 1 and not A.film):
        ap.error('give the style and one description in quotes (the style may be left out with --film)')
    ref, description = (A.words if len(A.words) == 2 else (None, A.words[0]))

    try:
        style = styles.load(ref, A.film)
    except styles.NoStyle as e:
        print(e, file=sys.stderr)
        sys.exit(2)
    except styles.StyleError as e:
        print(e, file=sys.stderr)
        sys.exit(1)
    if A.film and ref and ref != style['id']:
        sys.exit(f'the film\'s style is {style["id"]}, not {ref}; leave the style out with --film')
    if not clean_description(description):
        sys.exit('the description is empty; say what it is, e.g. "a grumpy baker in an apron"')

    prompt = assemble(style, description, A.kind)
    words = '' if A.kind == 'backdrop' else avoid(style)
    if A.json and A.kind == 'backdrop':
        print(json.dumps({'style': style['id'], 'version': style['version'], 'kind': A.kind, 'prompt': prompt,
                          'input': {'prompt': prompt, 'image_size': UPRIGHT}}, ensure_ascii=False))
        return
    if A.json:
        print(json.dumps({'style': style['id'], 'version': style['version'], 'kind': A.kind, 'prompt': prompt,
                          'avoid': words, 'generator': style['modelling']['generator']}, ensure_ascii=False))
        return
    print(f'prompt: {prompt}')
    if words:
        print(f'avoid: {words}')


if __name__ == '__main__':
    main()
