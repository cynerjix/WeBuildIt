"""Builds four knowledge packs for the Library (library/knowledge-seed/):

  roblox-dev-2026-12      Roblox development handbook (security, remotes, data, purchases, performance, mobile UI, safety rules)
  blender-roblox-2026-12  Blender for Roblox (export settings, mesh/texture/rig limits, PBR, cages, animation, kits, Blender MCP)
  figma-roblox-2026-12    Figma for Roblox UI (Figma MCP, mapping auto layout to Roblox, scaling, 9-slice, import tools)
  game-design-2026-12     Game design (core loops, onboarding, KPIs, live ops, economy, monetization on Roblox, game feel)

Research done on 2026-12-02, mostly from Roblox's Creator Documentation, plus Figma's developer docs, Unity's economy
guides, the Roblox DevForum and other named sources. Everything is paraphrased. Facts carry their sources and the status
"observed"; advice and checklists are "inferred" (our reading) so helpers can tell them apart.
Pages link across packs with "<pack id>:<key>"; each pack lists the packs it links into under "requires".

    python tools/build_dev_packs.py
"""
import json
from pathlib import Path

ACCESSED = "2026-12-02"
OUT = Path(__file__).resolve().parent.parent / "library" / "knowledge-seed"

S = {  # sources
    # Roblox: scripting, data, monetization, performance
    "rb_sec": ("Roblox Creator Docs: Security tactics", "https://create.roblox.com/docs/scripting/security/security-tactics"),
    "rb_ure": ("Roblox Creator Docs: UnreliableRemoteEvent", "https://create.roblox.com/docs/reference/engine/classes/UnreliableRemoteEvent.md"),
    "rb_re": ("Roblox Creator Docs: RemoteEvent", "https://create.roblox.com/docs/en-us/reference/engine/classes/RemoteEvent.md"),
    "rb_api_ure": ("Roblox API reference mirror: UnreliableRemoteEvent (rate limits)", "https://robloxapi.github.io/ref/class/UnreliableRemoteEvent.html"),
    "df_ure": ("DevForum: Introducing UnreliableRemoteEvents", "https://devforum.roblox.com/t/introducing-unreliableremoteevents/2724155?page=12"),
    "rb_ds": ("Roblox Creator Docs: Data store error codes and limits", "https://create.roblox.com/docs/cloud-services/data-stores/error-codes-and-limits.md"),
    "df_ds_ext": ("DevForum: Extended Services for Data Stores", "https://devforum.roblox.com/t/extended-services-for-data-stores-is-now-available/4504347"),
    "ps_forum": ("DevForum: ProfileStore", "https://devforum.roblox.com/t/profilestore/3190543"),
    "ps_git": ("GitHub: MadStudioRoblox ProfileStore", "https://github.com/ISFOR1/ProfileStore"),
    "ps_dev": ("ProfileStore docs: Developer Products", "https://madstudioroblox.github.io/ProfileStore/devproducts"),
    "df_lock": ("DevForum: Session locking explained", "https://devforum.roblox.com/t/session-locking-explained-datastore/846799/1"),
    "df_ps_steal": ("DevForum: ProfileService thread (session steal timeout)", "https://devforum.roblox.com/t/save-your-player-data-with-profileservice-datastore-module/667805"),
    "rb_dp": ("Roblox Creator Docs: Developer products", "https://create.roblox.com/docs/production/monetization/developer-products"),
    "rb_dp_price": ("Roblox Creator Docs: Developer products (price range)", "https://create.roblox.com/docs/en-us/production/monetization/developer-products"),
    "df_receipt": ("DevForum: Fix the 'ProcessReceipt needs a fix' banner", "https://devforum.roblox.com/t/fix-the-processreceipt-needs-a-fix-banner-and-sell-your-products-outside-your-game/4910527"),
    "df_npy": ("DevForum: NotProcessedYet and escrow", "https://devforum.roblox.com/t/notprocessedyet-taking-robux-from-users/3237430"),
    "rb_ms": ("Roblox Creator Docs: Memory stores", "https://create.roblox.com/docs/cloud-services/memorystores"),
    "rb_ms2": ("Roblox Creator Docs: Memory stores (overview)", "https://create.roblox.com/docs/scripting/data/memory-stores"),
    "rb_ms_api": ("Roblox Creator Docs: MemoryStoreService", "https://create.roblox.com/docs/en-us/reference/engine/classes/MemoryStoreService.md"),
    "rb_perf": ("Roblox Creator Docs: Design for performance", "https://create.roblox.com/docs/performance-optimization/design"),
    "rb_perf_md": ("Roblox Creator Docs: Design for performance (budgets)", "https://create.roblox.com/docs/en-us/performance-optimization/design"),
    "rb_perf_pkg": ("Roblox Creator Docs: Design for performance (packages)", "https://create.roblox.com/docs/performance-optimization/design.md"),
    "rb_slim": ("Roblox Creator Docs: SLIM", "https://create.roblox.com/docs/workspace/streaming/slim"),
    "rb_mem": ("Roblox Creator Docs: Memory consumption", "https://create.roblox.com/docs/projects/performance-optimization/memory"),
    "rb_par": ("Roblox Creator Docs: Parallel Luau", "https://create.roblox.com/docs/scripting/multithreading.md"),
    "df_par": ("DevForum: Full release of Parallel Luau V1 (batching advice)", "https://devforum.roblox.com/t/full-release-of-parallel-luau-v1/1836187?page=6"),
    "rb_insets": ("Roblox Creator Docs: ScreenInsets", "https://create.roblox.com/docs/en-us/reference/engine/enums/ScreenInsets.md"),
    "rb_containers": ("Roblox Creator Docs: On-screen UI containers", "https://create.roblox.com/docs/en-us/ui/on-screen-containers.md"),
    "rb_inset_api": ("Roblox Creator Docs: GuiService insets", "https://create.roblox.com/docs/reference/engine/classes/GuiService/GetGuiInset"),
    "rb_xplat": ("Roblox Creator Docs: Position and size UI objects (cross-platform)", "https://create.roblox.com/docs/ui/cross-platform-design"),
    "rb_anim_pri": ("Roblox Creator Docs: AnimationPriority", "https://create.roblox.com/docs/zh-tw/reference/engine/enums/AnimationPriority"),
    "rb_anim_pri2": ("Roblox Creator Docs: AnimationPriority (Core is for Roblox defaults)", "https://create.roblox.com/docs/id-id/reference/engine/enums/AnimationPriority"),
    "rb_track": ("Roblox Creator Docs: AnimationTrack", "https://create.roblox.com/docs/reference/engine/classes/AnimationTrack.md"),
    "df_anim_repl": ("DevForum: Animation engine runtime changes (priority replication)", "https://devforum.roblox.com/t/animation-engine-runtime-changes-and-fixes/1320674?page=3"),
    "df_age": ("DevForum: Age checks to access chat, Team Create and links", "https://devforum.roblox.com/t/age-checks-to-access-chat-studio-team-create-and-links-on-roblox/4079702"),
    "df_age_road": ("DevForum: Age check to chat fast-follow roadmap (Mar 2026)", "https://devforum.roblox.com/t/march-26-2026-an-update-on-our-age-check-to-chat-fast-follow-roadmap/4539685"),
    "rb_age_news": ("Roblox newsroom: Facial age checks now required to chat", "https://about.roblox.com/newsroom/2026/01/roblox-age-checks-required-to-chat"),
    "rb_kids": ("Roblox newsroom: Roblox Kids and Select accounts", "https://about.roblox.com/newsroom/2026/05/what-families-should-know-roblox-kids-select"),
    "sw_kids": ("Simply Wall St: Roblox Kids/Select content label limits", "https://simplywall.st/ko/stocks/de/media/fra-ro7/roblox-shares"),
    "tc_age": ("TechCrunch: Roblox requires age checks to chat globally", "https://techcrunch.com/2026/01/07/roblox-now-requires-all-users-globally-to-complete-age-checks-to-access-chat/"),
    "mcp_studio": ("3D AI Studio: Roblox Studio's built-in MCP server (2026 guide)", "https://www.3daistudio.com/3d-generator-ai-comparison-alternatives-guide/roblox-mcp"),
    "sfxmint": ("mcpservers.org: SFXMint MCP server (free CC0 sound effects)", "https://mcpservers.org/de/servers/flreey/sfxmint-mcp"),
    "sfxmint_glama": ("Glama: SFXMint sounds connector", "https://images.glama.ai/mcp/connectors/com.sfxmint/sounds"),
    # Blender / 3D
    "rb_export": ("Roblox Creator Docs: Export settings (Blender/Maya)", "https://create.roblox.com/docs/art/modeling/export-requirements.md"),
    "rb_export_th": ("Roblox Creator Docs: Export settings (Bake Animation note)", "https://create.roblox.com/docs/th-th/art/modeling/export-requirements"),
    "rb_artists": ("Roblox Creator Docs: Onboarding for artists", "https://create.roblox.com/docs/vi-vn/onboarding/artists"),
    "rb_artists_anim": ("Roblox Creator Docs: Onboarding for artists (animation)", "https://create.roblox.com/docs/ja-jp/onboarding/artists"),
    "rb_meshreq": ("Roblox Creator Docs: General mesh specifications", "https://create.roblox.com/docs/building-and-visuals/external-modeling/mesh-requirements"),
    "rb_pbr": ("Roblox Creator Docs: PBR textures (SurfaceAppearance)", "https://create.roblox.com/docs/art/modeling/surface-appearance.md"),
    "rb_pbr_ja": ("Roblox Creator Docs: PBR textures (maps and runtime)", "https://create.roblox.com/docs/ja-jp/art/modeling/surface-appearance"),
    "rb_texspec": ("Roblox Creator Docs: Texture specifications", "https://create.roblox.com/docs/en-us/art/modeling/texture-specifications.md"),
    "rb_texspec2": ("Roblox Creator Docs: Texture specifications (normal map format)", "https://create.roblox.com/docs/art/modeling/texture-specifications.md"),
    "rb_bodies_export": ("Roblox Creator Docs: Export character bodies", "https://create.roblox.com/docs/avatar/character-bodies/export"),
    "df_rigplugin": ("DevForum: Blender rig exporter/animation importer", "https://devforum.roblox.com/t/blender-rig-exporteranimation-importer/34729"),
    "df_rigplugin_ver": ("DevForum: Blender rig exporter thread (Blender version support)", "https://devforum.roblox.com/t/blender-rig-exporteranimation-importer/34729/1807"),
    "meshy_rbx": ("Meshy: 3D model for Roblox workflow (glTF/FBX/OBJ)", "https://www.meshy.ai/tutorials/3d-model-for-roblox-workflow"),
    "tripo_mod": ("Tripo: Modular 3D assets for games", "https://www.tripo3d.ai/blog/modular-3d-assets-for-games"),
    "tripo_atlas": ("Tripo: Atlas textures for performance-friendly assets", "https://www.tripo3d.ai/blog/explore/atlas-textures-for-performance-friendly-marketplace-assets"),
    "texel": ("Medium: What is texel density and why it matters", "https://medium.com/@ilkyal3d/what-is-texel-density-and-why-is-it-important-why-does-uv-packing-matter-in-game-development-197d2e6de85a"),
    "bmcp": ("GitHub: ahujasid blender-mcp / mcp-for-blender README", "https://raw.githubusercontent.com/ahujasid/blender-mcp/HEAD/README.md"),
    "bmcp_meshy": ("Meshy: Blender MCP guide", "https://www.meshy.ai/tutorials/blender-mcp-guide"),
    "bmcp_honest": ("MindStudio: Claude + Blender MCP, what it can and can't do", "https://www.mindstudio.ai/blog/claude-blender-mcp-real-world-performance"),
    # Figma / UI
    "fg_tools": ("Figma developer docs: MCP server tools and prompts", "https://developers.figma.com/docs/figma-mcp-server/tools-and-prompts"),
    "fg_conn": ("Claude connector: Figma", "https://claude.com/connectors/figma-8ef5e4"),
    "fg_guide": ("GitHub: Figma MCP server guide", "https://raw.githubusercontent.com/figma/mcp-server-guide/HEAD/README.md"),
    "fg_ctx": ("Figma: Contextual AI coding (Dev Mode, MCP, Code Connect)", "https://www.figma.com/resource-library/contextual-ai-coding/"),
    "fg_help": ("Figma Help: Guide to the Figma MCP server", "https://help.figma.com/hc/en-us/articles/35280968300439"),
    "fg_skill": ("Skills Directory: figma-to-roblox-ui skill", "https://www.skillsdirectory.com/skills/xtrair-figma-to-roblox-ui-figma-to-roblox-ui"),
    "fg_skill2": ("Skills Directory: figma-to-roblox-ui (Scale-only rules)", "https://www.skillsdirectory.com/skills/xtrair-figma-to-roblox-ui"),
    "figblox": ("GitHub: figblox, a Figma to Roblox converter", "https://github.com/lopi-py/figblox"),
    "df_figtag": ("DevForum: Figma tag (import plugins)", "https://devforum.roblox.com/tag/figma"),
    "df_uilint": ("DevForum: UILint v2, import Figma UI into Studio", "https://devforum.roblox.com/t/plugin-uilint-v2-import-figma-ui-into-roblox-studio/4765869"),
    "df_guiforge": ("DevForum: GuiForge, Roblox UI editor/Figma export", "https://devforum.roblox.com/t/guiforge-roblox-ui-editorfigma-export/4834077"),
    "df_figsucks": ("DevForum: Importing UI from Figma (offset then convert)", "https://devforum.roblox.com/t/importing-ui-from-figma-sucks/3381689"),
    "rb_listflex": ("Roblox Creator Docs: List and flex layouts", "https://create.roblox.com/docs/en-us/ui/list-flex-layouts.md"),
    "rb_9slice": ("Roblox Creator Docs: UI 9-slice design", "https://create.roblox.com/docs/en-us/ui/9-slice.md"),
    "rb_9slice2": ("Roblox Creator Docs: UI 9-slice design (editor)", "https://create.roblox.com/docs/ui/9-slice"),
    "rb_sizemod": ("Roblox Creator Docs: Size modifiers and constraints", "https://create.roblox.com/docs/ui/size-modifiers"),
    "df_uitips": ("DevForum: Designing UI, tips and best practices (Roblox Engine UI team)", "https://devforum.roblox.com/t/3074034"),
    "df_scale": ("DevForum: UI scaling best practices discussion", "https://devforum.roblox.com/t/specific-details-about-ui-scaling-best-practices/3888004"),
    "rb_adaptive": ("Roblox Creator Docs: Adaptive design guidelines", "https://create.roblox.com/docs/production/publishing/adaptive-design"),
    # Game design
    "gd_hub": ("Roblox Creator Docs: Design games on Roblox", "https://create.roblox.com/docs/production/game-design.md"),
    "gd_loop": ("Roblox Creator Docs: Core loops", "https://create.roblox.com/docs/en-us/production/game-design/core-loops"),
    "gd_onb": ("Roblox Creator Docs: Onboarding", "https://create.roblox.com/docs/production/game-design/onboarding.md"),
    "gd_onbtech": ("Roblox Creator Docs: Onboarding techniques", "https://create.roblox.com/docs/en-us/production/game-design/onboarding-techniques"),
    "gd_strat": ("Roblox Creator Docs: Strategies for success (KPIs)", "https://create.roblox.com/docs/get-started/strategies.md"),
    "gd_analytics": ("Roblox Creator Docs: Analytics", "https://create.roblox.com/docs/production/analytics.md"),
    "gd_an_start": ("Roblox Creator Docs: Get started with analytics", "https://create.roblox.com/docs/en-us/production/analytics/get-started.md"),
    "gd_dash": ("Roblox Creator Docs: Analytics dashboard", "https://create.roblox.com/docs/production/analytics/analytics-dashboard"),
    "gd_essentials": ("Roblox Creator Docs: Analyze and experiment", "https://create.roblox.com/docs/production/game-design/analytics-essentials"),
    "gd_liveops": ("Roblox Creator Docs: LiveOps essentials", "https://create.roblox.com/docs/production/game-design/liveops-essentials"),
    "gd_liveops_zh": ("Roblox Creator Docs: LiveOps essentials (developer wellbeing)", "https://create.roblox.com/docs/zh-cn/production/game-design/liveops-essentials"),
    "gd_content": ("Roblox Creator Docs: Content updates", "https://create.roblox.com/docs/production/game-design/content-updates"),
    "gd_content_en": ("Roblox Creator Docs: Content updates (don't let it be consumed at once)", "https://create.roblox.com/docs/en-us/production/game-design/content-updates"),
    "gd_content_fr": ("Roblox Creator Docs: Content updates (keep cadence work under 3 weeks)", "https://create.roblox.com/docs/fr-fr/production/game-design/content-updates"),
    "gd_liveplan": ("Roblox Creator Docs: LiveOps planning", "https://create.roblox.com/docs/production/game-design/liveops-planning.md"),
    "gd_econ": ("Roblox Creator Docs: Balance virtual economies", "https://create.roblox.com/docs/production/game-design/balance-virtual-economies"),
    "gd_econ_md": ("Roblox Creator Docs: Balance virtual economies (Experiments and Configs)", "https://create.roblox.com/docs/en-us/production/game-design/balance-virtual-economies.md"),
    "gd_econev": ("Roblox Creator Docs: Economy events", "https://create.roblox.com/docs/en-us/production/analytics/economy-events"),
    "gd_econev2": ("Roblox Creator Docs: Economy events (sources minus sinks)", "https://create.roblox.com/docs/production/analytics/economy-events.md"),
    "unity_econ": ("Unity: Game economy design guide", "https://unity.com/resources/game-economy-design-guide"),
    "unity_econ2": ("Unity: Building a balanced game economy (part 2)", "https://unity.com/en/how-to/building-game-economy-guide-part-2"),
    "gd_monet_ko": ("Roblox Creator Docs: Monetization strategies (tourists and locals)", "https://create.roblox.com/docs/ko-kr/production/monetization"),
    "feel_survey": ("Pichlmair & Johansen: Designing Game Feel, a survey", "https://ar5iv.arxiv.org/html/2011.09201"),
    "feel_itch": ("itch.io: Making a game feel juicy with simple effects", "https://itch.io/blog/1059831/making-a-game-feel-juicy-with-simple-effects"),
    "feel_ga": ("GameAnalytics: Squeezing more juice out of your game design", "https://www.gameanalytics.com/blog/squeezing-more-juice-out-of-your-game-design"),
    "feel_gd": ("Game Developer: Squeezing more juice (match juice to core gameplay)", "https://gamedeveloper.com/design/squeezing-more-juice-out-of-your-game-design-"),
    "feel_hitstop": ("Melee juice notes: hit stop, camera kick", "https://ca.linkedin.com/in/slabbe96"),
}


