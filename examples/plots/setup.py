"""Suite setup: stands in for powering up the bench."""

import colosseum as col


def main() -> None:
    col.shared.wait(duration=0.5, message="Powering up the DUT")
