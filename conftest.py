"""Tests get their own empty Team folder, so they can never touch your real people and invites."""
import os
import tempfile

os.environ.setdefault("VILLAGE_TEAM_DIR", tempfile.mkdtemp(prefix="village-team-"))
