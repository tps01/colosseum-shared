"""PNG plots of script and suite results (``col.shared.plot``).

Script plots read the current run's evidence; call them at the end of a script,
before ``col.endex()``. Suite plots read finished slots through ``col.suite``;
call them from the suite teardown script. Each plot saves a PNG, by default as
``plots/<name>.png`` in the current output folder, and returns its path. With no
data to draw or no output folder (no-artifacts mode) it logs a warning and
returns ``None``. Plots never affect the verdict.

Margins are the signed distance from the measured value to its nearest limit,
in percent: positive inside the limits, negative outside. Two-sided limits are
scaled by the window width, one-sided and exact limits by the limit itself.
"""

from __future__ import annotations

import math
from collections import Counter
from pathlib import Path
from typing import TYPE_CHECKING

import colosseum.run as run_info
import colosseum.suite as suite_info
from colosseum.database import DatabaseManager, read_measurements, read_verifications
from colosseum.decorators import gele_limits
from colosseum.logging import get_logger

if TYPE_CHECKING:
    from collections.abc import Callable

    from colosseum.database import MeasurementRecord, VerificationRecord
    from colosseum.suite import SlotInfo
    from matplotlib.axes import Axes
    from matplotlib.axis import Axis

_logger = get_logger("colosseum.shared")

_GREEN = "#2e7d32"
_RED = "#c62828"
_ORANGE = "#ef6c00"
_GRAY = "#757575"
_AMBER = "#f9a825"
_BLUE = "#1565c0"
_PURPLE = "#6a1b9a"
_TEAL = "#00838f"
_STATUS_COLORS = {"PASS": _GREEN, "FAIL": _RED, "ERROR": _ORANGE, "BLOCKED": _GRAY, "INCOMPLETE": _AMBER}
_PHASE_COLORS = {"setup": _BLUE, "test": _GREEN, "between_tests": _PURPLE, "teardown": _TEAL}
_FIGSIZE_IN = (8.0, 4.5)
_DPI = 120
_BAR_WIDTH = 0.4
_OPTIONAL_ALPHA = 0.45
_SLOT_DB_NAME = "execution.sqlite"
_NO_DATA = "Skipping %s plot: nothing to plot"


def _save(name: str, path: str | Path | None, draw: Callable[[Axes], None]) -> Path | None:
    if path is None:
        output_dir = run_info.output_dir()
        if output_dir is None:
            _logger.warning("Skipping %s plot: no output folder in no-artifacts mode", name)
            return None
        path = output_dir / "plots" / f"{name}.png"
    from matplotlib.figure import Figure

    target = Path(path)
    target.parent.mkdir(parents=True, exist_ok=True)
    figure = Figure(figsize=_FIGSIZE_IN, layout="constrained")
    draw(figure.subplots())
    figure.savefig(target, dpi=_DPI)
    _logger.info("Saved %s plot to %s", name, target)
    return target


def _integer_ticks(axis: Axis) -> None:
    from matplotlib.ticker import MaxNLocator

    axis.set_major_locator(MaxNLocator(integer=True))


def _number(value: object) -> float | None:
    if isinstance(value, bool) or not isinstance(value, (int, float)) or not math.isfinite(value):
        return None
    return float(value)


def _limits(row: VerificationRecord) -> tuple[float | None, float | None]:
    expected = _number(row.expected)
    if expected is None:
        return None, None
    if row.compare_op in {"GE", "GT"}:
        return expected, None
    if row.compare_op in {"LE", "LT"}:
        return None, expected
    if row.compare_op == "GELE":
        return gele_limits(expected, row.tolerance)
    if row.compare_op == "EQ":
        return expected, expected
    return None, None


def _margin_percent(row: VerificationRecord) -> float | None:
    actual = _number(row.actual)
    low, high = _limits(row)
    if actual is None or (low is None and high is None):
        return None
    candidates = [] if low is None else [(actual - low, low)]
    if high is not None:
        candidates.append((high - actual, high))
    margin, nearest = min(candidates)
    scale = high - low if low is not None and high is not None and high > low else abs(nearest) or 1.0
    return 100.0 * margin / scale


