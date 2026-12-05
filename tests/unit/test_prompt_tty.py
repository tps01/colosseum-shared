"""Regression coverage for single keys on a POSIX terminal."""

import os
import signal
import subprocess
import sys
import time

import pytest

pytestmark = pytest.mark.skipif(sys.platform == "win32", reason="POSIX pseudo-terminal")


@pytest.mark.parametrize(("action", "expected"), [("key", "True"), ("timeout", "False"), ("interrupt", "cancelled")])
def test_press_any_key_on_terminal(action, expected):
    import pty
    import termios

    code = """
from colosseum_shared.prompt._stdin import wait_any_key
try:
    print(wait_any_key(message="operator prompt", timeout_s=1), flush=True)
except KeyboardInterrupt:
    print("cancelled", flush=True)
"""
    master, slave = pty.openpty()
    original = termios.tcgetattr(slave)
    try:
        with subprocess.Popen(
            [sys.executable, "-c", code], stdin=slave, stdout=subprocess.PIPE, text=True,
        ) as child:
            try:
                if action != "timeout":
                    deadline = time.monotonic() + 5
                    while termios.tcgetattr(slave)[3] & termios.ICANON:
                        if child.poll() is not None or time.monotonic() >= deadline:
                            pytest.fail("prompt did not enable single-key input")
                        time.sleep(0.01)
                    assert termios.tcgetattr(slave)[3] & termios.ISIG
                    if action == "key":
                        os.write(master, b"x")
                    else:
                        child.send_signal(signal.SIGINT)
                output, _ = child.communicate(timeout=5)
                assert child.returncode == 0
                assert output.splitlines()[-1] == expected
                assert termios.tcgetattr(slave) == original
            finally:
                if child.poll() is None:
                    child.kill()
    finally:
        os.close(master)
        os.close(slave)
