"""Simulated power check that drifts each repeat and ends with the script plots.

Run alone or through ``suite.toml`` (see the plotting guide)::

   colosseum run power_check.py -g ../configs/config.shared.sim.toml
"""

import colosseum as col

_RIPPLE_MV = [11.8, 12.6, 14.1, 13.4, 12.1]


@col.measurement(multi_row=True)
def ripple_mv(*, key: str, row_index: int, drift: float) -> float:
    return _RIPPLE_MV[row_index] + drift


def main() -> None:
    run = len(col.suite.test_slots())
    col.shared.measure_value(key="rail_3v3", value=3.30 + 0.03 * run)
    col.shared.verify.verify_field(key="rail_3v3", expected_val=3.3, tolerance=0.1)
    col.shared.measure_value(key="rail_5v0", value=5.02 - 0.01 * run)
    col.shared.verify.verify_field(key="rail_5v0", expected_val=5.0, tolerance=0.25)
    col.shared.measure_value(key="board_temp_c", value=41.0 + 2.5 * run)
    col.shared.verify.verify_field(key="board_temp_c", maximum=47.0)
    col.shared.measure_value(key="fan_rpm", value=1900)
    col.shared.verify.verify_field(key="fan_rpm", minimum=2000, optional=True)
    col.shared.measure_value(key="firmware", value="v2.4.1")
    col.shared.regex.verify_match(key="firmware", pattern=r"v\d+\.\d+\.\d+")
    for row_index in range(len(_RIPPLE_MV)):
        ripple_mv(key="ripple_mv", row_index=row_index, drift=0.3 * run)
    col.shared.verify.verify_field(key="ripple_mv", maximum=15.0)

    col.shared.plot.plot_verification_margins()
    col.shared.plot.plot_verification_outcomes()
    col.shared.plot.plot_measurement("ripple_mv")
