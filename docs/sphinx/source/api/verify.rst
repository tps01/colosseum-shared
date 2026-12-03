.. _verification-recipes:

Verification recipes
--------------------

Each fragment is a complete procedure body or can be copied into an existing
procedure. See :doc:`/guides/evidence_workflows` for a combined demonstration.

Verify a numeric measurement: numeric.py
----------------------------------------

::

   import colosseum as col

   def main() -> None:
       col.shared.measure_value(key="rail_v", value=3.3)
       col.shared.verify.verify_field(key="rail_v", minimum=3.2, maximum=3.4)

Expected: one measurement, one required PASS, exit 0. This records a literal,
not a physical measurement. Use distinct keys: Shared field/regex checks select
the latest match across all domains and commands.

Wait for a log message: log_check.py
------------------------------------

::

   from pathlib import Path
   from tempfile import TemporaryDirectory
   import colosseum as col

   def main() -> None:
       with TemporaryDirectory() as directory:
           log = Path(directory) / "device.log"
           log.write_text("device ready\n", encoding="utf-8")
           match = col.shared.verify.wait_for_log_line(str(log), pattern=r"device ready", timeout_s=1.0)
           col.shared.measure_value(key="ready_line", value=match)
           col.shared.verify.verify_field(key="ready_line", expected_val="device ready")

Expected: PASS and exit 0. In a live procedure, trigger the producer before
polling. The helper returns ``None`` at timeout; recording and verifying its
return makes the timeout affect acceptance. It is an undecorated helper,
so it still polls in dry-run or replay mode. ``timeout_s=0`` looks at the
file once (no sleep). ``wait_for_new_file(..., timeout_s=0)`` does not look
at all and always returns ``None``.

Verify that a new file appeared: new_file.py
--------------------------------------------

::

   from pathlib import Path
   from tempfile import TemporaryDirectory
   import colosseum as col

   def main() -> None:
       with TemporaryDirectory() as directory:
           before = col.shared.verify.snapshot_files(directory, pattern="*.txt")
           (Path(directory) / "result.txt").write_text("done", encoding="utf-8")
           col.shared.verify.verify_new_file(key="created", directory=directory, before=before, pattern="*.txt", timeout_s=1.0)

Expected: one required PASS and exit 0. Capture ``before`` before the action
under test. A new path establishes appearance, not that writing is complete.
See :doc:`/guides/evidence_workflows` for timing and replay.

Numeric comparison rules
------------------------

Bounds are inclusive and must be finite and ordered. Supply either
``expected_val`` and ``tolerance`` or ``minimum``/``maximum``. Invalid,
ambiguous, or missing comparison arguments record ERROR. Numeric tolerance
must be finite and nonnegative. Integer evidence and integer expectations
can compare exactly. See :doc:`/guides/evidence_workflows` for replay limits.
