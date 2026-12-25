"""Suite teardown: plot the finished test slots."""

import colosseum as col


def main() -> None:
    col.shared.plot.plot_suite_pass_fail()
    col.shared.plot.plot_suite_verification_margins()
    col.shared.plot.plot_measurement_trend("board_temp_c")
    col.shared.plot.plot_failure_pareto()
    col.shared.plot.plot_slot_durations()
