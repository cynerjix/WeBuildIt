from pathlib import Path

import pytest

import checkpoints


def make_game(ws: Path):
    (ws / "src" / "server").mkdir(parents=True)
    (ws / "src" / "server" / "Main.server.luau").write_text("print('v1')")
    (ws / "installers").mkdir()
    (ws / "installers" / "Sword.lua").write_text("-- v1")
    (ws / "Game.rbxl").write_bytes(b"place-v1")
    (ws / "vault").mkdir()
    (ws / "vault" / "notes.md").write_text("keep me")


def test_save_and_undo_job(tmp_path):
    root, ws = tmp_path / "app", tmp_path / "games" / "mygame"
    ws.mkdir(parents=True)
    make_game(ws)
    path = checkpoints.save_job_point(root, ws, "Jabcdef0123")
    assert path.is_file() and checkpoints.has_place_file(path)
    # the job changes things
    (ws / "src" / "server" / "Main.server.luau").write_text("print('broken')")
    (ws / "src" / "server" / "New.luau").write_text("x")
    (ws / "installers" / "Sword.lua").write_text("-- v2")
    (ws / "Game.rbxl").write_bytes(b"place-v2")
    (ws / "vault" / "notes.md").write_text("job notes")
    checkpoints.finish_job_point(root, ws, "Jabcdef0123")
    backup, had_place, files = checkpoints.undo_job(root, ws, "Jabcdef0123")
    assert had_place and backup and len(files) == 4
    assert (ws / "src" / "server" / "Main.server.luau").read_text() == "print('v1')"
    assert not (ws / "src" / "server" / "New.luau").exists()
    assert (ws / "installers" / "Sword.lua").read_text() == "-- v1"
    assert (ws / "Game.rbxl").read_bytes() == b"place-v1"
    assert (ws / "vault" / "notes.md").read_text() == "job notes"   # vault isn't part of a save


def job(root, ws, jid, lane, others=(), **files):
    """a pretend job: save, change files, note"""
    checkpoints.save_job_point(root, ws, jid)
    for name, text in files.items():
        p = ws / "src" / name.replace("__", "/")
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(text)
    return checkpoints.finish_job_point(root, ws, jid, lane, others)


@pytest.fixture
def game(tmp_path):
    ws = tmp_path / "g"
    ws.mkdir()
    make_game(ws)
    return tmp_path / "app", ws


def test_undo_keeps_what_was_added_later(game):
    """on 28 Dec 2026 Undo on an older job also wiped a friend's change added after it"""
    root, ws = game
    job(root, ws, "J0000000001", ["src/server/"], **{"server__Host": "host job"})
    job(root, ws, "J0000000002", ["src/client/"], **{"client__Later": "later helper"})
    (ws / "src" / "client" / "Friend").write_text("friend's change")
    _, _, files = checkpoints.undo_job(root, ws, "J0000000001")
    assert files == ["src/server/Host"]
    assert not (ws / "src/server/Host").exists()
    assert (ws / "src/client/Later").read_text() == "later helper"
    assert (ws / "src/client/Friend").read_text() == "friend's change"


def test_undo_refuses_when_a_file_changed_again(game):
    root, ws = game
    job(root, ws, "J0000000001", None, server__A="one", server__B="one")
    job(root, ws, "J0000000002", None, server__A="two")
    with pytest.raises(ValueError, match="newer job first"):
        checkpoints.undo_job(root, ws, "J0000000001")
    assert (ws / "src/server/A").read_text() == "two" and (ws / "src/server/B").read_text() == "one"
    checkpoints.undo_job(root, ws, "J0000000002")
    checkpoints.undo_job(root, ws, "J0000000001")
    assert not (ws / "src/server/A").exists() and not (ws / "src/server/B").exists()
    with pytest.raises(ValueError):
        checkpoints.undo_job(root, ws, "J0000000001")      # a second press can't hit newer work


def test_two_helpers_at_once(game):
    """each job owns its lane; in a shared lane the helper who wrote the file owns it"""
    root, ws = game
    checkpoints.save_job_point(root, ws, "J0000000001")
    checkpoints.save_job_point(root, ws, "J0000000002")
    for p in ("client/Ui", "client/Vfx", "server/S"):
        (ws / "src" / p).parent.mkdir(exist_ok=True)
        (ws / "src" / p).write_text("x")
    assert set(checkpoints.finish_job_point(root, ws, "J0000000001", ["src/client/"], ["src/client/Vfx"])) == {"src/client/Ui"}
    checkpoints.undo_job(root, ws, "J0000000001")
    assert (ws / "src/client/Vfx").exists() and (ws / "src/server/S").exists() and not (ws / "src/client/Ui").exists()


def test_a_place_saved_later_is_left_alone(game):
    root, ws = game
    checkpoints.save_job_point(root, ws, "J0000000001")
    (ws / "Game.rbxl").write_bytes(b"job")
    (ws / "src/server/A").write_text("job")
    checkpoints.finish_job_point(root, ws, "J0000000001")
    (ws / "Game.rbxl").write_bytes(b"saved again by you")
    _, place, files = checkpoints.undo_job(root, ws, "J0000000001")
    assert not place and files == ["src/server/A"] and (ws / "Game.rbxl").read_bytes() == b"saved again by you"


def test_saves_from_an_older_version(game):
    root, ws = game
    checkpoints.save_job_point(root, ws, "J0000000001")
    (ws / "src/server/A").write_text("job")
    checkpoints.save_job_point(root, ws, "J0000000002")
    (ws / "src/server/B").write_text("later")
    with pytest.raises(ValueError, match="newer work"):
        checkpoints.undo_job(root, ws, "J0000000001")
    checkpoints.undo_job(root, ws, "J0000000002")
    assert (ws / "src/server/A").exists() and not (ws / "src/server/B").exists()


def test_nothing_half_undone_when_a_file_is_stuck(game, monkeypatch):
    root, ws = game
    job(root, ws, "J0000000001", None, server__A="job", server__B="job")
    real, n = checkpoints.os.replace, []

    def stuck(a, b):
        n.append(b)
        if len(n) == 2:
            raise PermissionError("Studio has it open")
        return real(a, b)
    monkeypatch.setattr(checkpoints.os, "replace", stuck)
    monkeypatch.setattr(checkpoints, "save_checkpoint", lambda *a, **k: None)
    with pytest.raises(PermissionError):
        checkpoints.undo_job(root, ws, "J0000000001")
    assert (ws / "src/server/A").read_text() == "job" and (ws / "src/server/B").read_text() == "job"


def test_undo_rejects_bad_or_other_game(tmp_path):
    root, ws, other = tmp_path / "app", tmp_path / "a", tmp_path / "b"
    for w in (ws, other):
        w.mkdir()
        make_game(w)
    checkpoints.save_job_point(root, ws, "J0000000001")
    with pytest.raises(ValueError):
        checkpoints.undo_job(root, other, "J0000000001")
    with pytest.raises(ValueError):
        checkpoints.undo_job(root, ws, "../../etc")


def test_old_saves_pruned(tmp_path):
    root, ws = tmp_path / "app", tmp_path / "g"
    ws.mkdir()
    make_game(ws)
    for i in range(5):
        checkpoints.save_job_point(root, ws, f"J{i:010x}", keep=3)
    assert len(list(checkpoints.job_folder(root, ws).glob("J*.zip"))) == 3


def test_can_edit_game_roles():
    import app
    assert app.can_edit_game("scripter")
    assert not app.can_edit_game("planner")