def _draw_limits(axis: Axes, rows: list[VerificationRecord]) -> None:
    for row in rows:
        for limit in _limits(row):
            if limit is not None:
                axis.axhline(limit, color=_STATUS_COLORS.get(row.status, _GRAY), linestyle="--", linewidth=1.0)


def _slot_label(slot: SlotInfo) -> str:
    parts = [slot.script_path.stem]
    if slot.cycle_index is not None:
        parts.append(f"c{slot.cycle_index}")
    if slot.repeat_index is not None:
        parts.append(f"r{slot.repeat_index}")
    return " ".join(parts)


def _slot_evidence(slot: SlotInfo) -> tuple[list[MeasurementRecord], list[VerificationRecord]]:
    db_path = None if slot.output_dir is None else slot.output_dir / _SLOT_DB_NAME
    if db_path is None or not db_path.is_file():
        return [], []
    db = DatabaseManager()
    db.open_readonly(db_path)
    try:
        return db.fetch_all_measurements(), db.fetch_all_verifications()
    finally:
        db.close()


def plot_verification_margins(path: str | Path | None = None) -> Path | None:
    """Plot how close each numeric verification in this script came to its limits.

    One bar per verification with numeric evidence and limits, colored by status.
    Bars right of zero are inside the limits.

    :param path: Where to save the PNG; defaults to ``plots/verification_margins.png``.
    :type path: str | Path | None, optional

    :returns: The saved PNG, or ``None`` when nothing was plotted.
    :rtype: Path | None
    """
    rows = [(row, margin) for row in read_verifications() if (margin := _margin_percent(row)) is not None]
    if not rows:
        _logger.warning(_NO_DATA, "verification_margins")
        return None

    def draw(axis: Axes) -> None:
        axis.barh(
            range(len(rows)),
            [margin for _, margin in rows],
            color=[_STATUS_COLORS.get(row.status, _GRAY) for row, _ in rows],
        )
        axis.set_yticks(range(len(rows)), [row.key for row, _ in rows])
        axis.axvline(0.0, color="black", linewidth=1.0)
        axis.invert_yaxis()
        axis.set_xlabel("Margin to nearest limit (%)")
        axis.set_title(f"Verification margins: {run_info.name()}")

    return _save("verification_margins", path, draw)


def plot_verification_outcomes(path: str | Path | None = None) -> Path | None:
    """Plot this script's verification counts by status, required next to optional.

    :param path: Where to save the PNG; defaults to ``plots/verification_outcomes.png``.
    :type path: str | Path | None, optional

    :returns: The saved PNG, or ``None`` when the script recorded no verifications.
    :rtype: Path | None
    """
    counts = Counter((row.status, row.optional) for row in read_verifications())
    if not counts:
        _logger.warning(_NO_DATA, "verification_outcomes")
        return None
    statuses = [status for status in _STATUS_COLORS if any(key[0] == status for key in counts)]
    statuses += sorted({status for status, _ in counts} - set(statuses))

    def draw(axis: Axes) -> None:
        positions = range(len(statuses))
        colors = [_STATUS_COLORS.get(status, _GRAY) for status in statuses]
        required = [counts[status, False] for status in statuses]
        optional = [counts[status, True] for status in statuses]
        axis.bar([x - _BAR_WIDTH / 2 for x in positions], required, _BAR_WIDTH, color=colors, label="Required")
        axis.bar(
            [x + _BAR_WIDTH / 2 for x in positions], optional, _BAR_WIDTH,
            color=colors, alpha=_OPTIONAL_ALPHA, hatch="//", label="Optional",
        )
        axis.set_xticks(list(positions), statuses)
        axis.set_ylabel("Verifications")
        _integer_ticks(axis.yaxis)
        axis.legend()
        axis.set_title(f"Verification outcomes: {run_info.name()}")

    return _save("verification_outcomes", path, draw)


