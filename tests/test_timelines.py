from clueboard.timelines import ordered_items


def test_undated_events_keep_manual_slots_between_dated_events():
    rows = [
        {"id": "late", "date": "2026-10-02", "time": "10:00", "manual_order": 2},
        {"id": "unknown", "date": "", "manual_order": 1},
        {"id": "early", "date": "2026-10-01", "time": "20:00", "manual_order": 0},
    ]
    assert [row["id"] for row in ordered_items(rows, "events")] == ["early", "unknown", "late"]


def test_routes_sort_by_time_even_when_date_missing():
    rows = [
        {"id": "late", "date": "", "time": "21:00", "manual_order": 0},
        {"id": "early", "date": "", "time": "20:00", "manual_order": 1},
    ]
    assert [row["id"] for row in ordered_items(rows, "routes")] == ["early", "late"]


def test_equal_timestamps_use_manual_order():
    rows = [
        {"id": "b", "date": "2026-10-01", "time": "20:00", "manual_order": 2},
        {"id": "a", "date": "2026-10-01", "time": "20:00", "manual_order": 1},
    ]
    assert [row["id"] for row in ordered_items(rows, "routes")] == ["a", "b"]
