# Blender render backend — owner decisions (2026-12-20)

Repo: /workspace/group/hitchcock-harness (fork kaloyanBozhkov/hitchcock-harness; upstream tokenosopher/hitchcock-harness). Branch main, clean.

## Goal
Make 3D-rendered films with Blender, driven by Blender MCP (Alma builds scenes/characters via MCP on the owner's Mac), in the SAME pipeline flow as the Higgsfield video-gen films (story → script lock → cast/locations → voices → previz → "Go for the video?" → takes → redos → edit → finish → sound → master → release). Higgsfield stays the default and must keep working unchanged.

## Decisions
1. Backend selectable per film (and ideally per scene): higgsfield | blender. Follow the Muse Video 2 precedent (task page + 13 Services section; default unchanged).
2. Owner hardware: Apple M4 Max, 32 GB RAM. Blender + Blender MCP (ahujasid/mcp-for-blender, `uvx blender-mcp`) run on the Mac; Alma uses the MCP at runtime.
3. Characters: BOTH generated from prompts (MCP generate_3d: Hyper3D Rodin / Tripo / Meshy / Hunyuan3D, or assets from Poly Haven / Sketchfab / Poly Pizza) AND user-supplied models (.blend/.fbx/.glb). Rigging: BOTH already-rigged models AND auto-rigging of unrigged ones.
4. Look: stylised, EEVEE. The STYLE must be selectable/definable per film — e.g. "cute", "Minecraft-like blocky", others — and drive modelling prompts, materials, lighting, render settings, animation feel. Think style presets/blueprints (data files) that users can add.
5. Lip-sync REQUIRED in v1, style-dependent: blocky character with a rectangle mouth needs simple open/close or a few mouth shapes (texture/shape swap); mouth-shaped characters need viseme-level sync (e.g. phonemes → visemes → shape keys). Dialogue audio comes from the existing TTS voice tooling (tools/voices/record.py).
6. Keep the "Go for the video?" approval for Blender films (cost €0, but guards render time).
7. Final renders headless through studio/tools/previz/blender_run.py (slots + memory gate); MCP for interactive building only.
8. v1 target: one film, 2–3 scenes, 1–2 characters, prompt → Blender render → edit → master in the existing flow. Then: own-model library polish, Blender redos/retakes, more styles.

## Process
Plan first, then GitHub issues on the fork (kaloyanBozhkov/hitchcock-harness) via GitHub Project Manager. No implementation yet. Don't install deps in the sandbox inside this repo (folder is shared live with the Mac; Linux node_modules/.venv would clobber the Mac's).
