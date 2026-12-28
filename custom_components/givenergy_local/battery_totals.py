"""Work out lifetime battery charge and discharge from counters that restart.

The inverter keeps both totals as 32-bit counters of 0.1 kWh. The battery registers
only carry the low 16 bits of each, so they restart from zero every 6553.6 kWh. The
battery throughput total is the full sum of the two, so it shows how many restarts
there have been between them. How those are shared out is chosen by which answer gives
a believable efficiency.
"""

from __future__ import annotations

# All sums are in the registers' own unit of 0.1 kWh, to avoid rounding errors.
_RESTART = 0x10000

# The registers are read at slightly different moments, so allow a 1 kWh mismatch.
_TOLERANCE = 10

# Lifetime discharge as a share of charge. Recordings from real systems range from 0.80
# to 1.025. A wider range would make two answers look believable sooner; with this one,
# there is a single answer up to about 38 MWh of charge, and further for most systems.
_MIN_EFFICIENCY = 0.75
_MAX_EFFICIENCY = 1.05


def lifetime_totals(
    charge: float | None, discharge: float | None, throughput: float | None
) -> tuple[float, float] | None:
    """Return the lifetime (charge, discharge) in kWh, or None without a single believable answer."""
    if charge is None or discharge is None or throughput is None:
        return None

    low_charge = round(charge * 10)
    low_discharge = round(discharge * 10)
    if low_charge == 0 and low_discharge == 0:
        # Some firmware doesn't fill in these registers.
        return None

    missing = round(throughput * 10) - low_charge - low_discharge
    restarts = round(missing / _RESTART)
    if restarts < 0 or abs(missing - restarts * _RESTART) > _TOLERANCE:
        return None

    if restarts == 0:
        return low_charge / 10, low_discharge / 10

    believable = []
    for charge_restarts in range(restarts + 1):
        full_charge = low_charge + charge_restarts * _RESTART
        full_discharge = low_discharge + (restarts - charge_restarts) * _RESTART
        if (
            _MIN_EFFICIENCY * full_charge
            <= full_discharge
            <= _MAX_EFFICIENCY * full_charge
        ):
            believable.append((full_charge / 10, full_discharge / 10))

    return believable[0] if len(believable) == 1 else None
