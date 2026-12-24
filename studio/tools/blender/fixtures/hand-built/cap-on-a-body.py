"""A flat cap for a body the Modeler did not build (a generated one, a file; hand_built.py --body, --extra): what the
recipe's "bring the body in" is followed by. Worth copying:
- its places come from the body itself, read off its own vertices, since the guide's parts are not what stands there;
- the cap is one piece that sits on the head alone and is sunk into it, so it moves with the head;
- it covers the top of the head, so little of the height is the cap's: the whole figure, cap and all, is scaled to the height again."""
COLOURS.update({'Cap': (0.30, 0.25, 0.20)})
body = bpy.data.objects['body']
points = [body.matrix_world @ v.co for v in body.data.vertices]
tall = max(p.z for p in points)
crown = [p for p in points if p.z > 0.86 * tall]
left, right, front, back = min(p.x for p in crown), max(p.x for p in crown), min(p.y for p in crown), max(p.y for p in crown)
shape = 'box' if GUIDE['path'] == 'A' else 'ellipsoid'
middle, wide, deep = ((left + right) / 2, (front + back) / 2), right - left, back - front
part('cap', shape, (*middle, 0.965 * tall), (1.12 * wide, 1.12 * deep, 0.09 * tall), 'Cap', fuse=False)
part('cap.peak', shape, (middle[0], front - 0.03 * tall, 0.945 * tall), (0.8 * wide, 0.14 * tall, 0.025 * tall), 'Cap', fuse=False)