def plot_measurement(key: str, path: str | Path | None = None) -> Path | None:
    """Plot one numeric measurement of this script across its row indexes.

    Limits from verifications of the same key are drawn as dashed lines, so
    limits filled in from a parameters file appear too.

    :param key: Measurement key.
    :type key: str
    :param path: Where to save the PNG; defaults to ``plots/measurement_<key>.png``.
    :type path: str | Path | None, optional

    :returns: The saved PNG, or ``None`` when the key has no numeric values.
    :rtype: Path | None
    """
    name = f"measurement_{key}"
    points = [
        (row.row_index, value, row.units)
        for row in read_measurements()
        if row.key == key and (value := _number(row.value)) is not None
    ]
    if not points:
        _logger.warning(_NO_DATA, name)
        return None
    limits = [row for row in read_verifications() if row.key == key]

    def draw(axis: Axes) -> None:
        axis.plot([x for x, _, _ in points], [y for _, y, _ in points], marker="o", color=_BLUE)
        _draw_limits(axis, limits)
        axis.set_xlabel("Row index")
        _integer_ticks(axis.xaxis)
        axis.set_ylabel(f"{key} ({points[0][2]})" if points[0][2] else key)
        axis.set_title(f"{key}: {run_info.name()}")

    return _save(name, path, draw)


def plot_suite_pass_fail(path: str | Path | None = None) -> Path | None:
    """Plot how many finished test slots passed, failed or were interrupted.

    :param path: Where to save the PNG; defaults to ``plots/suite_pass_fail.png``.
    :type path: str | Path | None, optional

    :returns: The saved PNG, or ``None`` before any test slot finished.
    :rtype: Path | None
    """
    counts = suite_info.counts()
    if not counts.get("total"):
        _logger.warning(_NO_DATA, "suite_pass_fail")
        return None
    outcomes = [status for status in ("PASS", "FAIL", "INCOMPLETE") if status.lower() in counts]

    def draw(axis: Axes) -> None:
        bars = axis.bar(
            outcomes,
            [counts[status.lower()] for status in outcomes],
            color=[_STATUS_COLORS[status] for status in outcomes],
        )
        axis.bar_label(bars, [f"{counts[status.lower() + '_percent']:.0f}%" for status in outcomes])
        axis.set_ylabel("Test slots")
        _integer_ticks(axis.yaxis)
        axis.set_title(f"Suite results: {suite_info.name()}")

    return _save("suite_pass_fail", path, draw)


def plot_suite_verification_margins(path: str | Path | None = None) -> Path | None:
    """Plot each verification key's margins across all finished test slots.

    One column per key and one point per slot, colored by status. Points above
    zero are inside the limits; a spread-out column is a check that varies run to run.

    :param path: Where to save the PNG; defaults to ``plots/suite_verification_margins.png``.
    :type path: str | Path | None, optional

    :returns: The saved PNG, or ``None`` when no slot has numeric verifications.
    :rtype: Path | None
    """
    points = [
        (row.key, margin, row.status)
        for slot in suite_info.test_slots()
        for row in _slot_evidence(slot)[1]
        if (margin := _margin_percent(row)) is not None
    ]
    if not points:
        _logger.warning(_NO_DATA, "suite_verification_margins")
        return None
    keys = list(dict.fromkeys(key for key, _, _ in points))

    def draw(axis: Axes) -> None:
        axis.scatter(
            [keys.index(key) for key, _, _ in points],
            [margin for _, margin, _ in points],
            color=[_STATUS_COLORS.get(status, _GRAY) for _, _, status in points],
        )
        axis.axhline(0.0, color="black", linewidth=1.0)
        axis.set_xticks(range(len(keys)), keys, rotation=30, ha="right")
        axis.set_ylabel("Margin to nearest limit (%)")
        axis.set_title(f"Verification margins across slots: {suite_info.name()}")

    return _save("suite_verification_margins", path, draw)


