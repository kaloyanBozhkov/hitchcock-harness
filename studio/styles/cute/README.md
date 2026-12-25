# Cute

Smooth and cute: a big round head about a third of the height, soft pastel toon shading with an ink outline, gentle
light, a 2D mouth that speaks every sound. The schema of every key is in `tools/blender/README.md`, Styles.

- **The look**: rounded cartoon models (a big round head, about 3 heads tall), two-band toon shading with a lilac
  shadow tint and a soft rim, an ink outline, one large soft key and a bright pastel world. White cloth reads white beside
  the skin (`white_balance` 0.7, v3), and a painted eye gets two small lights.
- **Choose it** for warm, funny or gentle films, and for characters whose faces carry the scene.
- **Proportions**: `head_to_height` 0.30 (v2; it was 0.45 in v1), about 3 heads tall, so the rig can bend it. The
  prompt names the body's parts (child-like proportions, a slightly large head on a distinct neck, shoulders, chest,
  waist and hips, two long separate legs, fitted clothes), and `avoid` keeps out an apron, a skirt, a dress, a robe, a
  long coat, a cape, tiny or short legs, and an egg- or ball-shaped body. Why: v1's chibis (a head about half the
  height, a tiny torso, an apron over short legs) failed every rig path at the hips when seated, kneeling or walking
  (#12, #34, #72); the cloth over the legs rides the thighs and the short torso stretches above them. Asked for "a big
  round head", Tripo made the head the body (#75). The import checks a model within 25 % of 0.30. Films frozen in v1
  keep 0.45 and its prompt.
- **Motion**: smooth keys (`BEZIER`), a lively idle and a bouncy walk.
- **Rig**: `auto_weights`. The smooth body is skinned to its bones.
- **Lip-sync**: `visemes` on a 2D mouth (`texture`): nine images, one per Rhubarb cue (`a` … `h`, `x`). Generated models
  are asked for a closed mouth, so the mouth card speaks for them; a model with viseme keys of its own uses them instead.
  The images are smooth art (256 x 128, `Linear`, the ink line in the outline's colour) on a card feathered at its edge,
  over the face's own colours behind the card, the painted mouth filled with the skin around it (`tools/blender/face.py`).
  The blink: a feathered lid over each painted eye, a downward arc in the ink colour.
- **The mouth's size** (v4): `mouth_width` 0.29 of the head's width, where v3 had 0.22: it reads on a phone, and at rest it is
  about as small as before. A character made before v4 fits a v4 film and keeps its smaller mouth until `face.py` runs on it
  again (`tools/blender/README.md`, A newer mouth for a character).
- **v3** changes only the look (`saturation` 0.95, it was 1.05; `white_balance`; finals at 16 samples): a model made in v2
  is as good in it.
- **Sample stills**: [look.jpg](look.jpg), the test baker at 1080p on the Mac, talking, at rest and with its eyes closed.
