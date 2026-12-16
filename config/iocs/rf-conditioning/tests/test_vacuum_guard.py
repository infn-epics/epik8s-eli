from vacuum_guard import VacuumGuard


def _feed(guard, readings, start=0.0):
    """readings: (value, valid) once a second."""
    for k, (value, valid) in enumerate(readings):
        guard.update(0, value, valid, start + k, 1e-7, 0.8e-7, start + k)


def test_polling_the_same_reading_again_is_not_a_second_reading():
    guard = VacuumGuard(1)
    for now in (0.0, 0.1, 0.2, 0.3):
        guard.update(0, 1.0, True, 5.0, 1e-7, 0.8e-7, now)
    assert guard.trip is None and guard.doubtful == 0


def test_between_the_two_levels_neither_trips_nor_comes_back():
    guard = VacuumGuard(1)
    _feed(guard, [(0.9e-7, True)] * 5)
    assert guard.trip is None and not guard.may_reenable


def test_invalid_between_two_high_readings_does_not_hide_them():
    guard = VacuumGuard(1)
    _feed(guard, [(5.0, True), (5.0, False), (5.0, True)])
    assert guard.trip == 0


def test_a_frozen_reading_trips():
    guard = VacuumGuard(1)
    for now in range(40):
        guard.update(0, 1e-9, True, 0.0, 1e-7, 0.8e-7, float(now))
    assert guard.trip == 0 and guard.pumps[0].reason == "not updating"


def test_switching_conditioning_on_after_a_pause_starts_clean():
    guard = VacuumGuard(1)
    _feed(guard, [(1e-9, True)] * 5)
    _feed(guard, [(1e-9, False)], start=5000.0)
    assert guard.trip is None and not guard.may_reenable


def test_nan_is_not_a_good_reading():
    guard = VacuumGuard(1)
    _feed(guard, [(float("nan"), True)] * 5)
    assert not guard.may_reenable
