# Blocky

Minecraft-like: cube heads, box limbs, pixel textures, bright flat light, stepped motion. The schema of every key is in
`tools/blender/README.md`, Styles.

- **The look**: low-poly voxel models with pixel-art textures kept crisp (`texture_filter` `Closest`), flat matte
  surfaces with no gloss, one sun and a sky-blue world with hard shadows that keep their colour (`fill_ratio` 0.75, v3).
- **Choose it** for a playful, game-like film, for stories told with simple shapes, and when models should be cheap to
  make (15000 triangles at most).
- **Proportions**: `head_to_height` 0.25 (v2; it was 0.33 in v1): what Tripo and Meshy make in this style, measured by
  the import (#10) at 0.245. The import checks a model within 25 % of it. Films frozen in v1 keep 0.33.
- **Motion**: stepped keys (`CONSTANT`) on twos, a bouncy walk: it reads like stop-motion.
- **Rig**: `rigid_parts`. Box limbs move as whole parts, with no skin weights.
- **Lip-sync**: `shapes` on a 2D mouth (`texture`): five images (v4), `closed` (A, X), `half` (B, G), `wide` (C, H), `open` (D)
  and `round` (E, F), timed to the words by Rhubarb, or by the loudness where there is none (then only `closed`, `half` and `open`), drawn as pixel art (16 x 8, `Closest`) on a hard-edged card in the model's skin colour (`tools/blender/face.py`).
  The blink: a hard-edged lid over each painted eye, a 1-row dark bar across it.
  A model with viseme or ARKit keys of its own speaks with them instead (`face.py`'s shape-key route).
- **v4** adds the `wide` and the `round` mouth; before, there were three images, which followed the loudness and flapped. A
  character made before v4 fits a v4 film and keeps its three until `face.py` runs on it again (`tools/blender/README.md`,
  A newer mouth for a character).
- **v3** changes only the look (`fill_ratio`, it was 0.5; `saturation` 1.0, it was 1.1; `white_balance` 0.4; finals at 16
  samples): a model made in v2 is as good in it.
- **Sample stills**: [look.jpg](look.jpg), the test baker at 1080p on the Mac, talking, at rest and turned.
