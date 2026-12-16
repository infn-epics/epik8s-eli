"""Vacuum decisions of the RF conditioning: when to stop RF, and when it may come back.

No EPICS in here, so it can be tested without an IOC (../tests).

The pressures arrive with two known faults (seen in the archiver, December 2026):
* a reply cut short loses its exponent, 8.7e-10 arrives as 8.7, marked INVALID;
* a late reply to another command is taken as the pressure, exactly 1.0, with a valid status.
And the ion pump controllers often answer late: the old value stays, marked INVALID, for 5 to 14 s.

So, for each pump:
* above its threshold, up to IMPLAUSIBLE: bad at once;
* above IMPLAUSIBLE: either a fault of the reading or a vacuum accident. Bad at the
  HIGH_READINGS-th valid reading in a row; until then RF does not come back and power is not raised;
* INVALID or missing: nothing is decided, until NO_READING_S without a valid reading: then bad.
RF may come back when every pump gave GOOD_READINGS valid readings in a row below its re-enable level.
"""

import math

IMPLAUSIBLE = 0.01      # mbar: no gauge or pump here reads this in operation
HIGH_READINGS = 2
GOOD_READINGS = 2
NO_READING_S = 30.0
POLL_GAP_S = 10.0       # not looked at for longer (conditioning off): start counting again


class Pump:
    def __init__(self):
        self.stamp = None       # time stamp of the last valid reading counted
        self.polled = None
        self.valid_at = None    # when the last new valid reading was seen
        self.restart()

    def restart(self):
        self.high = self.good = 0
        self.bad = False
        self.reason = ""

    def update(self, value, valid, stamp, threshold, reenable_level, now):
        if self.polled is None or now - self.polled > POLL_GAP_S:
            self.restart()
            self.valid_at = now
            self.stamp = None
        self.polled = now

        if value is None or not valid or not math.isfinite(value):
            if now - self.valid_at >= NO_READING_S:
                self.bad, self.good, self.reason = True, 0, "no valid reading"
            return

        new = stamp != self.stamp
        if new:
            self.stamp, self.valid_at = stamp, now
        elif now - self.valid_at >= NO_READING_S:       # connected, but no longer updating
            self.bad, self.good, self.reason = True, 0, "not updating"
            return

        if value > IMPLAUSIBLE:
            self.good = 0
            self.high += new
            if self.high >= HIGH_READINGS:
                self.bad, self.reason = True, "%.2g mbar" % value
        elif value > threshold:
            self.high = self.good = 0
            self.bad, self.reason = True, "%.2g mbar" % value
        else:
            self.high = 0
            self.bad, self.reason = False, ""
            self.good = self.good + new if value <= reenable_level else 0


class VacuumGuard:
    def __init__(self, count):
        self.pumps = [Pump() for _ in range(count)]

    def update(self, index, value, valid, stamp, threshold, reenable_level, now):
        self.pumps[index].update(value, valid, stamp, threshold, reenable_level, now)

    @property
    def trip(self):
        """Index of a pump that must stop RF, or None."""
        return next((i for i, p in enumerate(self.pumps) if p.bad), None)

    @property
    def doubtful(self):
        """Index of a pump with a very high reading not confirmed yet, or None."""
        return next((i for i, p in enumerate(self.pumps) if p.high and not p.bad), None)

    @property
    def may_reenable(self):
        return all(not p.bad and p.good >= GOOD_READINGS for p in self.pumps)
