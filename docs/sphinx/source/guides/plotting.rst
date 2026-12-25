Plotting results
================

``col.shared.plot`` turns recorded evidence into PNG charts. Script plots
describe the script that is running; call them at the end of ``main()``, before
``col.endex()`` if the script calls it. Suite plots describe the finished test
slots; call them from the suite teardown script, which runs after every test
slot.

Each plot saves ``plots/<name>.png`` in the current output folder and returns
the path. Pass ``path=`` to save somewhere else. When there is nothing to draw,
or in no-artifacts mode with no ``path=``, a plot logs a warning and returns
``None``. Plots only read evidence; they never change the verdict.

The images below come from ``examples/plots/``, a five-repeat suite on the
simulated config whose readings drift a little each repeat::

   cd examples/plots
   colosseum run-suite suite.toml -g ../configs/config.shared.sim.toml

Margins
-------

Margin plots show how close each numeric value came to its limits, as a percent:
positive is inside, zero is on a limit and negative is outside. Two-sided limits
(``expected_val`` with ``tolerance``, or ``minimum`` with ``maximum``) are
scaled by the window width; one-sided limits (``minimum`` or ``maximum``) by the
limit itself. Bars and points are colored by status. Verifications without
numeric evidence and limits, such as regex matches, are left out.

Script plots
------------

Verification margins
~~~~~~~~~~~~~~~~~~~~

*Which checks in this run were close to failing?* A short green bar passed with
little room to spare.

::

   col.shared.plot.plot_verification_margins()

.. image:: ../_static/plots/verification_margins.png
   :alt: Horizontal bars of margin per verification, two red bars left of zero

Verification outcomes
~~~~~~~~~~~~~~~~~~~~~

*How many checks passed, failed or errored, and which failures were optional?*
Hatched bars are optional verifications, which do not fail the run.

::

   col.shared.plot.plot_verification_outcomes()

.. image:: ../_static/plots/verification_outcomes.png
   :alt: Grouped bars of required and optional verification counts by status

Measurement
~~~~~~~~~~~

*What did a measurement look like across its rows?* Use it for measurements
recorded with ``row_index`` (a sweep or a sampled series). Dashed lines are the
limits of verifications on the same key, including limits filled in from a
parameters file. Here ``verify_field`` checked only the latest row and passed,
while the plot shows row 2 above the limit.

::

   col.shared.plot.plot_measurement("ripple_mv")

.. image:: ../_static/plots/measurement_ripple_mv.png
   :alt: Line of ripple values by row index with a dashed limit at 15

Suite plots
-----------

Pass and fail
~~~~~~~~~~~~~

*How did the test slots do overall?* Counts and percentages match the suite
``summary.txt``.

::

   col.shared.plot.plot_suite_pass_fail()

.. image:: ../_static/plots/suite_pass_fail.png
   :alt: Bars of three passing and two failing test slots

Verification margins across slots
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

*Which checks are marginal or vary from run to run?* One column per
verification key, one point per test slot. A tall column is an unstable
reading; a column drifting toward zero is about to start failing.

::

   col.shared.plot.plot_suite_verification_margins()

.. image:: ../_static/plots/suite_verification_margins.png
   :alt: Columns of margin points per key with some points below zero

Measurement trend
~~~~~~~~~~~~~~~~~

*How did one reading change across repeats and cycles?* Slots are labeled
``<script> c<cycle> r<repeat>``. Dashed lines are the limits from the last slot
that recorded the key.

::

   col.shared.plot.plot_measurement_trend("board_temp_c")

.. image:: ../_static/plots/trend_board_temp_c.png
   :alt: Board temperature rising across five repeats past a dashed limit

Failure Pareto
~~~~~~~~~~~~~~

*Which failures happen most?* Bars are the required verification failures from
``col.suite.common_failures()``, largest first; the line is their cumulative
share. Only tests run more than once (``repeat_count`` or ``cycle_count``) are
counted. ``limit=`` caps the number of bars.

::

   col.shared.plot.plot_failure_pareto(limit=5)

.. image:: ../_static/plots/failure_pareto.png
   :alt: Two failure bars, board temperature twice and the 3.3 V rail once

Slot durations
~~~~~~~~~~~~~~

*Where did the suite spend its time?* One bar per finished slot, colored by
phase (setup, test, between tests). The running teardown is not included.

::

   col.shared.plot.plot_slot_durations()

.. image:: ../_static/plots/slot_durations.png
   :alt: Horizontal bars of slot run time, setup in blue and tests in green

Putting it together
-------------------

A teardown script that plots the suite and keeps the trend next to the suite
summary::

   import colosseum as col

   def main() -> None:
       col.shared.plot.plot_suite_pass_fail()
       col.shared.plot.plot_suite_verification_margins()
       col.shared.plot.plot_failure_pareto()
       col.shared.plot.plot_slot_durations()
       suite_dir = col.suite.output_dir()
       if suite_dir is not None:
           col.shared.plot.plot_measurement_trend("board_temp_c", path=suite_dir / "temp_trend.png")

See :doc:`/api/plot` for signatures.
