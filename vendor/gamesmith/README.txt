Vendored from https://github.com/ishsharm0/roblox-gamesmith at commit 8a1412a (MIT, see LICENSE and NOTICE).
Files are unmodified copies; only the names changed (rbx-research -> rbx_research.py, devforum -> devforum.py)
so they run with plain `python <file>` on Windows. They read Roblox's public, unauthenticated endpoints
(the ones roblox.com itself calls) and the DevForum's public Discourse JSON, with caching and 429 back-off.
The village calls them from research.py as subprocesses: deterministic data collection, no AI tokens.
Not vendored: yt-research (downloads YouTube media with yt-dlp), rbxdocs, studio, rbxgame (overlap with the app).
