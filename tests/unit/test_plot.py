"""U-SH-PLOT: script and suite plots write PNGs."""

from __future__ import annotations

import json
from pathlib import Path

import colosseum as col
import pytest
from colosseum.config import load_config
from colosseum.context import get_context
from colosseum.database import VerificationRecord
from colosseum.runner.paths import ensure_runtime_ready
from colosseum.runner.suite import run_suite
from colosseum_shared.plot import _margin_percent

pytestmark = pytest.mark.plot

_CONFIG = Path(__file__).resolve().parents[2] / "examples" / "configs" / "config.shared.sim.toml"
_PNG_SIGNATURE = b"\x89PNG"


@col.measurement(multi_row=True)
def _ripple_mv(*, key: str, row_index: int) -> float:
    return [12.0, 14.5, 13.1][row_index]


def test_script_plots_write_pngs(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.chdir(tmp_path)
    load_config(_CONFIG)
    ensure_runtime_ready(get_context())
    for row_index in range(3):
        _ripple_mv(key="ripple", row_index=row_index)
    col.shared.verify.verify_field(key="ripple", maximum=14.0)
    col.shared.measure_value(key="rail_v", value=3.3)
    col.shared.verify.verify_field(key="rail_v", expected_val=3.3, tolerance=0.1)

    paths = [
        col.shared.plot.plot_verification_margins(),
        col.shared.plot.plot_verification_outcomes(),
        col.shared.plot.plot_measurement("ripple"),
    ]

    plots_dir = col.run.output_dir() / "plots"
    for path in paths:
        assert path is not None and path.parent == plots_dir
        assert path.read_bytes().startswith(_PNG_SIGNATURE)


def test_margin_uses_both_bounds_of_a_signed_band() -> None:
    row = VerificationRecord(
        domain="shared", command="verify_field", key="rail_v",
        expected=3.2, actual=3.35, compare_op="GELE", tolerance="+0.2",
    )
    assert _margin_percent(row) == pytest.approx(25.0)


def test_suite_plots_write_pngs_from_teardown(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.chdir(tmp_path)
    (tmp_path / "case.py").write_text(
        "import colosseum as col\n"
        "def main():\n"
        "    col.shared.measure_value(key='rail_v', value=3.3 + 0.1 * col.suite.current_slot().repeat_index)\n"
        "    col.shared.verify.verify_field(key='rail_v', minimum=3.0, maximum=3.35)\n",
        encoding="utf-8",
    )
    (tmp_path / "teardown.py").write_text(
        "import json\n"
        "import colosseum as col\n"
        "def main():\n"
        "    plot = col.shared.plot\n"
        "    paths = [plot.plot_suite_pass_fail(), plot.plot_suite_verification_margins(),\n"
        "             plot.plot_measurement_trend('rail_v'), plot.plot_failure_pareto(), plot.plot_slot_durations()]\n"
        "    (col.suite.output_dir() / 'plots.json').write_text(json.dumps([str(p) for p in paths]))\n",
        encoding="utf-8",
    )
    suite = tmp_path / "suite.toml"
    suite.write_text(
        'name = "plots"\ntests = [{path = "case.py", repeat_count = 3}]\nteardown = ["teardown.py"]\n',
        encoding="utf-8",
    )

    with pytest.raises(SystemExit):
        run_suite(suite, _CONFIG)

    container = next((tmp_path / "outputs").iterdir())
    saved = json.loads((container / "plots.json").read_text(encoding="utf-8"))
    pngs = {path.name: path for path in container.glob("*teardown*/plots/*.png")}
    assert sorted(pngs) == sorted(Path(path).name for path in saved)
    for path in pngs.values():
        assert path.read_bytes().startswith(_PNG_SIGNATURE)
