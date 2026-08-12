from app.collector.rate import CounterRateTracker


def test_rate_first_sample_and_normal_delta():
    tracker = CounterRateTracker(max_rate=1_000)
    assert tracker.sample("eth0", {"rx": 100}, 10.0, 1.0) == {"rx": None}
    assert tracker.sample("eth0", {"rx": 300}, 12.0, 1.0) == {"rx": 100.0}


def test_rate_rejects_counter_reset_reboot_and_abnormal_value():
    tracker = CounterRateTracker(max_rate=100)
    tracker.sample("eth0", {"rx": 100}, 10.0, 1.0)
    assert tracker.sample("eth0", {"rx": 50}, 11.0, 1.0)["rx"] is None
    assert tracker.sample("eth0", {"rx": 60}, 12.0, 2.0)["rx"] is None
    assert tracker.sample("eth0", {"rx": 1_000}, 13.0, 2.0)["rx"] is None


def test_rate_rejects_non_monotonic_clock():
    tracker = CounterRateTracker()
    tracker.sample("disk", {"read": 10}, 5.0, 1.0)
    assert tracker.sample("disk", {"read": 20}, 5.0, 1.0)["read"] is None