def plot_measurement_trend(key: str, path: str | Path | None = None) -> Path | None:
    """Plot one numeric measurement across finished test slots (repeats and cycles).

    Slots are labeled ``<script> c<cycle> r<repeat>``. Limits from the last
    slot's verifications of the same key are drawn as dashed lines.

    :param key: Measurement key.
    :type key: str
    :param path: Where to save the PNG; defaults to ``plots/trend_<key>.png``.
    :type path: str | Path | None, optional

    :returns: The saved PNG, or ``None`` when no slot recorded the key.
    :rtype: Path | None
    """
    name = f"trend_{key}"
    labels: list[str] = []
    values: list[float] = []
    limits: list[VerificationRecord] = []
    for slot in suite_info.test_slots():
        measurements, verifications = _slot_evidence(slot)
        slot_values = [
            value for row in measurements if row.key == key and (value := _number(row.value)) is not None
        ]
        if slot_values:
            labels += [_slot_label(slot)] * len(slot_values)
            values += slot_values
            limits = [row for row in verifications if row.key == key]
    if not values:
        _logger.warning(_NO_DATA, name)
        return None

    def draw(axis: Axes) -> None:
        axis.plot(range(len(values)), values, marker="o", color=_BLUE)
        _draw_limits(axis, limits)
        axis.set_xticks(range(len(labels)), labels, rotation=30, ha="right")
        axis.set_ylabel(key)
        axis.set_title(f"{key} across slots: {suite_info.name()}")

    return _save(name, path, draw)


def plot_failure_pareto(limit: int = 10, path: str | Path | None = None) -> Path | None:
    """Plot the most frequent required verification failures, largest first.

    Uses ``col.suite.common_failures()``, so only tests that ran more than once
    count. The line shows the cumulative share of all plotted failures.

    :param limit: Maximum failures shown.
    :type limit: int, optional
    :param path: Where to save the PNG; defaults to ``plots/failure_pareto.png``.
    :type path: str | Path | None, optional

    :returns: The saved PNG, or ``None`` when no repeated test failed.
    :rtype: Path | None
    """
    failures = suite_info.common_failures(limit)
    if not failures:
        _logger.warning(_NO_DATA, "failure_pareto")
        return None

    def draw(axis: Axes) -> None:
        counts = [int(failure["count"]) for failure in failures]
        labels = [f"{failure['script']}: {failure['key']}" for failure in failures]
        positions = range(len(failures))
        axis.bar(positions, counts, color=_RED)
        axis.set_xticks(positions, labels, rotation=30, ha="right")
        axis.set_ylabel("Failed slots")
        _integer_ticks(axis.yaxis)
        cumulative = axis.twinx()
        running = [sum(counts[: index + 1]) for index in positions]
        cumulative.plot(positions, [100.0 * total / running[-1] for total in running], marker="o", color="black")
        cumulative.set_ylim(0, 105)
        cumulative.set_ylabel("Cumulative share (%)")
        axis.set_title(f"Most frequent failures: {suite_info.name()}")

    return _save("failure_pareto", path, draw)


def plot_slot_durations(path: str | Path | None = None) -> Path | None:
    """Plot how long each finished slot took, colored by phase.

    The running slot (usually the teardown calling this) is not included.

    :param path: Where to save the PNG; defaults to ``plots/slot_durations.png``.
    :type path: str | Path | None, optional

    :returns: The saved PNG, or ``None`` before any slot finished.
    :rtype: Path | None
    """
    slots = [slot for slot in suite_info.slots() if slot.duration_seconds is not None]
    if not slots:
        _logger.warning(_NO_DATA, "slot_durations")
        return None

    def draw(axis: Axes) -> None:
        axis.barh(
            range(len(slots)),
            [slot.duration_seconds or 0.0 for slot in slots],
            color=[_PHASE_COLORS.get(slot.phase, _GRAY) for slot in slots],
        )
        axis.set_yticks(range(len(slots)), [f"{slot.phase}: {_slot_label(slot)}" for slot in slots])
        axis.invert_yaxis()
        axis.set_xlabel("Duration (s)")
        axis.set_title(f"Slot durations: {suite_info.name()}")

    return _save("slot_durations", path, draw)
