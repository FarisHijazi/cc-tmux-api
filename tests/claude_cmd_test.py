"""CC_TMUX_CLAUDE_CMD picks the command that starts claude (e.g. an account router)."""
import pytest

from cc_tmux_api import workers


@pytest.fixture
def typed(monkeypatch, tmp_path):
    sent = []
    monkeypatch.setattr(workers, "_tmux", lambda *a: type("R", (), {"returncode": 0, "stdout": "", "stderr": ""})())
    monkeypatch.setattr(workers, "_sessions", lambda: [])
    monkeypatch.setattr(workers, "send_text", lambda session, text: sent.append(text))
    monkeypatch.setattr(workers, "SESSIONS_DIR", tmp_path / "reg")
    monkeypatch.setattr(workers, "PROMPT_DIR", tmp_path / "prompts")
    monkeypatch.setattr(workers.time, "sleep", lambda s: None)
    return sent


def test_spawn_uses_plain_claude_by_default(typed):
    workers.spawn("t", "do it", "/work")
    assert typed[-1].startswith("claude --dangerously-skip-permissions ")


def test_spawn_uses_configured_launcher(typed, monkeypatch):
    monkeypatch.setattr(workers, "CLAUDE_CMD", "claude-accounts --")
    workers.spawn("t", "do it", "/work")
    assert typed[-1].startswith("claude-accounts -- --dangerously-skip-permissions ")


def test_oneshot_uses_configured_launcher(monkeypatch):
    seen = {}
    monkeypatch.setattr(workers, "CLAUDE_CMD", "claude-accounts --")
    monkeypatch.setattr(workers.subprocess, "run", lambda argv, **kw: seen.setdefault("argv", argv))
    workers.oneshot("hi")
    assert seen["argv"] == ["claude-accounts", "--", "-p", "hi"]
