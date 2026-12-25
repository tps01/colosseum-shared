Getting started
===============

``colosseum-shared`` records and checks values through ``col.shared.*``. It does
not talk to instruments and registers **no** TOML config sections. Install the
wheel into the same virtual environment as ``colosseum-core``. Pair it with
equipment, host, messaging, or gui config from those packages when those APIs
are also used.

1. Config
---------

An empty or comment-only file is enough when you only call ``col.shared.*``::

   # config.shared.sim.toml — no [shared.*] tables

2. Procedure + verification
---------------------------

Save **shared_smoke.py** beside the config file::

   import colosseum as col

   def main() -> None:
       col.shared.wait(duration=0.1, message="Waiting for DUT startup")
       col.shared.measure_value(key="uut_version", value="v1.2.3")
       col.shared.regex.verify_match(key="uut_version", pattern=r"v\d+\.\d+\.\d+")
       col.shared.verify.verify_field(key="uut_version", expected_val="v1.2.3")
       col.shared.measure_mark(key="t0")
       col.shared.verify.verify_elapsed(key="budget", mark_key="t0", maximum_s=30.0)

Expected: exit 0 with required PASS checks for the version and the elapsed
budget. For the full catalog (files, prompts, m-of-n, wall-clock deltas), see
:doc:`evidence_workflows`. To chart results at the end of a script or suite,
see :doc:`plotting`.

3. Run
------

::

   colosseum run shared_smoke.py -g config.shared.sim.toml

Framework docs: `core hub <https://tps01.github.io/colosseum-core/>`__.
