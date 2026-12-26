from math import floor


def round_half_up(value: float) -> int:
    """Round like the browser's Math.round. Python's round() turns 62.5 into 62, not 63."""
    return floor(value + 0.5)