def src(*keys):
    return [{"title": S[k][0], "url": S[k][1], "accessed": ACCESSED} for k in keys]


class Pack:
    def __init__(self, pid, title, books, requires=()):
        self.pid, self.title, self.requires = pid, title, list(requires)
        self.books = [{"key": k, "title": t, "meta": {"pack": pid, "shelf": "handbook"}} for k, t in books]
        self.entries, self.links = [], []

    def entry(self, key, book, title, summary, body, category, status, sources, kind="report", tags=()):
        self.entries.append({"key": key, "book": book, "title": title, "summary": summary, "body": body.strip(),
                             "category": category, "status": status, "kind": kind, "scope": "global",
                             "sources": sources, "tags": [self.pid, *tags]})

    def link(self, a, b, kind="related"):
        self.links.append([a, b, kind])

    def write(self):
        pack = {"id": self.pid, "version": 1, "title": self.title, "researched": ACCESSED, "requires": self.requires,
                "books": self.books, "entries": self.entries, "links": self.links}
        out = OUT / f"{self.pid}.json"
        out.write_text(json.dumps(pack, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")
        print(f"{self.pid}: {len(self.entries)} entries, {len(self.books)} books, {len(self.links)} links")


# ======================================================================== Roblox development
RD = "roblox-dev-2026-12"
rd = Pack(RD, "Roblox development handbook (Dec 2026)",
          [(RD, "Roblox development handbook (Dec 2026)"), ("rd-security", "Roblox: security and networking"),
           ("rd-data", "Roblox: saving data and purchases"), ("rd-runtime", "Roblox: performance, UI and animation"),
           ("rd-platform", "Roblox: platform rules and tools (2026)")])

rd.entry("rd-never-trust-client", "rd-security", "Never trust the client: the server decides",
         "Exploiters control everything on their own device; every rule that matters runs or is checked on the server.",
         """
**What Roblox's docs say:**
- Any value a client sends can be faked; any check that only runs on the client will eventually be bypassed.
- Exploiters can read (decompile) every LocalScript and replicated ModuleScript, own their character's physics and loose parts, and change local code.
- They can fire RemoteEvents/RemoteFunctions as often as they like with any arguments. Only the first argument on the server (the Player) is trustworthy, because the engine fills it in.
- They can trigger Touched and ProximityPrompt events from any distance and at any rate, so the server must check range and frequency itself.
- The client draws the world and sends input; the server checks the request, runs it, updates the real state and replicates it.
- Check that an action is possible *and* allowed using server-held values (price, balance, distance). Example: on a purchase, the server subtracts the cost itself.
- Keep game logic and data in ServerScriptService, never in ReplicatedStorage or Workspace.
- **Server authority** (engine mode): clients send only inputs, never position/state, which blocks fly and speed hacks; clients predict and the server corrects. Recommended for shooters, racing, sports and combat.
- **Device Trust API** reports a trust level on join; your game decides what to do with it. It never replaces server checks.
**Threat-model every feature (Roblox's questions):** How could it be abused with full client control? What's the worst value someone could send? What's the max allowed rate, and what happens at 1,000+ calls a second? Could it ruin someone else's game? What's the worst-case cost? What's the least state I need to expose?
""", "security", "observed", src("rb_sec"), kind="guide", tags=("security",))

rd.entry("rd-remotes", "rd-security", "Remotes: which kind to use and how to guard them",
         "RemoteEvent for anything that matters, UnreliableRemoteEvent only for frequent throwaway updates (<1000 bytes), RemoteFunction only when you need an answer; validate everything.",
         """
**Facts:**
- RemoteEvents and UnreliableRemoteEvents share a client→server rate limit of roughly **500 requests per second per client**, shared across all remotes of the same type.
- UnreliableRemoteEvent payloads over **1000 bytes are dropped**; delivery and order aren't guaranteed.
- Use a RemoteFunction only when you need a reply; otherwise a RemoteEvent avoids the round trip and doesn't yield.
- Instances passed through a remote arrive as references; if the instance doesn't exist on the other side yet, it arrives as nil.
- Rule of thumb from the DevForum: unreliable remotes are for frequent, unimportant streams that replace old data (look direction, cosmetic effects). Shots, purchases and anything that must count go over normal remotes.
**How we guard every OnServerEvent handler (inferred):**
1. Check types first (`typeof(x) == "number"`), then reject NaN (`x ~= x`) and infinities.
2. Clamp ranges and check enums/IDs against a server-side table (never trust a price, damage or item stats sent by the client).
3. Check distance/line of sight against the server's view of the character.
4. Rate-limit per player per remote (token bucket); drop or kick on abuse instead of erroring.
5. Never have the server call a RemoteFunction on a client and wait for it (a client can stall it forever).
""", "security", "observed", src("rb_api_ure", "rb_ure", "rb_re", "df_ure"), kind="guide", tags=("networking",))
rd.link("rd-remotes", "rd-never-trust-client", "extends")

rd.entry("rd-datastore-limits", "rd-data", "Data store limits (numbers to design around)",
         "Per server per minute: 60 + 40 x players reads/writes; 4 MB per key; per-key writes 4 MB/min across all servers; storage 500 MB + 1 MB per lifetime user.",
         """
From Roblox's limits page (2026):
| Limit | Value |
|---|---|
| Name / key / scope length | 50 characters each |
| Value size | 4,194,304 characters per key (stored as a serialized string) |
| Game server, per minute: Read / Write / Remove | 60 + 40 × players in the server (each) |
| Game server, per minute: List | 5 + 2 × players |
| Experience-wide, per minute (shared with Open Cloud): Read / Remove | 300 + 40 × concurrent users |
| Experience-wide: Write | 300 + 20 × concurrent users |
| Experience-wide: List | 300 + 2 × concurrent users |
| Per key, across all servers, per minute | 25 MB read, 4 MB write |
| Storage (latest versions, compressed) | 500 MB + 1 MB × lifetime users |
- Server-level limits can be changed with `DataStoreService:SetRateLimitForRequestType()`; Open Cloud and game servers share the experience budget.
- Experiences that need more can opt into paid **Extended Services**.
- Wrap every call in `pcall` and retry with backoff; requests over budget queue up and then fail.
**Design rules (inferred):** one key per player holding one table; save on leave, on server shutdown (`BindToClose`) and every few minutes, not on every change; keep big shared data (leaderboards, matchmaking) out of data stores (use memory stores or ordered stores).
""", "data", "observed", src("rb_ds", "df_ds_ext"), tags=("datastore",))

rd.entry("rd-session-locking", "rd-data", "Session locking: stop duplication and lost progress",
         "Use ProfileStore (or your own UpdateAsync lock) so only one server owns a player's data at a time.",
         """
- Without a lock, a player who hops servers fast can be loaded by server B before server A saved: old data loads and overwrites new data (data regression), and items can be duplicated through trades.
- **ProfileStore** (by loleris, MAD STUDIO) is the common solution: it loads a player's key on one server, caches it, auto-saves periodically, and makes other servers wait for or take over the lock. It uses UpdateAsync for the lock and MessagingService to resolve conflicts between servers faster.
- If the old server died, the lock is taken over after a timeout (about 80 seconds in ProfileService's design).
- It isn't meant for leaderboards or global state, and its lock is a poor fit for many servers writing the same key quickly.
- Method names follow Roblox style: `:StartSessionAsync()` yields until the session is ready.
- Its docs include a pattern for granting developer products together with the profile save.
**Our rule (inferred):** every game we build uses ProfileStore for player data; never `SetAsync` player data from two places; release the profile on leave.
""", "data", "observed", src("ps_forum", "ps_git", "df_lock", "df_ps_steal", "ps_dev"), kind="guide", tags=("datastore",))
rd.link("rd-session-locking", "rd-datastore-limits", "related")

rd.entry("rd-process-receipt", "rd-data", "Developer product purchases: ProcessReceipt done right",
         "Grant inside ProcessReceipt only, save before returning PurchaseGranted, return NotProcessedYet on failure, dedupe by PurchaseId.",
         """
**From Roblox's docs:**
- Exactly one server script can set `MarketplaceService.ProcessReceipt`.
- Return `PurchaseGranted` only after the player actually received the items; return `NotProcessedYet` if you can't grant (player gone, data not loaded, save failed). Roblox tries again the next time the player joins.
- Check user ID, product ID and receipt status; grant only when the receipt is Open.
- Don't grant in `PromptProductPurchaseFinished`; it firing doesn't mean the purchase succeeded.
- Products can now be sold **outside the game** (game page store, home, search, after buying Robux). That requires the product to be Listed and a correct ProcessReceipt. Roblox checks it and hides flagged products outside the game until fixed. When someone buys outside and then joins, the callback runs on join, possibly before your data has loaded.
- Prompt from a LocalScript with `PromptProductPurchase(player, id)`; prices range from 1 to 1 billion Robux.
**From the community (observed):** unresolved purchases aren't refunded after escrow; the callback keeps being retried. A game with no ProcessReceipt has its receipts auto-acknowledged and can't get them back.
**Our pattern (inferred):**
1. Wait for the player's profile (ProfileStore) with a timeout; if not loaded → NotProcessedYet.
2. If `receipt.PurchaseId` is already in the profile's recent-purchases list → PurchaseGranted (already given).
3. Grant, add the PurchaseId to the list (keep the last ~50), save/confirm the profile → PurchaseGranted.
4. Any error → NotProcessedYet.
""", "monetization", "observed", src("rb_dp", "rb_dp_price", "df_receipt", "df_npy", "ps_dev"), kind="guide", tags=("purchases",))
rd.link("rd-process-receipt", "rd-session-locking", "uses")

rd.entry("rd-memory-stores", "rd-data", "Memory stores: fast shared data between servers",
         "Sorted maps, queues and hash maps for leaderboards, matchmaking and auctions; data expires and isn't permanent.",
         """
- MemoryStoreService is fast, cross-server and **not persistent** (items expire). Use it for global leaderboards, matchmaking queues, auction houses and other data that changes quickly and that servers can rebuild.
- Structures: sorted map, queue, hash map. A single sorted map or queue holds at most **1,000,000 items and 100 MB**.
- Request limits are partitioned and configured on Roblox's side; they can change, so don't hard-code them. An observability dashboard shows memory and request quota live.
- Studio and production memory stores are separate.
- DevForum experience: sorted maps are often easier than queues for matchmaking because queues can't remove a specific item.
**Use it (inferred):** keep the source of truth in data stores, mirror hot shared state in memory stores, and expect items to vanish (always handle a missing key).
""", "architecture", "observed", src("rb_ms", "rb_ms2", "rb_ms_api"), tags=("cross-server",))

rd.entry("rd-performance-budget", "rd-runtime", "Performance budget for low-end phones",
         "Pick a baseline device, test on it all the time, enable streaming, reuse meshes/textures; an example budget is under 1,000 draw calls and 1M triangles.",
         """
**From Roblox's design-for-performance guide:**
- Choose at least one low-end "baseline" device and test on it throughout development, watching frame rate and memory.
- Roblox's example: in a cluttered area the Draw (scene) stats showed the game needed to stay **under 1,000 draw calls and 1,000,000 triangles** to run well on the baseline device.
- Studio's device emulator is good for aspect ratios and controls but not for memory (Studio runs server and client together).
- Even at the lowest quality level, draw distance is at least 500 studs; don't design around exact draw distances.
- **Instance streaming** loads and unloads 3D content dynamically: faster joins, less memory, higher frame rate. Good for most places, especially large ones. Making streaming more aggressive (smaller radius, fewer persistent models) saves more.
- **SLIM** (needs StreamingEnabled and Team Create) merges parts into fewer draw calls and builds levels of detail automatically, including for avatars.
- Reuse meshes and textures instead of importing duplicates; scale, rotate and overlap them for variety with very few draw calls. Turn assets into **packages** to avoid duplicate copies with different IDs.
**Rules for our builders (inferred):** anchor decorative parts; prefer MeshParts over unions; share materials; disable particle emitters that are off-screen; no per-frame loops over the whole workspace.
""", "performance", "observed", src("rb_perf", "rb_perf_md", "rb_perf_pkg", "rb_slim", "rb_mem"), kind="guide", tags=("performance", "mobile"))

rd.entry("rd-parallel-luau", "rd-runtime", "Parallel Luau: when and how to use Actors",
         "Put independent work under Actors, desynchronize to compute in parallel, synchronize once to write results.",
         """
- Scripts under an **Actor** can run in parallel, but only after `task.desynchronize()` (or inside a `:ConnectParallel()` callback). By default they still run serially.
- `task.synchronize()` switches back to serial so you can change instances safely. Many APIs are not safe in parallel; the engine blocks unsafe accesses. Each API member lists its thread-safety level.
- You can't `require()` inside a parallel phase; require modules first in serial code.
- Actors talk through messages (`Actor:SendMessage`, `BindToMessageParallel`).
- Roblox recommends splitting work into many logical Actors (e.g. 64 for voxel terrain), even on 4-core machines.
- DevForum advice: do as much computation as possible in parallel, then synchronize once and apply all results, instead of switching back and forth per item.
**Use it for (inferred):** pathfinding batches, procedural generation, many NPC brains, raycast-heavy checks. Not worth it for small scripts.
""", "performance", "observed", src("rb_par", "df_par"), tags=("luau",))

rd.entry("rd-mobile-ui-safe-areas", "rd-runtime", "Mobile UI: safe areas, top bar and thumb zones",
         "Keep interactive UI in ScreenInsets = CoreUISafeInsets; avoid the bottom corners where the thumbstick and jump button live.",
         """
- `ScreenGui.ScreenInsets` controls the safe area for its contents:
  - **CoreUISafeInsets** (default): clear of the Roblox top bar buttons and screen cutouts. Recommended for anything interactive.
  - **DeviceSafeInsets**: clear of the notch/cutouts, but may overlap Roblox's top bar.
  - **TopbarSafeInsets**: the free space inside the top bar row, which changes size.
  - **None**: full screen (for backgrounds only).
- `GuiService:GetInsetArea(insets)` and `GuiService.TopbarInset` give the exact rectangles at runtime.
- On phones the default controls occupy the **bottom-left (thumbstick) and bottom-right (jump)** corners; don't put important info or buttons there. Most players use two thumbs, one on each control; put extra action buttons next to the jump button.
- `GuiService.TouchControlsEnabled = false` hides touch controls when your game provides its own.
- `ScreenGui.DisplayOrder` layers multiple ScreenGuis.
**Our checks (inferred):** our Studio quality check flags UI off-screen at 844×390 and tap targets under 40 px; use at least 44 px for main buttons.
""", "mobile", "observed", src("rb_insets", "rb_containers", "rb_inset_api", "rb_xplat"), kind="guide", tags=("ui", "mobile"))

rd.entry("rd-animation", "rd-runtime", "Animation playback: Animator, priorities and weights",
         "Load animations through the Animator; priorities go Core < Idle < Movement < Action < Action2-4; same-priority tracks blend by weight.",
         """
- Load animations with `humanoid:WaitForChild("Animator"):LoadAnimation(animation)` (Humanoid:LoadAnimation is the old way).
- Priority order from highest: **Action4, Action3, Action2, Action, Movement, Idle, Core**. Roblox's default character animations and catalog bundles play at Core; Idle through Action4 are for developers.
- When tracks affect the same joints, they're evaluated from high to low priority per joint while the total weight stays under 1. Tracks with the same priority blend by their weights (normalized if over 1). Use `AdjustWeight` to fade between them.
- An .fbx export can carry only **one** animation; export each animation separately.
- DevForum note: priority changes made in a script don't replicate between client and server, so play player animations on the client and set priority in the asset.
""", "animation", "observed", src("rb_anim_pri", "rb_anim_pri2", "rb_track", "rb_artists_anim", "df_anim_repl"), tags=("animation",))

rd.entry("rd-age-checks", "rd-platform", "Safety rules in 2026: age checks, chat and kids' accounts",
         "Since January 2026 players must pass an age check to chat; under-9s have chat off by default; Kids/Select accounts only see games with suitable content labels.",
         """
- Roblox requires an age check (facial age estimation or ID) for **all chat features** (experience, party, direct, voice), worldwide since January 2026. Chat in experiences is off by default for under-9s unless a parent consents.
- In your game, some players can't chat or see messages. `TextChatService:CanUserChatAsync` tells you if a user can't chat.
- Preset/quick-chat systems must label their UI as a **system preset** in chat.
- Age checks are also required for Team Create collaboration in Studio and for social links.
- **Roblox Kids** and **Roblox Select** accounts (2026) see a reviewed catalog: Kids only games labeled Minimal or Mild, Select up to Moderate, after a selection process that includes developer verification and content evaluation.
**Design for it (inferred):** don't make chat required to play. Offer quick-chat presets, emotes, pings and clear UI so games work without typing. Keep content Minimal/Mild if you want young players.
""", "security", "observed", src("df_age", "df_age_road", "rb_age_news", "tc_age", "rb_kids", "sw_kids"), tags=("policy", "safety"))

rd.entry("rd-studio-mcp", "rd-platform", "Roblox Studio's built-in MCP server",
         "Studio ships its own MCP server (2026): AI clients can explore the place, write and run Luau and start playtests.",
         """
- Roblox announced a built-in MCP server in March 2026 and made it the recommended way to connect outside AI tools. Turn it on in Studio under Assistant → Manage MCP Servers.
- Connected AI clients (Claude Code, Codex and others) can explore the place, write and run Luau and start playtests. Its tools follow the Studio Assistant's capabilities.
- Roblox reported daily MCP users grew almost 5x in Q3 2026 (see the AI-made hits book).
**For our village (inferred):** this is the connection our helpers use. Prefer it over third-party bridges; keep publish permissions off for helpers.
""", "architecture", "observed", src("mcp_studio"), tags=("tools", "mcp"))
rd.link("rd-studio-mcp", "ai-hits-2026-12:ai-what-counts", "related")

rd.entry("rd-sounds-sfxmint", "rd-runtime", "Sounds: finding free CC0 effects with SFXMint",
         "SFXMint is an MCP sound library (4,000+ CC0 sounds, search by role/sets, MP3/WAV links); our helpers save a pick to audio/ and request the Roblox upload.",
         """
- **SFXMint** offers free CC0 sound effects for agents: describe a sound, preview it, download WAV/MP3. No signup, API key or attribution needed for the library; agents can ask by role (button-click, coin), take one of its sets, or search 4,000+ sounds, and get permanent links.
- Endpoint (Streamable HTTP): https://sfxmint.com/mcp. With an API key an agent can also **generate** new sounds (the account's free try first, then credits or a plan).
- License of all audio: CC0 1.0 (public domain, commercial use allowed).
**How our village uses it (inferred):**
1. The Sound Designer, UI Builder, VFX and Cinematic helpers get the sfxmint tools.
2. They pick a sound by role first (button-click, coin, explosion), keep UI clicks short and quiet.
3. `save_sound(url, name)` downloads it to `audio/<Name>.mp3` (sfxmint links only, max 10 MB) and files an asset request, so it gets uploaded to your Roblox account; code uses `AssetIds.<Name>`.
4. Every sound's source link is noted in `vault/sounds.md`.
- Organize in Studio: SoundService groups (Music, SFX, UI) so players can change each volume.
""", "sound", "observed", src("sfxmint", "sfxmint_glama"), kind="guide", tags=("sound", "mcp"))

rd.entry("rd-checklist", RD, "Roblox build checklist (before a task counts as done)",
         "Server checks on every remote, ProfileStore for data, correct ProcessReceipt, mobile-safe UI, streaming on, no chat dependency.",
         """
Use this as a review list (inferred from the pages in this book):
- [ ] Every RemoteEvent handler checks types, NaN, ranges, distance and rate.
- [ ] Prices, damage and rewards come from server tables, never from the client.
- [ ] Player data in ProfileStore; saved on leave and BindToClose.
- [ ] One ProcessReceipt, dedupes PurchaseId, returns NotProcessedYet when data isn't loaded.
- [ ] Shared leaderboards/matchmaking use memory stores, not data stores.
- [ ] StreamingEnabled on for big maps; decorative parts anchored; meshes/textures reused.
- [ ] Interactive UI in CoreUISafeInsets; nothing important in the bottom corners on phones.
- [ ] Animations loaded via Animator with the right priority.
- [ ] Playable without chat (presets or pings); content label kept as low as the game allows.
""", "testing", "inferred", src("rb_sec", "rb_ds", "rb_dp", "rb_perf", "rb_insets", "df_age"), kind="guide", tags=("checklist",))
for k in ("rd-never-trust-client", "rd-datastore-limits", "rd-process-receipt", "rd-performance-budget", "rd-mobile-ui-safe-areas", "rd-age-checks"):
    rd.link("rd-checklist", k, "summarizes")
rd.link("rd-process-receipt", "frontpage-2026-11:monetization-2026", "related")
rd.requires = ["frontpage-2026-11", "ai-hits-2026-12"]


# ======================================================================== Blender
BL = "blender-roblox-2026-12"
bl = Pack(BL, "Blender for Roblox (Dec 2026)", [(BL, "Blender for Roblox (Dec 2026)")], requires=[RD])

bl.entry("bl-export-fbx", BL, "Exporting from Blender to Roblox (FBX settings)",
         "Path Mode Copy + Embed Textures, Apply Scalings = FBX Unit Scale, no leaf bones, Bake Animation off unless it's an animation.",
         """
Roblox's export steps for an .fbx from Blender:
1. File → Export → FBX (.fbx).
2. **Path Mode = Copy** and turn on **Embed Textures** (the button next to it).
3. **Transform → Apply Scalings = FBX Unit Scale**. If the model comes in at the wrong size, see Roblox's "Blender FBX scaling" notes; the docs' screenshots also show Transform **Scale 0.01**.
4. **Armature: turn off Add Leaf Bones.**
5. Turn off **Bake Animation** unless you're exporting keyframed animation (walk cycles, face animation).
6. Export.
- Roblox also imports **glTF 2.0** (.glb/.gltf) and OBJ through Studio's 3D Importer; glTF/FBX carry hierarchy, PBR textures, rigs, skinning, animation and cages. A single .glb with textures inside is the easiest to move around.
- Check scale, textures and triangle counts in the Importer before importing.
""", "world", "observed", src("rb_export", "rb_export_th", "rb_bodies_export", "meshy_rbx"), kind="guide", tags=("blender", "export"))

bl.entry("bl-mesh-specs", BL, "Mesh rules: 20,000 triangles, watertight, one material per triangle",
         "Each mesh max 20K triangles (auto-decimated above that), no holes or zero-thickness faces, quads where possible, split meshes by material.",
         """
- A single mesh can't exceed **20,000 triangles** (about 65,535 vertices). Over the limit, Studio decimates it automatically, so reduce it yourself to control the result. Avatar items have lower budgets.
- Geometry must be **watertight** with real thickness; no exposed holes, backfaces or zero-thickness planes.
- Use quads where possible (n-gons triangulate unpredictably).
- Each triangle has one material; for several materials (skin + cloth), split into separate meshes by material.
**Our habits (inferred):** model to a budget (props 200-2,000 triangles, hero items under 5,000), apply transforms (Ctrl+A) before export, set the origin where the object should pivot in Studio, name objects clearly (they become MeshPart names).
""", "performance", "observed", src("rb_artists", "rb_meshreq", "meshy_rbx"), tags=("blender", "mesh"))
bl.link("bl-mesh-specs", "bl-export-fbx", "related")
bl.link("bl-mesh-specs", f"{RD}:rd-performance-budget", "related")

bl.entry("bl-textures-pbr", BL, "Textures and PBR (SurfaceAppearance) for Roblox",
         "Five maps (color, normal, roughness, metalness, emissive); normal maps must be OpenGL tangent space; up to 4K, downsampled on weak devices.",
         """
- Add a **SurfaceAppearance** to a MeshPart to use PBR maps; it overrides the mesh's TextureID.
- Supported maps: **Color** (with alpha modes, plus a TintMask and Color tint for cheap variations), **Normal**, **Roughness**, **Metalness**, **Emissive mask**. Maps change only how it looks, not the geometry.
- Normal maps must be **OpenGL format, tangent space** (Blender's default is OpenGL; Substance/DirectX exports must be flipped on green).
- Roblox supports textures up to **4096×4096**; the engine starts with lower-quality versions and raises quality based on device resources, and may downsample when many textures render at once.
- Guideline: about **256×256 per 2×2×2 studs** of asset; bigger assets use the next resolution up. For comparison, parts show 1024×1024 on an 8×8 stud face, and terrain 512×512 per 8×8 studs.
- SurfaceAppearance maps generally can't be swapped by scripts during play, because they need pre-processing.
""", "world", "observed", src("rb_pbr", "rb_pbr_ja", "rb_texspec", "rb_texspec2"), tags=("blender", "textures"))

bl.entry("bl-rigging", BL, "Rigging and skinning for Roblox",
         "Bones frozen (scale 1, rotation 0), root at the origin with no weights, max 4 bone influences per vertex, one animation per FBX.",
         """
- All bones must be frozen: scale 1, 1, 1 and rotation 0, 0, 0. The root bone sits at 0, 0, 0 and gets **no skin weights**.
- A vertex can be influenced by **at most 4 bones**. Keep weights symmetric where you can.
- An .fbx carries rig and skinning data; one animation track per export.
- Characters for avatars follow R15 body specs (separate pages for bodies, rigid and layered accessories).
""", "animation", "observed", src("rb_meshreq", "rb_artists", "rb_artists_anim"), tags=("blender", "rig"))

bl.entry("bl-cages", BL, "Cages for layered clothing (_InnerCage / _OuterCage)",
         "Cages are named after the main mesh with _InnerCage/_OuterCage; never delete cage vertices or edit cage UVs.",
         """
- Name cages after the main mesh plus `_InnerCage` or `_OuterCage`.
- Characters need an **outer cage** to wear layered accessories; non-deforming targets only need the outer cage.
- Don't delete cage vertices or change cage UVs; keep faces evenly sized and use symmetry tools.
""", "world", "observed", src("rb_meshreq"), tags=("blender", "avatar"))

bl.entry("bl-rig-plugin", BL, "Animating Roblox rigs in Blender (rig exporter / animation importer)",
         "Export the rig from Studio with the community plugin, rebuild it in Blender with the add-on, animate, then send the animation back to Studio.",
         """
A long-running community workflow (DevForum, by Den_S):
1. In Studio, select a rig with the **Blender rig exporter/animation importer** plugin and fix any warnings it shows.
2. Export and import into Blender, then in the 3D view's N panel → **Rbx Animations → Rebuild rig** to generate matching bones.
3. Animate in Blender (Mixamo animations can be retargeted onto the generated rig).
4. Export the animation with the add-on and import it back with the Studio plugin, then save it as an animation asset.
- Check that the add-on supports your Blender version (users reported a newer Blender release breaking it until updated; older versions worked).
- Make sure the rig also loads in Roblox's own Animation Editor; it gives clearer error messages than the plugin.
""", "animation", "observed", src("df_rigplugin", "df_rigplugin_ver"), tags=("blender", "animation"))

bl.entry("bl-modular-kits", BL, "Modular kits, texel density and atlases (fewer draw calls)",
         "Build worlds from a small kit of pieces on a shared grid with one texel density, and pack textures that render together into atlases.",
         """
- **Modular kit:** walls, floors, corners, doors/windows, pillars/stairs and props that snap together on a grid with consistent pivots.
- Keep one **texel density** across the kit so bricks and planks look the same size on every piece (Blender add-on: Texel Density Checker).
- **Atlas** textures for things that render together: one artist cut a pillar from 12 draw calls to 2 by atlasing its materials.
- Roblox's own advice: reuse meshes and textures instead of duplicates; scale/rotate/overlap for variety.
**Our defaults (inferred):** 4-stud grid, pivots at the bottom center or corner, one 1024 atlas per kit, trim sheets for edges.
""", "performance", "observed", src("tripo_mod", "tripo_atlas", "texel", "rb_perf"), kind="guide", tags=("blender", "kits"))
bl.link("bl-modular-kits", f"{RD}:rd-performance-budget", "related")

bl.entry("bl-mcp", BL, "Blender MCP: letting an agent drive Blender",
         "An MCP server + Blender add-on lets Claude read and change a scene through Blender's Python API; good for scripting and cleanup, weak at precise modeling.",
         """
- The most-used server (ahujasid's, now published as **mcp-for-blender**) pairs a Blender add-on (a socket server) with an MCP server. Add it to Claude Code with `claude mcp add blender uvx mcp-for-blender`; in Blender press N → MCP for Blender → Start MCP Server. Only run one client against it at a time.
- What it does well: inspect scenes, run Python, bulk rename, set up materials/modifiers, export; some setups add asset libraries or AI model generators.
- Honest limits: spatial reasoning is imprecise, so production assets still need manual work.
**How our Asset Artist should use it (inferred):** blockouts, batch export with Roblox settings, renaming, applying transforms, checking triangle counts; not final hero models.
""", "architecture", "observed", src("bmcp", "bmcp_meshy", "bmcp_honest"), tags=("blender", "mcp"))

bl.entry("bl-checklist", BL, "Blender → Roblox export checklist",
         "Transforms applied, under 20K triangles, watertight, OpenGL normals, FBX settings right, one animation per file.",
         """
- [ ] Scale/rotation applied; origin where the pivot should be.
- [ ] Under 20,000 triangles per mesh (props far lower); split by material.
- [ ] Watertight, no zero-thickness faces.
- [ ] UVs non-overlapping (unless mirrored on purpose); kit texel density matches.
- [ ] Normal map OpenGL tangent space; textures sized to the asset (256 per 2×2×2 studs as a guide).
- [ ] FBX: Path Mode Copy + Embed, FBX Unit Scale, no leaf bones, Bake Animation only for animations.
- [ ] Rig: bones frozen, root at origin with no weights, max 4 influences.
- [ ] Imported with Studio's 3D Importer and checked in the emulator on a phone preset.
""", "testing", "inferred", src("rb_export", "rb_meshreq", "rb_texspec"), kind="guide", tags=("checklist",))
for k in ("bl-export-fbx", "bl-mesh-specs", "bl-textures-pbr", "bl-rigging"):
    bl.link("bl-checklist", k, "summarizes")


# ======================================================================== Figma
FG = "figma-roblox-2026-12"
fg = Pack(FG, "Figma for Roblox UI (Dec 2026)", [(FG, "Figma for Roblox UI (Dec 2026)")], requires=[RD])

fg.entry("fg-mcp", FG, "Figma MCP server: what an agent can read from a design",
         "get_design_context, get_screenshot, get_metadata, get_variable_defs and Code Connect tools; output defaults to React + Tailwind, so ask for Roblox explicitly.",
         """
- Figma's MCP server brings design context (variables, components, layout) into AI tools; it sends design data, not code from your repo.
- Read tools: **get_design_context** (code-like description of a layer or selection), **get_screenshot**, **get_metadata** (layer tree as XML), **get_variable_defs** (colors, spacing, typography tokens), **get_code_connect_map** and suggestions (which code component matches which Figma component). There are also write tools for creating designs.
- get_design_context outputs **React + Tailwind by default**; you can change that in the prompt.
- Dev Mode is the source of truth the MCP server and Code Connect read from; better-structured files (variables, components, auto layout) give better results.
- Rate limits apply. The local desktop server needs the Figma desktop app; a remote server also exists.
**For our UI Builder (inferred):** ask for "Roblox Luau UI: ScreenGui/Frame/UIListLayout/UIPadding/UICorner/UIStroke with Scale sizes" instead of React, use get_variable_defs to build our theme module, and use get_screenshot to compare the result.
""", "ui-ux", "observed", src("fg_tools", "fg_conn", "fg_guide", "fg_ctx", "fg_help"), tags=("figma", "mcp"))

fg.entry("fg-mapping", FG, "Mapping Figma to Roblox UI objects",
         "Frames (not groups) → Frame; auto layout → UIListLayout + UIPadding; corner radius → UICorner; strokes → UIStroke; complex art → images.",
         """
| Figma | Roblox |
|---|---|
| Frame | Frame (groups have no bounds or clipping; convert them to frames first) |
| Auto layout (direction, gap, alignment, wrap) | UIListLayout (FillDirection, Padding, alignment, Wraps) + UIPadding |
| Fill container / hug | UIFlexItem (FlexMode) or AutomaticSize |
| Grid | UIGridLayout (CellSize, CellPadding) |
| Corner radius | UICorner |
| Stroke | UIStroke |
| Fixed aspect | UIAspectRatioConstraint |
| Text | TextLabel/TextButton (FontFace, color, alignment) |
| Image, custom shapes, effects Roblox can't draw (skew, mixed fonts) | Exported image → ImageLabel (9-slice for frames) |
- UIListLayout padding can be Scale (a share of the container) or Offset (pixels).
- Import tools convert positions and sizes into Scale or Offset; one community skill uses Scale everywhere with a centered AnchorPoint. Others design in Offset and convert to Scale afterwards.
""", "ui-ux", "observed", src("fg_skill", "fg_skill2", "figblox", "rb_listflex", "df_guiforge", "df_figsucks"), kind="guide", tags=("figma", "ui"))

fg.entry("fg-scaling", FG, "Making Figma designs scale on every Roblox screen",
         "Design mobile-first, use Scale plus UIAspectRatioConstraint (or Offset plus a UIScale set by code), and test in the device emulator.",
         """
- A Roblox Engine UI designer recommends designing **mobile first** and testing with Studio's device emulator presets (phones, tablets, consoles).
- Two working approaches:
  1. **Scale + UIAspectRatioConstraint**: no code; elements keep their shape at any resolution.
  2. **Offset + UIScale**: pixel-exact design, with a script that sets UIScale from the screen size.
- Pure Scale without constraints can make UI unreadably small on phones and stretched on wide screens.
- UIScale multiplies an element's size, which is also handy for hover/press animations.
- Roblox's adaptive design guide asks for layouts that adjust to screen size, orientation and input type.
**Our default (inferred):** design at 844×390 (phone landscape) and 1920×1080; Scale + aspect constraints for panels; minimum 44 px buttons on phone; keep everything inside the core UI safe area.
""", "mobile", "observed", src("df_uitips", "df_scale", "rb_sizemod", "rb_adaptive"), kind="guide", tags=("figma", "ui", "mobile"))
fg.link("fg-scaling", f"{RD}:rd-mobile-ui-safe-areas", "uses")

fg.entry("fg-9slice", FG, "9-slice frames: borders that don't stretch",
         "Export bordered panels and buttons once, set ScaleType = Slice and SliceCenter so corners stay sharp at any size.",
         """
- 9-slice splits one image into nine parts: corners don't scale, top/bottom edges stretch horizontally, left/right edges vertically, the center both ways.
- Set the ImageLabel/ImageButton **ScaleType = Slice**, then edit **SliceCenter** in Studio's 9-Slice Editor (drag the four red lines).
- Great for panels, buttons and speech bubbles around text of unknown length.
**From Figma (inferred):** export the smallest version of the panel (e.g. 64×64 with 16 px corners) at 2x, note the corner size for SliceCenter, and reuse one image for every panel size.
""", "ui-ux", "observed", src("rb_9slice", "rb_9slice2"), tags=("figma", "ui"))

fg.entry("fg-import-tools", FG, "Figma → Studio import tools (2026)",
         "Several community plugins rebuild Figma frames as Roblox UI: Figma Importer Assistant, FigBloxUI, UILint v2, roimport, GuiForge, figblox.",
         """
- **Figma Importer Assistant** and **FigBloxUI**: popular free importers (each with 12K+ views on the DevForum in 2026).
- **UILint v2**: lints a Figma file for Roblox (layer names, export types), exports the full hierarchy and changed images, and rebuilds it in Studio; paid tiers add live sync.
- **roimport**: free; choose Scale or Offset; optional UIShadow.
- **GuiForge**: a browser UI editor with Figma import that keeps layout, text, strokes, gradients and 9-slice, and rasterizes what Roblox can't draw.
- **figblox**: open-source converter to Roact/React-lua or plain Roblox UI; supports UIListLayout, UIPadding, UIFlexItem, UIAspectRatioConstraint.
- Users report imports often need cleanup (elements separating, scaling differences). Always check in the emulator.
""", "ui-ux", "observed", src("df_figtag", "df_uilint", "df_guiforge", "figblox", "df_figsucks"), tags=("figma", "tools"))

fg.entry("fg-tokens", FG, "Design tokens and components: from Figma variables to a Roblox theme",
         "Keep colors, spacing, radius and type as Figma variables and components; mirror them in one Luau theme module and reusable UI templates.",
         """
- Figma variables (colors, spacing, typography) and components/variants are what the MCP server reads best (get_variable_defs, Code Connect).
- Structured files give agents better context; unstructured files get guessed.
**Pattern for our games (inferred):**
1. In Figma: variables for every color, spacing step, corner radius and font size; components for button, panel, tab, item card, with variants (default/hover/pressed/disabled).
2. In Roblox: a `Theme` ModuleScript with the same names (`Theme.Color.Primary`, `Theme.Space.M`), and template UI objects in ReplicatedStorage cloned by code.
3. The Asset Artist's `vault/style.json` lists the same palette, so our Studio quality check flags off-palette colors.
""", "ui-ux", "inferred", src("fg_tools", "fg_ctx", "fg_help"), kind="guide", tags=("figma", "design-system"))

fg.entry("fg-checklist", FG, "Figma → Roblox UI checklist",
         "Frames not groups, auto layout everywhere, variables for tokens, mobile-first frames with safe areas, 9-slice borders, tested in the emulator.",
         """
- [ ] Every UI piece is a Frame with auto layout (no loose groups).
- [ ] Colors/spacing/type are variables; buttons and panels are components with states.
- [ ] Frames drawn at phone (844×390) and desktop sizes with the top bar and thumb zones marked.
- [ ] Buttons ≥ 44 px on phone; text ≥ 14 px at phone size.
- [ ] Bordered art exported once for 9-slice; icons exported at 2x.
- [ ] Imported/built with Scale + aspect constraints (or Offset + UIScale) and checked in the emulator.
- [ ] Interactive ScreenGuis use CoreUISafeInsets.
""", "testing", "inferred", src("df_uitips", "rb_9slice", "rb_insets", "fg_skill"), kind="guide", tags=("checklist",))
for k in ("fg-mapping", "fg-scaling", "fg-9slice", "fg-tokens"):
    fg.link("fg-checklist", k, "summarizes")
fg.link("fg-mcp", "fg-tokens", "related")


# ======================================================================== Game design
GD = "game-design-2026-12"
gd = Pack(GD, "Game design for Roblox (Dec 2026)", [(GD, "Game design for Roblox (Dec 2026)")],
          requires=["frontpage-2026-11", "ai-hits-2026-12", RD])

gd.entry("gd-core-loop", GD, "Designing the core loop",
         "A core loop has three parts: minute-to-minute interaction, the most repeated set of actions, and a progression engine; without progression a game gets shallow.",
         """
**Roblox's definition:**
1. **Minute-to-minute interaction**: what the player is physically doing (run, swing, aim, place).
2. **Most repeated set of actions**: the cycle (e.g. fight → loot → upgrade).
3. **Progression engine**: what moves the player forward (an upgrade tree in an action RPG). Without it, the game becomes repetitive and shallow.
A well-designed loop is seamless, repeatable and enjoyable.
**How to test a loop (inferred):** can you say it in one sentence? Is the minute-to-minute action fun with no rewards attached? Does each cycle end with a visible step forward? Is there a reason to do one more cycle (the next goal is on screen)?
""", "core-loops", "observed", src("gd_loop", "gd_hub"), kind="guide", tags=("design",))
gd.link("gd-core-loop", "frontpage-2026-11:shared-patterns", "related")
gd.link("gd-core-loop", "ai-hits-2026-12:ai-common-recipe", "related")

gd.entry("gd-onboarding", GD, "Onboarding (first-time user experience)",
         "Teach controls and the core loop, get to the fun fast with low early thresholds and starter items, and end on a moment of joy with goals in view; measure it as a funnel.",
         """
**Roblox's onboarding guide:**
- Success is measured by **Day-1 retention** and completing onboarding goals. Treat it as a **funnel**: every step loses players; find the leaky steps and fix them with **Experiments** (A/B tests, e.g. shorter dialogue vs a guide arrow).
- **Goal 1, teach the essentials:** controls and the core loop: what to do and why.
- **Goal 2, get to the fun quickly:** low XP thresholds early (an exponential curve that starts low); tune values live with **Configs**; test matchmaking for better social groupings; give starter items and currency, enough to use but not too much.
- **Goal 3, leave them wanting more:** show short-, mid- and long-term goals (skill trees, season pass, quests, collections) where players see them, and end onboarding with a **moment of joy** (reward, animation, celebration).
- Techniques: show controls on screen, highlight rewards visually, and place signs in the player's line of sight at the moment they need them (Color or Die puts its core rule on a sign as you pick up your first paint).
""", "first-minute", "observed", src("gd_onb", "gd_onbtech"), kind="guide", tags=("design", "ftue"))
gd.link("gd-onboarding", "frontpage-2026-11:m-first-minute", "related")

gd.entry("gd-kpis", GD, "The numbers that matter (KPIs on Roblox)",
         "D1, D7, D30 retention, session time, payer conversion, ARPPU and ARPDAU; reach your benchmarks before paying for traffic.",
         """
- **Retention:** D1 (did they come back next day; mostly onboarding), D7 and D30 (are they progressing and staying).
- **Engagement:** average session time; DAU/WAU/MAU.
- **Monetization:** payer conversion rate (share of players who spend), ARPPU (revenue per paying user), ARPDAU (revenue per daily active user).
- Roblox's advice: get retention, engagement and monetization to at least the benchmarks of similar games **before** driving lots of new players, then use the Acquisition page to see where players come from.
- The dashboard shows benchmarks against similar games. Full KPIs unlock after 10+ DAU and 10+ play hours for 7 days in a row.
- Segment by payer status, platform spender status, platform and age to find where problems are.
- Use **Experiments** and **Configs** to change things precisely once a KPI points to a problem.
""", "retention", "observed", src("gd_analytics", "gd_an_start", "gd_dash", "gd_strat", "gd_essentials"), kind="guide", tags=("analytics",))
gd.link("gd-kpis", "frontpage-2026-11:discovery-algorithm", "related")

gd.entry("gd-liveops", GD, "Live ops: content cadence, major updates, quality of life",
         "Ship small content often using existing systems, bigger systems in major updates, plus QoL and bug fixes; keep cadence work under ~3 weeks and don't burn out.",
         """
**Roblox's live ops guides:**
- Live ops = **content cadence + major updates + quality-of-life improvements + bug fixes**. Without updates, even dedicated players run out of things to do.
- **Content cadence** (weekly to monthly) only uses **existing systems**: pets, vehicles, weapons, maps, quests, furniture, avatar items, pet variants (Adopt Me!), limited-time events. That keeps releases cheap and frees programmers for the next major update. Adding new systems turns it into an expansion.
- Cadence content shouldn't be finished by most players immediately, or you'll be forced to release faster than you can.
- Keep each cadence release to **under about three weeks of work**.
- Seasons and holidays are great themes, but not every holiday is universal; know your audience.
- **Major updates** bring new systems and can take months.
- **QoL** updates (better UI layouts and similar) are small but build a lot of goodwill.
- Plan around your team's real capacity and health; pick features that motivate you.
- Events should complement the core loop; tell players about them (in-game, social channels) and watch their effect on the economy.
""", "retention", "observed", src("gd_liveops", "gd_liveops_zh", "gd_content", "gd_content_en", "gd_content_fr", "gd_liveplan"), kind="guide", tags=("liveops",))
gd.link("gd-liveops", "ai-hits-2026-12:ai-m-event-cadence", "related")
gd.link("gd-liveops", "frontpage-2026-11:m-update-holiday", "related")

gd.entry("gd-economy", GD, "Balancing an in-game economy (faucets and sinks)",
         "Currencies, faucets (sources), sinks and converters; sources minus sinks should stay near zero; estimate each event's effect before running it.",
         """
**Building blocks (Unity's guide):** currencies (soft, earned in play; hard, bought), **faucets** (where currency comes from), **sinks** (where it goes), **converters** (turn one resource into another). Health signals: inflation, currency velocity, sink-to-faucet ratio, days of currency held. Keep players between boredom and frustration.
**Roblox's guidance:**
- Plan resources (what's created vs spent), **estimate the impact** of each event, and add sinks.
- Example: a fishing event that boosts a rare fish (Golden Salmon in "Feline Fishing Fun"). If you underestimate how much more people will fish, Gold floods the economy. A balanced event raises sources and sinks together.
- Track **economy events** from the server with `AnalyticsService:LogEconomyEvent` (source/sink, currency, amount, balance, transaction type: Gameplay, IAP, Shop...). Server-side and published games only. The Economy dashboard shows top sources, top sinks and average wallet balance; total sources minus total sinks should be **close to zero**. If balances keep rising, add sinks.
- Use Experiments to test prices and discounts, and Configs to run flash sales or rebalance without restarting servers.
**Inferred:** passive income games (tycoons, pens) need growing sinks (upgrades, rebirths, cosmetics), or currency becomes meaningless within days.
""", "economy", "observed", src("unity_econ", "unity_econ2", "gd_econ", "gd_econ_md", "gd_econev", "gd_econev2"), kind="guide", tags=("economy",))
gd.link("gd-economy", "frontpage-2026-11:m-passive-income", "related")

gd.entry("gd-monetization-roblox", GD, "What monetization fits Roblox players",
         "Skippable timers and energy systems are unpopular on Roblox; think in tourists vs locals; limited items plus trading drive social spending.",
         """
**From Roblox's monetization guide:**
- Common free-to-play tactics from other platforms, like waiting timers you can pay to skip, are **unpopular with Roblox players**: they resent fun ending early.
- Think of players as **tourists** (try many games briefly) and **locals** (play a few games deeply and make up most engaged users). Locals care about long-term items like battle/season passes.
- Social features sell: limited-time items and events create excitement, and **trading** gets players interacting; together they're especially strong.
- Live ops are easier on Roblox than elsewhere; frequent updates keep engagement.
- Roblox also documents season passes, subscriptions and **contextual purchases** (offers outside the main shop, at the moment they're useful).
**Inferred for our games:** sell cosmetics, convenience and passes that free players can also earn slowly; one-time "starter pack" offers in context; nothing paid decides PvP.
""", "monetization", "observed", src("gd_monet_ko", "gd_hub"), kind="guide", tags=("monetization",))
gd.link("gd-monetization-roblox", "frontpage-2026-11:monetization-2026", "related")
gd.link("gd-monetization-roblox", f"{RD}:rd-process-receipt", "related")

gd.entry("gd-game-feel", GD, "Game feel and juice",
         "Amplify feedback for every action (sound, particles, screen shake, hit stop, squash) in ways that match the core gameplay; too much hides what matters.",
         """
- **Juice** amplifies interactivity with lots of feedback for each input; it makes actions feel powerful and clear. Too much makes it hard to see what actually matters mechanically.
- Simple wins: a **screen shake of 0.1-0.3 s** on big impacts; particles on landing, hits and pickups; a pop animation and sound on collect; slow motion used sparingly.
- **Hit stop** (freeze attacker and target for a moment on contact), directional camera kick and FOV pulse make melee feel heavy.
- Sound is cheap and powerful; bad sound breaks a game.
- Juice must echo the core gameplay; random effects don't help.
**Roblox recipe (inferred):** TweenService for UI pops (UIScale 1 → 1.15 → 1), a short Camera offset shake on the client, ParticleEmitter:Emit(n) bursts, layered SFX (sharp hit + body + tail), and a money counter that rolls up instead of jumping.
""", "vfx", "observed", src("feel_survey", "feel_itch", "feel_ga", "feel_gd", "feel_hitstop"), kind="guide", tags=("feel",))

gd.entry("gd-design-review", GD, "Design review checklist for a new game",
         "Core loop in one sentence, fun in 60 seconds, three goal horizons, KPIs defined up front, economy with sinks, cadence plan, fair monetization, juice on every key action.",
         """
- [ ] Core loop written as minute-to-minute action → repeated cycle → progression engine.
- [ ] Onboarding funnel listed step by step, with the first reward inside 60 seconds.
- [ ] Short-, mid- and long-term goals visible in the HUD or menus.
- [ ] KPIs chosen before building (D1, D7, session time, payer conversion) and tracked.
- [ ] Every currency has faucets and sinks; economy events logged from the server.
- [ ] Content cadence planned on existing systems; first major update sketched.
- [ ] Monetization: no pay-to-skip timers, nothing paid decides PvP, contextual offers.
- [ ] Juice on the 5 most common actions.
- [ ] Works on a low-end phone and without chat.
""", "core-loops", "inferred", src("gd_loop", "gd_onb", "gd_analytics", "gd_econ", "gd_liveops", "gd_monet_ko", "feel_survey"), kind="guide", tags=("checklist",))
for k in ("gd-core-loop", "gd-onboarding", "gd-kpis", "gd-economy", "gd-liveops", "gd-monetization-roblox", "gd-game-feel"):
    gd.link("gd-design-review", k, "summarizes")
gd.link("gd-design-review", f"{RD}:rd-checklist", "related")
gd.link("gd-design-review", "ai-hits-2026-12:ai-checklist", "related")

for p in (rd, bl, fg, gd):
    p.write()
