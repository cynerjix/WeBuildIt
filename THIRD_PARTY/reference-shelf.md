# Reference shelf and cloud library: sources and licenses

Made by `tools/build_reference_shelf.py` and `tools/build_cloud_list.py`. Exact commits are in `library/reference/index.json`
and `library/cloud/files.jsonl.gz`.

## Text that ships with the app (`library/reference/`)

Changed from the originals: markdown and links cleaned up, long pages split, pictures and link lists removed.

| Source | License |
|---|---|
| Roblox Creator Docs and API, (c) Roblox Corporation, https://github.com/Roblox/creator-docs | text CC BY 4.0, code samples MIT |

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
