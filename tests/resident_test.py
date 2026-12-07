"""workers.submit(): one long-lived resident claude per job type.

tmux is stubbed; the branch logic (reuse idle, overflow when busy, replace a
finished one or one born before the daily restart boundary) is real."""

from datetime import datetime

import pytest

from cc_tmux_api import workers


@pytest.fixture
def desk(monkeypatch, tmp_path):
    calls = {"sent": [], "killed": [], "spawned": []}
    state = {"sessions": [], "status": "idle"}
    monkeypatch.setattr(workers, "PREFIX", "test-")
    monkeypatch.setattr(workers, "PROMPT_DIR", tmp_path)
    monkeypatch.setattr(workers, "_handed", {})
    monkeypatch.setattr(workers, "_sessions_full", lambda: state["sessions"])
    monkeypatch.setattr(workers, "status_of", lambda s: state["status"])
    monkeypatch.setattr(workers, "send_text", lambda s, t: calls["sent"].append((s, t)))
    monkeypatch.setattr(workers, "kill", lambda s: calls["killed"].append(s))

    def spawn(title, prompt, workdir=None, kind="task", env=None):
        calls["spawned"].append((title, prompt, kind, env))
        return {"session": f"test-{kind}-new", "title": title}

    monkeypatch.setattr(workers, "spawn", spawn)
    monkeypatch.setattr(workers, "restart_cutoff", lambda: 1000.0)
    return calls, state


def _session(created=2000, kind="resident", title="desk"):
    return {"name": "test-desk-1", "created": created, "kind": kind, "title": title,
            "owner": "test-", "sid": "", "workdir": "", "attached": False}


def test_no_resident_spawns_one_with_the_compact_window(desk):
    calls, _ = desk
    r = workers.submit("desk", "job A")
    assert r["reused"] is False
    assert calls["spawned"] == [("desk", "job A", "resident", workers.RESIDENT_ENV)]
    assert workers.RESIDENT_ENV == {"CLAUDE_CODE_AUTO_COMPACT_WINDOW": "200000"}


def test_idle_resident_gets_the_job_typed_in_through_a_file(desk, tmp_path):
    calls, state = desk
    state["sessions"] = [_session()]
    r = workers.submit("desk", "job B\nline 2")
    assert r == {"session": "test-desk-1", "title": "desk", "reused": True}
    assert calls["spawned"] == [] and calls["killed"] == []
    (session, text), = calls["sent"]
    assert session == "test-desk-1" and text.startswith(workers.JOB_SEPARATOR)
    assert (tmp_path / "test-desk-1-job.md").read_text() == "job B\nline 2"


def test_a_job_just_handed_in_counts_as_busy(desk):
    calls, state = desk
    state["sessions"] = [_session()]
    workers.submit("desk", "job 1")
    r = workers.submit("desk", "job 2", overflow_title="one-off 2")
    assert r["overflow"] is True
    assert calls["spawned"] == [("one-off 2", "job 2", "task", None)]
    assert len(calls["sent"]) == 1


@pytest.mark.parametrize("status", ["working", "waiting", "unknown"])
def test_busy_resident_overflows_to_a_one_off_worker(desk, status):
    calls, state = desk
    state["sessions"], state["status"] = [_session()], status
    r = workers.submit("desk", "job C", overflow_title="draft reply x")
    assert r["overflow"] is True
    assert calls["spawned"] == [("draft reply x", "job C", "task", None)]
    assert calls["sent"] == [] and calls["killed"] == []


def test_finished_resident_is_replaced(desk):
    calls, state = desk
    state["sessions"], state["status"] = [_session()], "done"
    workers.submit("desk", "job D")
    assert calls["killed"] == ["test-desk-1"]
    assert calls["spawned"][0][2] == "resident"


def test_idle_resident_born_before_the_daily_restart_is_replaced(desk):
    calls, state = desk
    state["sessions"] = [_session(created=500)]
    workers.submit("desk", "job E")
    assert calls["killed"] == ["test-desk-1"] and calls["sent"] == []
    assert calls["spawned"][0][:3] == ("desk", "job E", "resident")


def test_only_resident_kind_with_the_exact_title_is_reused(desk):
    calls, state = desk
    state["sessions"] = [_session(kind="task"), _session(title="desk 2")]
    workers.submit("desk", "job F")
    assert calls["sent"] == [] and calls["spawned"][0][2] == "resident"


def test_restart_cutoff_is_the_latest_boundary(monkeypatch):
    monkeypatch.setattr(workers, "RESIDENT_RESTART_AT", "07:00")
    before = datetime(2026, 12, 7, 6, 59)
    after = datetime(2026, 12, 7, 7, 1)
    assert workers.restart_cutoff(before) == datetime(2026, 12, 6, 7, 0).timestamp()
    assert workers.restart_cutoff(after) == datetime(2026, 12, 7, 7, 0).timestamp()
