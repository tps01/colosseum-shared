# Colosseum Shared

[![CI](https://github.com/tps01/colosseum-shared/actions/workflows/ci.yml/badge.svg?branch=develop)](https://github.com/tps01/colosseum-shared/actions/workflows/ci.yml?query=branch%3Adevelop)

## Documentation

API reference (GitHub Pages): <https://tps01.github.io/colosseum-shared/>

Framework hub: <https://tps01.github.io/colosseum-core/>

First-party Colosseum plugin providing `col.shared.*`: timed waits, one-off
measurements, generic verifications, regex checks, text parsing helpers,
operator prompts, and result plots. Protocol clients such as SSH live in `colosseum-messaging`
(`col.messaging.ssh`).

## Install

Download the wheel from [GitHub Releases](https://github.com/tps01/colosseum-shared/releases)
and install it in the same environment as core. Replace `<version>` with the
version number in the downloaded filename. For development, use
`python -m pip install -r requirements.txt`.

```bash
python -m pip install "./colosseum_shared-<version>-py3-none-any.whl"
```

This requires `colosseum-core` `>=0.19.0` and matplotlib, and registers the `shared` namespace
through the `colosseum.plugins` entry point.

## Catalog

| Need | API |
| --- | --- |
| Sleep | `col.shared.wait(duration=…)` |
| Record a literal | `col.shared.measure_value(key=…, value=…)` |
| Record env var | `col.shared.measure_env(key=…, name=…)` + `verify.verify_env` |
| Monotonic elapsed budget | `measure_mark` + `verify.verify_elapsed` |
| Bench UTC time vs a log timestamp | `measure_wall_time` + `verify.verify_wall_time_delta` |
| Equal / ±tolerance | `verify.verify_field` |
| Regex on measurement | `regex.verify_match` |
| File exists / contents | `verify.verify_file_*` |
| Intentional PASS/FAIL | `col.shared.meta.command_*` / `measure_*` / `verify_*` |
| Annotate the run | `col.shared.comment(message=…)` |
| Operator input | `prompt.*` (needs interactive stdin / TTY) |
| Parse floats / KV | `col.shared.parsing.*` (undecorated helpers, not evidence) |
| Chart script or suite results | `col.shared.plot.*` |

See the [plotting guide](https://tps01.github.io/colosseum-shared/guides/plotting.html)
for the script and suite plots.

File reads assume UTF-8. Prompts block on stdin and may require a TTY on Unix.

## Usage

From this repository root, run the complete, non-interactive example:

```bash
colosseum run examples/portable_checks.py -g examples/configs/config.shared.sim.toml
```

It creates its own file fixtures and demonstrates structured fields, parsing,
regex, file and timing checks, and one optional FAIL retained in the results.
Expected exit: 0. See
[portable evidence workflows](https://tps01.github.io/colosseum-shared/guides/evidence_workflows.html)
(including `verify_m_of_n`).

Operator prompts are a separate interactive example:
`colosseum run examples/operator_prompt.py` (requires stdin/TTY; excluded from CI).
Shared field/regex checks choose the latest measurement with the key across all
domains. Use distinct keys for distinct facts. Timing marks are local to the
current timing session; file checks require actual accessible files.

## Results

The plugin uses Colosseum's standard run artifacts. See the
[core output guide](https://tps01.github.io/colosseum-core/guides/output_artifacts.html)
for summaries, evidence queries, and opt-in reports.

## Develop

```bash
pip install -e ../colosseum-core
pip install -r requirements.txt
pytest
ruff check .
mypy
```

See [starter fuzz testing](https://github.com/tps01/colosseum-shared/blob/main/tests/fuzz/README.md)
for seed replay and optional Atheris runs.
