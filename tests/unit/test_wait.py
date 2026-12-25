"""Unit tests for col.shared.wait."""

from __future__ import annotations

import logging
import re
import sys
from importlib import import_module
from pathlib import Path

import colosseum as col
import pytest
from colosseum.config import load_config


def _load(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    config_path = Path(__file__).resolve().parents[2] / "examples" / "configs" / "config.shared.sim.toml"
    monkeypatch.chdir(tmp_path)
    load_config(config_path)


def test_wait_parses_units_and_sleeps(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    _load(tmp_path, monkeypatch)
    slept: list[float] = []
    monkeypatch.setattr("colosseum_shared.wait.time.sleep", slept.append)
    col.shared.wait(duration="250ms")
    assert len(slept) == 1
    assert slept[0] == pytest.approx(0.25)


@pytest.mark.parametrize("progress_bar", [False, True])
def test_wait_logs_message_before_waiting(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, *, progress_bar: bool,
) -> None:
    _load(tmp_path, monkeypatch)
    wait_module = import_module("colosseum_shared.wait")
    events: list[str] = []
    monkeypatch.setattr(wait_module._logger, "info", lambda msg, *args: events.append(msg % args))
    monkeypatch.setattr(wait_module.time, "sleep", lambda _seconds: events.append("sleep"))
    monkeypatch.setattr(wait_module, "_sleep_with_progress", lambda _seconds: events.append("progress"))
    col.shared.wait(duration="250ms", progress_bar=progress_bar, message="Waiting for DUT startup")
    assert "Waiting for DUT startup" in events
    assert events.index("Waiting for DUT startup") < events.index("progress" if progress_bar else "sleep")


def test_wait_progress_bar_ticks(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    _load(tmp_path, monkeypatch)
    ticks = {"n": 0}

    def fake_monotonic() -> float:
        values = [0.0, 0.15, 0.3, 0.3]
        idx = min(ticks["n"], len(values) - 1)
        ticks["n"] += 1
        return values[idx]

    monkeypatch.setattr("colosseum_shared.wait.time.monotonic", fake_monotonic)
    monkeypatch.setattr("colosseum_shared.wait.time.sleep", lambda _s: None)
    col.shared.wait(duration=0.3, progress_bar=True)
    out = capsys.readouterr().out
    assert "[" + ("#" * 40) + "]" in out
    assert out.endswith("0.3/0.3s\n") or "0.3/0.3s\n" in out


def test_wait_progress_bar_stays_below_console_logs(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    _load(tmp_path, monkeypatch)
    console = logging.StreamHandler(sys.stdout)
    console.setFormatter(logging.Formatter("%(message)s"))
    colosseum_logger = logging.getLogger("colosseum")
    colosseum_logger.addHandler(console)
    clock = iter([0.0, 0.15, 0.3])
    monkeypatch.setattr("colosseum_shared.wait.time.monotonic", lambda: next(clock))
    monkeypatch.setattr(
        "colosseum_shared.wait.time.sleep", lambda _s: colosseum_logger.warning("device message"),
    )
    try:
        col.shared.wait(duration=0.3, progress_bar=True)
        assert "emit" not in vars(console)
    finally:
        colosseum_logger.removeHandler(console)
    out = capsys.readouterr().out
    assert re.search(r"device message\n\r\[#{20}-{20}\]   0\.1/0\.3s", out)
    assert out.endswith("0.3/0.3s\n")


def test_wait_progress_bar_zero_duration_returns_immediately(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    _load(tmp_path, monkeypatch)
    slept: list[float] = []
    monkeypatch.setattr("colosseum_shared.wait.time.sleep", slept.append)
    col.shared.wait(duration=0, progress_bar=True)
    assert slept == []
    assert "\r[" not in capsys.readouterr().out


def test_wait_default_uses_plain_sleep_without_bar(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    _load(tmp_path, monkeypatch)
    slept: list[float] = []
    monkeypatch.setattr("colosseum_shared.wait.time.sleep", slept.append)
    col.shared.wait(duration=0.1)
    assert slept == [pytest.approx(0.1)]
    assert "\r[" not in capsys.readouterr().out


def test_wait_rejects_nonfinite(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    _load(tmp_path, monkeypatch)
    slept: list[float] = []

    def fake_sleep(seconds: float) -> None:
        slept.append(seconds)
        if len(slept) > 4:
            raise RuntimeError("stopped non-finite wait")

    monkeypatch.setattr("colosseum_shared.wait.time.sleep", fake_sleep)
    for duration in (float("nan"), float("inf"), float("-inf")):
        with pytest.raises(ValueError, match="finite"):
            col.shared.wait(duration=duration)
    with pytest.raises(ValueError, match="finite"):
        col.shared.wait(duration=float("inf"), progress_bar=True)
    assert slept == []


def test_desktop_skip_is_scoped_to_one_wait(tmp_path, monkeypatch) -> None:
    _load(tmp_path, monkeypatch)
    wait_module = import_module("colosseum_shared.wait")
    monkeypatch.setenv("COLOSSEUM_GUI_WAIT_DIR", str(tmp_path))
    stale = tmp_path / "wait-old.skip"
    stale.touch()
    seen = []
    logs = []

    def skip_current(_seconds):
        active, = tmp_path.glob("wait-*.ready")
        seen.append(active)
        active.with_suffix(".skip").touch()

    monkeypatch.setattr(wait_module.time, "sleep", skip_current)
    monkeypatch.setattr(wait_module._logger, "info", lambda msg, *args: logs.append(msg % args))
    for _ in range(2):
        col.shared.wait(duration=60, allow_skip=True)
    assert len(set(seen)) == 2
    assert list(tmp_path.glob("wait-*")) == [stale]
    assert sum("Operator skipped wait" in log for log in logs) == 2


def test_skippable_wait_does_not_read_redirected_input(tmp_path, monkeypatch) -> None:
    _load(tmp_path, monkeypatch)
    monkeypatch.delenv("COLOSSEUM_GUI_WAIT_DIR", raising=False)
    monkeypatch.setattr("sys.stdin", None)
    slept = []
    monkeypatch.setattr("colosseum_shared.wait.time.sleep", slept.append)
    col.shared.wait(duration=0.25, allow_skip=True)
    assert slept == [0.25]
