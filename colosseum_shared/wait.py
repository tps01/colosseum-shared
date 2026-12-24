"""Timed wait command (``col.shared.wait``)."""

from __future__ import annotations

import logging
import os
import sys
import threading
import time
from contextlib import contextmanager, nullcontext
from math import isfinite
from pathlib import Path
from typing import TYPE_CHECKING
from uuid import uuid4

from colosseum.decorators import command
from colosseum.logging import get_logger

from colosseum_shared.duration import parse_duration

if TYPE_CHECKING:
    from collections.abc import Callable, Iterator

_logger = get_logger("colosseum.shared")


@contextmanager
def _skip_request() -> Iterator[Callable[[], bool] | None]:
    if threading.current_thread() is not threading.main_thread():
        yield None
        return
    if directory := os.environ.get("COLOSSEUM_GUI_WAIT_DIR"):
        ready = Path(directory) / f"wait-{uuid4().hex}.ready"
        skip = ready.with_suffix(".skip")
        try:
            ready.touch(exist_ok=False)
        except OSError as exc:
            _logger.warning("Could not enable Skip wait: %s", exc)
            yield None
            return
        try:
            yield skip.is_file
        finally:
            ready.unlink(missing_ok=True)
            skip.unlink(missing_ok=True)
        return
    if sys.stdin is None or not sys.stdin.isatty():
        yield None
        return

    if sys.platform == "win32":
        import msvcrt

        def requested() -> bool:
            if not msvcrt.kbhit():  # type: ignore[attr-defined]
                return False
            key = msvcrt.getwch()  # type: ignore[attr-defined]
            if key in ("\x00", "\xe0"):
                msvcrt.getwch()  # type: ignore[attr-defined]
            return key.lower() == "s"

        _logger.info("Press S to skip this wait.")
        yield requested
        return

    import select
    import termios
    import tty

    fd = sys.stdin.fileno()
    previous = termios.tcgetattr(fd)
    try:
        tty.setcbreak(fd)
        _logger.info("Press S to skip this wait.")
        yield lambda: bool(select.select([fd], [], [], 0)[0]) and os.read(fd, 1).lower() == b"s"
    finally:
        termios.tcsetattr(fd, termios.TCSANOW, previous)


@contextmanager
def _logs_above_bar(line: Callable[[], str]) -> Iterator[None]:
    """Print console logs on their own line, then redraw the bar below them."""
    wrapped = [
        handler
        for handler in logging.getLogger("colosseum").handlers
        if isinstance(handler, logging.StreamHandler) and not isinstance(handler, logging.FileHandler)
    ]

    def wrap(emit: Callable[[logging.LogRecord], None]) -> Callable[[logging.LogRecord], None]:
        def emit_above_bar(record: logging.LogRecord) -> None:
            if current := line():
                sys.stdout.write("\r" + " " * len(current) + "\r")
            emit(record)
            if current:
                sys.stdout.write("\r" + current)
                sys.stdout.flush()

        return emit_above_bar

    for handler in wrapped:
        handler.emit = wrap(handler.emit)  # type: ignore[method-assign,assignment]
    try:
        yield
    finally:
        for handler in wrapped:
            del handler.emit


def _sleep_with_progress(
    seconds: float,
    *,
    progress_bar: bool = True,
    skip_requested: Callable[[], bool] | None = None,
) -> None:
    if not isfinite(seconds) or seconds < 0:
        raise ValueError(f"duration must be finite and non-negative, got {seconds!r}")
    if seconds == 0:
        return
    width = 40
    line = ""
    start = time.monotonic()
    with _logs_above_bar(lambda: line) if progress_bar else nullcontext():
        while True:
            elapsed = time.monotonic() - start
            if elapsed >= seconds:
                break
            if skip_requested is not None and skip_requested():
                if progress_bar:
                    print(flush=True)
                    line = ""
                _logger.info("Operator skipped wait after %.3f of %.3f s", elapsed, seconds)
                return
            if progress_bar:
                filled = int(width * elapsed / seconds)
                bar = "#" * filled + "-" * (width - filled)
                line = f"[{bar}] {elapsed:5.1f}/{seconds:.1f}s"
                sys.stdout.write("\r" + line)
                sys.stdout.flush()
            time.sleep(min(0.1, seconds - elapsed))
        line = ""
    if progress_bar:
        sys.stdout.write(f"\r[{'#' * width}] {seconds:.1f}/{seconds:.1f}s\n")
        sys.stdout.flush()


@command
def wait(
    *,
    duration: float | int | str,
    progress_bar: bool = False,
    message: str = "",
    allow_skip: bool = False,
) -> None:
    """Block for ``duration``, optionally showing a CLI progress bar.

    :param duration: Wait length. Bare numbers are seconds; strings may use
        ``us``/``µs``, ``ms``, ``s``, ``m``, ``h``, ``d``, ``w`` (e.g. ``500ms``,
        ``1h30m``). Must be finite and nonnegative; zero returns immediately.
    :param progress_bar: When ``True``, print a progress bar to stdout while waiting.
    :param message: Optional operator message logged at INFO before waiting.
    :param allow_skip: Offer S in an interactive terminal or Skip wait in the desktop runner.
    """
    seconds = parse_duration(duration)
    _logger.info("Waiting %s (%.3f s)", duration, seconds)
    if message:
        _logger.info("%s", message)
    if allow_skip and seconds > 0:
        with _skip_request() as requested:
            if requested is not None:
                _sleep_with_progress(seconds, progress_bar=progress_bar, skip_requested=requested)
                return
    if progress_bar:
        _sleep_with_progress(seconds)
    else:
        time.sleep(seconds)
