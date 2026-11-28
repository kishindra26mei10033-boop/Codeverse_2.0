"""Unit tests for the GPS telemetry fusion module."""

from datetime import datetime, timedelta, timezone

from backend.app.engine.gps_fusion import (
    OfficialTrainFeed,
    PassengerAppPing,
    fuse_train_telemetry,
)


NOW = datetime(2026, 11, 28, 12, 0, tzinfo=timezone.utc)


def make_official_feed(**overrides):
    data = {
        "train_no": "12627",
        "lat": 12.9716,
        "lng": 77.5946,
        "timestamp": NOW - timedelta(seconds=10),
        "speed_kmph": 45.0,
        "next_station_code": "MYS",
        "predicted_arrival": NOW + timedelta(minutes=20),
        "scheduled_arrival": NOW + timedelta(minutes=18),
        "current_delay_sec": 120,
    }
    data.update(overrides)
    return OfficialTrainFeed(**data)


def make_ping(**overrides):
    data = {
        "train_no": "12627",
        "lat": 12.9717,
        "lng": 77.5947,
        "timestamp": NOW - timedelta(seconds=5),
        "accuracy_m": 25.0,
        "speed_kmph": 46.0,
    }
    data.update(overrides)
    return PassengerAppPing(**data)


def test_stale_wrong_train_and_low_accuracy_pings_are_rejected():
    official = make_official_feed()
    pings = [
        make_ping(timestamp=NOW - timedelta(seconds=240)),
        make_ping(train_no="99999"),
        make_ping(accuracy_m=250.0),
    ]

    result = fuse_train_telemetry(official, pings, now=NOW)

    assert result.accepted_ping_count == 0
    assert result.rejected_ping_count == 3
    assert result.telemetry_source == "OFFICIAL_FALLBACK"
    assert result.fused_lat == official.lat
    assert result.fused_lng == official.lng


def test_a_single_anonymous_ping_cannot_move_the_official_position():
    official = make_official_feed()
    ping = make_ping(lat=12.9720, lng=77.5950)

    result = fuse_train_telemetry(official, [ping], now=NOW)

    assert result.accepted_ping_count == 0
    assert result.rejected_ping_count == 1
    assert result.fused_lat == official.lat
    assert result.fused_lng == official.lng
    assert result.telemetry_source == "OFFICIAL_FALLBACK"


def test_two_compatible_recent_pings_are_fused_with_official_telemetry():
    official = make_official_feed()
    pings = [
        make_ping(lat=12.9717, lng=77.5947),
        make_ping(lat=12.9718, lng=77.5948, timestamp=NOW - timedelta(seconds=4)),
    ]

    result = fuse_train_telemetry(official, pings, now=NOW)

    assert result.accepted_ping_count == 2
    assert result.rejected_ping_count == 0
    assert result.telemetry_source == "OFFICIAL_AND_APP"
    assert result.fused_lat > official.lat
    assert result.fused_lng > official.lng
    assert result.speed_kmph > 0
    assert result.train_no == official.train_no
    assert result.next_station_code == official.next_station_code


def test_distance_and_fused_speed_recalculate_predicted_arrival():
    official = make_official_feed(
        distance_to_next_station_km=10.0,
        predicted_arrival=None,
        scheduled_arrival=None,
    )
    pings = [
        make_ping(speed_kmph=50.0),
        make_ping(speed_kmph=50.0, timestamp=NOW - timedelta(seconds=4)),
    ]

    result = fuse_train_telemetry(official, pings, now=NOW)

    assert result.predicted_arrival > NOW
    assert result.predicted_arrival < NOW + timedelta(minutes=20)
    assert result.current_delay_sec == official.current_delay_sec
