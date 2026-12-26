"""Deterministic annual XNPV/XIRR helpers for the V4 remote runner."""
from __future__ import annotations

from math import isfinite


def xnpv(rate, cashflows):
    rate = float(rate)
    if not isfinite(rate) or rate <= -1.0:
        raise ValueError("discount rate must be greater than -100%")
    cashflows = [float(value) for value in cashflows]
    if not all(map(isfinite, cashflows)):
        raise ValueError("Cash flows must be finite")
    return sum(value / ((1.0 + rate) ** index) for index, value in enumerate(cashflows))


def xirr(cashflows, low=-0.9999, high=10.0, iterations=120):
    """Return an annual IRR or None when the cash-flow signs do not bracket a root."""
    values = [float(value) for value in cashflows]
    if not all(map(isfinite, values)) or not isfinite(low) or not isfinite(high):
        raise ValueError("Cash flows and bounds must be finite")
    if not -1 < low < high or iterations <= 0:
        raise ValueError("Invalid annual IRR search bounds or iteration count")
    if not any(value < 0 for value in values) or not any(value > 0 for value in values):
        return None
    # Only the sign matters. For negative rates, evaluate the equivalent
    # terminal value so a long horizon never divides by a tiny discount factor.
    # Exact zero periods at either end do not affect the root for rates above -100%.
    first = next(i for i, value in enumerate(values) if value)
    last = next(i for i, value in enumerate(reversed(values)) if value)
    values = values[first:len(values)-last]
    scale = max(map(abs, values))
    scaled = [value / scale for value in values]

    def balance(rate):
        result = 0.0
        if rate < 0:
            for value in scaled:
                result = result * (1 + rate) + value
        else:
            for value in reversed(scaled):
                result = result / (1 + rate) + value
        return result

    low_value = balance(low)
    if low_value == 0:
        return low
    for _ in range(13):
        high_value = balance(high)
        if high_value == 0:
            return high
        if (low_value < 0) != (high_value < 0):
            break
        high = high * 2.0 + 1.0
        if not isfinite(high):
            return None
    else:
        return None
    for _ in range(iterations):
        mid = low + (high - low) / 2.0
        mid_value = balance(mid)
        if mid_value == 0 or high - low <= 1e-12 * max(1, abs(mid)):
            return mid
        if (low_value < 0) != (mid_value < 0):
            high = mid
        else:
            low, low_value = mid, mid_value
    return None
