"""The whole script: what it does to the RF switch."""

import pytest
from simulation import run, steps

GOOD = steps((0, 1e-9, 0))


def test_good_vacuum_leaves_rf_alone(tmp_path):
    rf, pvs = run(tmp_path, {"A": GOOD, "B": GOOD}, 60)
    assert rf == [] and pvs["PUMPS_STATUS"].get() == "All pumps connected"


def test_trip_at_once_above_threshold_and_back_after_two_good_readings(tmp_path):
    rf, pvs = run(tmp_path, {"A": GOOD, "B": steps((0, 1e-9, 0), (10, 5e-7, 0), (20, 1e-9, 0))}, 40)
    assert [v for _, v in rf] == [0, 1]
    assert rf[0][0] == pytest.approx(10, abs=0.3) and rf[1][0] == pytest.approx(21, abs=0.3)
    assert pvs["LAST_INTLK_SOURCE"].get() == "B" and pvs["power"] == pytest.approx(0.95e7)


def test_rf_stays_off_when_the_pressure_rises_past_the_implausible_level(tmp_path):
    """The old script took a pump above 0.01 mbar out of the count and switched RF back on."""
    rf, _ = run(tmp_path, {"A": GOOD, "B": steps((0, 1e-9, 0), (10, 5e-7, 0), (12, 5e-3, 0), (14, 0.5, 0))}, 120)
    assert [v for _, v in rf] == [0]


def test_a_sudden_loss_of_vacuum_trips(tmp_path):
    rf, _ = run(tmp_path, {"A": GOOD, "B": steps((0, 1e-9, 0), (10, 5.0, 0))}, 60)
    assert [v for _, v in rf] == [0] and rf[0][0] == pytest.approx(11, abs=0.3)


@pytest.mark.parametrize("severity", [0, 3])
def test_one_false_reading_does_not_trip(tmp_path, severity):
    rf, _ = run(tmp_path, {"A": GOOD, "B": steps((0, 1e-9, 0), (10, 1.0, severity), (11, 1e-9, 0))}, 60)
    assert rf == []


@pytest.mark.parametrize("severity", [0, 3])
def test_one_false_reading_during_a_trip_does_not_bring_rf_back(tmp_path, severity):
    b = steps((0, 1e-9, 0), (10, 5e-7, 0), (20, 8.7, severity), (21, 5e-7, 0))
    assert [v for _, v in run(tmp_path, {"A": GOOD, "B": b}, 60)[0]] == [0]


def test_late_answers_do_not_trip(tmp_path):
    """Old value kept, INVALID, every other reading: the normal life of the ion pump controllers."""
    b = steps(*[(5 * i, 1e-9, 3 if i % 2 else 0) for i in range(60)], period=5)
    assert run(tmp_path, {"A": GOOD, "B": b}, 290)[0] == []


@pytest.mark.parametrize("value, severity", [(1e-9, 3), (None, 0)])
def test_no_valid_reading_for_long_trips(tmp_path, value, severity):
    rf, pvs = run(tmp_path, {"A": GOOD, "B": steps((0, 1e-9, 0), (10, value, severity))}, 90)
    assert [v for _, v in rf] == [0] and rf[0][0] == pytest.approx(40, abs=2)
    assert "no valid reading" in pvs["PUMPS_STATUS"].get()


def test_power_is_not_raised_while_a_very_high_reading_is_open(tmp_path):
    def raising(pvs):
        pvs["CONDITIONING_TARGET"].set(20)
        pvs["POWER_RAISE_STATUS"].set(1)
        pvs["POWER_RAISE_WAIT"].set(0.1)            # a step every 60 loops
    slow = steps((0, 1.0, 0), period=1000)          # one high reading, never confirmed
    _, before = run(tmp_path, {"A": GOOD}, 25, setup=raising)
    _, during = run(tmp_path, {"A": slow}, 25, setup=raising)
    assert before["power"] > 1e7 and during["power"] == 1e7
