# Reference shelf and cloud library: sources and licenses

Made by `tools/build_reference_shelf.py` and `tools/build_cloud_list.py`. Exact commits are in `library/reference/index.json`
and `library/cloud/files.jsonl.gz`.

## Text that ships with the app (`library/reference/`)

Changed from the originals: markdown and links cleaned up, long pages split, pictures and link lists removed.

| Source | License |
|---|---|
| Roblox Creator Docs and API, (c) Roblox Corporation, https://github.com/Roblox/creator-docs | text CC BY 4.0, code samples MIT |
| LihFolk Vault V2, (c) 2026 LihFolk, https://github.com/lihfolk-cy/v2-vault | CC BY 4.0 |
| Roblox Dev Vault by HydraStomper, https://github.com/HydraStomper/roblox-dev-vault-public | notes CC BY 4.0, code MIT |
| Game-dev vault, (c) zawarudoovaheaven, https://github.com/zawarudoovaheaven/gamedev-vault | CC BY 4.0 |
| Incremental games analysis by jmyoon1, https://github.com/jmyoon1/awesome-incremental-games-analysis | CC BY 4.0 |
| Game Design knowledge base, (c) 2026 Filippo De Pretto, https://github.com/filnik/game-design | MIT |
| Roblox Luau Reference, (c) 2026 Nathan (OnaticDev), https://github.com/OnaticDev/Roblox-Luau-Reference | MIT |
| Roblox VFX and animation, (c) 2026 the roblox-vfx-animation contributors (KanzeroG), https://github.com/KanzeroG/roblox-vfx-animation | MIT |
| RoClicks skills, (c) 2026 RoClicks, https://github.com/zriptic/roclicks-skills | MIT |
| R6 animation notes, (c) 2026 Xyzin, https://github.com/XyzinNyan/Xyzins-R6-Animation-skill | MIT |
| RoDesigner Roblox skills, (c) 2026 JoCoding-Inc, https://github.com/RoDesignerAI/roblox-skills | MIT |
| Combat VFX timing, (c) 2026 lazyboy1234, https://github.com/lazyboy1234/roblox-vfx | MIT |
| Model and motion skills, (c) 2026 Flowerpotqq, https://github.com/Flowerpotqq/Flowrpot-Roblox-Skills | MIT |
| Roblox VFX Skill, (c) 2026 Roblox VFX Skill contributors, https://github.com/TwitchFizzyyyz/roblox-vfx-skill | MIT |
| Mobile UI skills, (c) 2026 16kfrosty123-eng, https://github.com/16kfrosty123-eng/roblox-mobile-ui-skills | MIT |
| Roblox skills, (c) 2026 SkidderPROMAX, https://github.com/SkidderPROMAX/roblox-skills | MIT |
| Roblox Gamesmith, (c) 2026 Roblox Gamesmith contributors, https://github.com/ishsharm0/roblox-gamesmith | MIT |
| Blender import kit, (c) 2026 HonzaVCX, https://github.com/HonzaVCX/roblox-blender-import-kit | MIT |
| R6 motion and scenes, (c) 2026 Temicide, https://github.com/Temicide/r6-cinematic | MIT |
| Roblox Pro Skills, (c) 2026 asdgjklnbl, https://github.com/asdgjklnbl/roblox-pro-skills | MIT |
| EasyVFX notes, (c) 2026 VuxSussy, https://github.com/VuxSussy/EasyVFX | MIT |
| Roblox AI VFX, (c) dan-calin, https://github.com/dan-calin/roblox-ai-vfx | MIT |
| wakuVFX notes, (c) Waku Worldwide, https://github.com/retrospec13/waku-vfx-roblox | MIT |
| Fire and wind skills, (c) 2026 Sncwwy, https://github.com/Sncwwy/Roblox-AI-Development-Skills | MIT |
| gamestack, (c) 2026 Arcos Labs, https://github.com/rondorkerin/gamestack | MIT |
| Lessons from shipped games, (c) 2026 rodrigo-guerraa, https://github.com/rodrigo-guerraa/roblox-hub | MIT |
| Thumbnail findings, (c) 2026 Intelfy, https://github.com/Intelfy-Co/virality-skills | MIT |

CC BY 4.0: https://creativecommons.org/licenses/by/4.0/

## Files that stay on GitHub (only a list ships)

Pictures are references to look at, never to copy into a game. 3D models are CC0: KayKit by Kay Lousberg (www.kaylousberg.com) and
Quaternius (quaternius.com, through https://github.com/trebeljahr/quaternius-showcase). Two sets need a credit line in a game that uses
them: "Ichoris Asset Pack" by NfntyExpanson (CC BY 4.0, https://github.com/NfntyExpanson/Ichoris-Asset-Pack, scale unchanged) and the
dungeon packs from packsmith, (c) 2026 maku85 (MIT, https://github.com/maku85/packsmith). Every other source is named with its license
in the list itself.

## Code that ships with the app

`library/kits/immersive-ui/ImmersiveUI.luau`: 3D menu module, (c) 2026 momentumcash, https://github.com/momentumcash/3d-ui-pack, MIT (license beside it).
`library/kits/roblox-vfx/`: effect player and six examples, (c) 2026 Roblox VFX Skill contributors, MIT (license beside it). Its textures stay on GitHub.
`library/kits/waku-vfx/`: 14 effects, (c) Waku Worldwide, https://github.com/retrospec13/waku-vfx-roblox. Code MIT, its textures (already on Roblox) CC BY 4.0,
so a game that uses it needs the credit line the app writes to `vault/credits.md`. Trailers and preview clips are only looked at, never shipped.

## Not shipped

Brancusi (https://github.com/6xvl/brancusi, PolyForm Strict 1.0.0 with extra permissions) may be used, and what it makes may be sold,
but the skill may not be passed on. Only names and checksums are here (`library/brancusi.json`); Setup downloads it from the author to one PC.

## MIT License text for the MIT sources above

Permission is hereby granted, free of charge, to any person obtaining a copy
of this software and associated documentation files (the "Software"), to deal
in the Software without restriction, including without limitation the rights
to use, copy, modify, merge, publish, distribute, sublicense, and/or sell
copies of the Software, and to permit persons to whom the Software is
furnished to do so, subject to the following conditions:

The above copyright notice and this permission notice shall be included in all
copies or substantial portions of the Software.

THE SOFTWARE IS PROVIDED "AS IS", WITHOUT WARRANTY OF ANY KIND, EXPRESS OR
IMPLIED, INCLUDING BUT NOT LIMITED TO THE WARRANTIES OF MERCHANTABILITY,
FITNESS FOR A PARTICULAR PURPOSE AND NONINFRINGEMENT. IN NO EVENT SHALL THE
AUTHORS OR COPYRIGHT HOLDERS BE LIABLE FOR ANY CLAIM, DAMAGES OR OTHER
LIABILITY, WHETHER IN AN ACTION OF CONTRACT, TORT OR OTHERWISE, ARISING FROM,
OUT OF OR IN CONNECTION WITH THE SOFTWARE OR THE USE OR OTHER DEALINGS IN THE
SOFTWARE.
