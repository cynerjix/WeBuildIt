# Performance budget (phones first)

Many players are on phones and cheap devices. If it runs well there it runs well everywhere.
The numbers are enforced by `tools/quality_audit.luau` (testers run it in Studio). Change both together.

| what | budget | why |
|---|---|---|
| parts in Workspace (no characters) | 15,000 | draw calls + memory |
| unanchored (physics) parts | 300 | physics cost every frame |
| unique meshes | 250 | memory |
| unique textures/decals | 150 | memory, load time |
| lights / lights with shadows | 40 / 6 | shadows are very expensive on phones |
| total particle Rate (enabled) | 600 | overdraw, phone GPUs |
| semi-transparent parts | 800 | overdraw |
| one model | ≤ 20k triangles (hero), ≤ 5k (props) | Blender pipeline checks this |
| UI button | ≥ 44×44 px on a 667×375 phone | thumbs |
| UI text | ≥ 14 px on that phone (or TextScaled) | readability |
| StreamingEnabled | on | load time + memory |
| DepthOfField | cutscenes only | heavy on phones |

Also: reuse meshes (one mesh + many copies is cheap), weld + anchor decoration, turn off CastShadow on small
props, CanTouch/CanQuery off for decoration, pool projectiles/VFX instead of creating new ones.
