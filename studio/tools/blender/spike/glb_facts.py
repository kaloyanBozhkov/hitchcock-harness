"""M0 spike (#2): the facts of a generated GLB, and a flat front picture of it. Spike code: may be thrown away.

    <python with trimesh> tools/blender/spike/glb_facts.py measure <file.glb>... [--json]
    <python with trimesh> tools/blender/spike/glb_facts.py front <file.glb> <out.png> [--size 768] [--turn DEG]

measure: triangles, manifold (watertight and consistent winding once the UV and normal seams are welded), connected
parts, the bounding box in glTF units (metres, Y up), a rough pose (T, A or other, from the arm line's angle below the
shoulders and the span against the height), and from the file's own glTF JSON: skins and their joints, animations,
morph targets (shape keys), materials, textures and their pixel sizes. Its receipt (`<stem>.fal.json`) beside it
gives the seconds and the cost.
front: an orthographic front view on white, coloured from the model's texture, with a soft light: the concept picture
an image-to-3D endpoint gets, and the preview for the experiment. --turn spins the model about Y first.
Needs trimesh, numpy, scipy, networkx and Pillow (a venv under /tmp; never the studio's). Reads nothing else."""
import argparse, json, math, os, struct, sys

import numpy as np
import trimesh
from PIL import Image, ImageFilter


def gltf_json(path):
    """The glTF JSON chunk of a .glb (the first chunk, by the spec)."""
    with open(path, 'rb') as f:
        magic, _, _ = struct.unpack('<4sII', f.read(12))
        if magic != b'glTF':
            raise ValueError(f'{path}: not a binary glTF')
        size, kind = struct.unpack('<I4s', f.read(8))
        return json.loads(f.read(size)) if kind == b'JSON' else {}


def png_size(blob):
    """(w, h) of a PNG or JPEG held in the file, else None."""
    if blob[:8] == b'\x89PNG\r\n\x1a\n':
        return struct.unpack('>II', blob[16:24])
    try:
        import io
        return Image.open(io.BytesIO(blob)).size
    except Exception:  # noqa: BLE001
        return None


def textures(path, g):
    """Each image's mime type and size, read from the GLB's binary chunk."""
    with open(path, 'rb') as f:
        data = f.read()
    size = struct.unpack('<I', data[12:16])[0]
    off = 20 + size
    bin_ = data[off + 8:] if len(data) > off + 8 else b''
    views = g.get('bufferViews', [])
    out = []
    for im in g.get('images', []):
        v = views[im['bufferView']] if 'bufferView' in im else None
        blob = bin_[v.get('byteOffset', 0):v.get('byteOffset', 0) + v['byteLength']] if v else b''
        wh = png_size(blob) if blob else None
        out.append(f'{im.get("mimeType", "?")} {wh[0]}x{wh[1]}' if wh else im.get('mimeType', im.get('uri', '?')))
    return out


def one_mesh(path):
    """The whole scene as one mesh, in the file's units, its transforms applied."""
    s = trimesh.load(path, force='scene')
    return s.to_geometry() if hasattr(s, 'to_geometry') else s.dump(concatenate=True)


def pose(v):
    """A rough pose from the vertices (Y up): the span axis is the wider of X and Z; the arm points are those past 75 %
    of the half span from the centre (past a chibi head too); a line through the arm's centre (the mean height of six slices of them by distance) gives
    the angle below horizontal, so a mitten or a sleeve does not tilt it."""
    lo, hi = v.min(0), v.max(0)
    height = hi[1] - lo[1]
    ax = 0 if hi[0] - lo[0] >= hi[2] - lo[2] else 2
    span = hi[ax] - lo[ax]
    c = (hi[ax] + lo[ax]) / 2
    d = np.abs(v[:, ax] - c)
    arms = v[(d > 0.75 * span / 2) & (v[:, 1] > lo[1] + 0.3 * height)]
    angle = None
    if len(arms) > 50:
        ad = np.abs(arms[:, ax] - c)
        edges = np.linspace(ad.min(), ad.max(), 7)
        mids = [(a + b) / 2 for a, b in zip(edges, edges[1:]) if ((ad >= a) & (ad <= b)).any()]
        ys = [arms[(ad >= a) & (ad <= b), 1].mean() for a, b in zip(edges, edges[1:]) if ((ad >= a) & (ad <= b)).any()]
        slope = np.polyfit(mids, ys, 1)[0]
        angle = round(math.degrees(math.atan(-slope)), 1)
    ratio = span / height if height else 0
    kind = ('other' if angle is None or ratio < 0.45 else 'T' if abs(angle) < 15 else 'A' if angle < 60 else 'other')
    return {'pose': kind, 'arm_angle_deg': angle, 'span_to_height': round(ratio, 2), 'span_axis': 'XYZ'[ax]}


def measure(path):
    g = gltf_json(path)
    m = one_mesh(path)
    w = m.copy()
    w.merge_vertices(merge_tex=True, merge_norm=True)
    parts = len(trimesh.graph.connected_components(w.face_adjacency, nodes=np.arange(len(w.faces)), min_len=1))
    ext = (m.bounds[1] - m.bounds[0]).round(3).tolist()
    skins = g.get('skins', [])
    morphs = sorted({n for me in g.get('meshes', []) for n in (me.get('extras') or {}).get('targetNames', [])})
    morph_n = sum(len(p.get('targets', [])) for me in g.get('meshes', []) for p in me.get('primitives', []))
    receipt = os.path.splitext(path)[0] + '.fal.json'
    r = json.load(open(receipt)) if os.path.exists(receipt) else {}
    return {
        'file': os.path.basename(path), 'mb': round(os.path.getsize(path) / 1e6, 1),
        'triangles': int(len(m.faces)), 'vertices_welded': int(len(w.vertices)),
        'watertight': bool(w.is_watertight), 'winding_consistent': bool(w.is_winding_consistent), 'parts': parts,
        'bbox_xyz': ext, 'height': ext[1], 'centre_xyz': m.bounds.mean(0).round(3).tolist(), **pose(w.vertices),
        'skins': len(skins), 'joints': sum(len(s.get('joints', [])) for s in skins),
        'joint_names': [g['nodes'][j].get('name', '') for j in (skins[0].get('joints', [])[:8] if skins else [])],
        'animations': [a.get('name', '') for a in g.get('animations', [])],
        'morph_targets': morph_n, 'morph_names': morphs[:12],
        'materials': len(g.get('materials', [])), 'textures': textures(path, g),
        'generator': g.get('asset', {}).get('generator', ''),
        'seconds': r.get('inference_s'), 'cost_usd': (r.get('cost') or {}).get('amount'), 'job_id': r.get('job_id'),
    }


def colours(m, pts, fi):
    """Each point's colour: the base-colour texture at its UV times the base-colour factor, else vertex colours, else grey."""
    v = m.visual
    mat = getattr(v, 'material', None)
    factor = np.asarray(getattr(mat, 'baseColorFactor', None) if mat is not None and getattr(mat, 'baseColorFactor', None) is not None
                        else [255, 255, 255, 255], float)[:3]
    factor = factor / 255 if factor.max() > 1 else factor
    tex = getattr(mat, 'baseColorTexture', None) or getattr(mat, 'image', None)
    uv = getattr(v, 'uv', None)
    if tex is not None and uv is not None:
        bary = trimesh.triangles.points_to_barycentric(m.triangles[fi], pts)
        p = (uv[m.faces[fi]] * bary[:, :, None]).sum(1) % 1.0
        img = np.asarray(tex.convert('RGB'), float)
        h, w = img.shape[:2]
        return img[((1 - p[:, 1]) * (h - 1)).astype(int), (p[:, 0] * (w - 1)).astype(int)] * factor
    if getattr(v, 'kind', None) == 'vertex':
        return v.vertex_colors[m.faces[fi]][:, :, :3].mean(1).astype(float)
    return np.full((len(fi), 3), 200.0) * factor


def front(path, out, size=768, turn=0.0):
    """Points sampled on the surface with their texture colour, a z-buffer, a soft light from the front left."""
    m = one_mesh(path)
    if turn:
        m.apply_transform(trimesh.transformations.rotation_matrix(math.radians(turn), [0, 1, 0]))
    n = min(4_000_000, max(1_500_000, len(m.faces) * 2))
    pts, fi = trimesh.sample.sample_surface(m, n, seed=1)
    col = colours(m, pts, fi)
    nrm = m.face_normals[fi]
    light = np.array([-0.4, 0.5, 0.75]) / np.linalg.norm([-0.4, 0.5, 0.75])
    col = np.clip(col * (0.55 + 0.45 * np.clip(nrm @ light, 0, 1))[:, None], 0, 255)
    lo, hi = m.bounds
    scale = (size * 0.9) / max(hi[0] - lo[0], hi[1] - lo[1])
    x = ((pts[:, 0] - (lo[0] + hi[0]) / 2) * scale + size / 2).astype(int)
    y = (size / 2 - (pts[:, 1] - (lo[1] + hi[1]) / 2) * scale).astype(int)
    keep = (x >= 0) & (x < size) & (y >= 0) & (y < size)
    x, y, z, col = x[keep], y[keep], pts[keep, 2], col[keep]
    order = np.argsort(z)                           # far first; the nearest written last wins
    img = np.full((size, size, 3), 255, np.uint8)
    img[y[order], x[order]] = col[order].astype(np.uint8)
    Image.fromarray(img).filter(ImageFilter.MedianFilter(3)).save(out)   # the specks of the far side, gone
    return out


def main():
    ap = argparse.ArgumentParser(description=__doc__.split('\n')[0], formatter_class=argparse.RawDescriptionHelpFormatter,
                                 epilog=__doc__.split('\n\n', 1)[1])
    sub = ap.add_subparsers(dest='command', required=True)
    p = sub.add_parser('measure')
    p.add_argument('files', nargs='+')
    p.add_argument('--json', action='store_true')
    p = sub.add_parser('front')
    p.add_argument('file')
    p.add_argument('out')
    p.add_argument('--size', type=int, default=768)
    p.add_argument('--turn', type=float, default=0.0)
    A = ap.parse_args()
    if A.command == 'front':
        print(front(A.file, A.out, A.size, A.turn))
        return
    rows = [measure(f) for f in A.files]
    if A.json:
        print(json.dumps(rows, indent=1))
        return
    for r in rows:
        print(' · '.join(f'{k} {v}' for k, v in r.items()))


if __name__ == '__main__':
    sys.exit(main())
