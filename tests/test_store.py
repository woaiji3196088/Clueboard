import json

import pytest
from PySide6.QtCore import QCoreApplication
from clueboard.store import Store


@pytest.fixture(scope="module", autouse=True)
def qt_app():
    app = QCoreApplication.instance() or QCoreApplication([])
    yield app


def test_legacy_schema_round_trip_preserves_unknown_fields(tmp_path):
    path = tmp_path / "data.json"
    path.write_text(json.dumps({"version": 1, "hotkey": "ctrl+`", "events": [{"id": "e1", "title": "中文", "custom": 9}], "extensions": {"x": 1}}, ensure_ascii=False), encoding="utf-8")
    store = Store(path)
    snapshot = store.snapshot()
    assert snapshot["events"][0]["custom"] == 9
    assert snapshot["extensions"] == {"x": 1}
    assert snapshot["cases"][0]["name"] == "主案"
    store.save()
    loaded = json.loads(path.read_text(encoding="utf-8"))
    assert loaded["events"][0]["title"] == "中文"
    assert loaded["extensions"] == {"x": 1}
    assert loaded["version"] == 1


def test_snapshot_is_detached_and_signal_has_revision(tmp_path):
    store = Store(tmp_path / "data.json")
    snapshot = store.snapshot()
    snapshot["cases"].clear()
    assert store.snapshot()["cases"]
    changes = []
    store.changed.connect(changes.append)
    store.add_item("events", {"title": "停电", "date": "2026-10-01"}, "window-a")
    assert len(changes) == 1
    assert changes[0].revision == 1
    assert changes[0].source_window_id == "window-a"
    assert store.snapshot()["revision"] == 1


def test_failed_atomic_persistence_does_not_commit_or_emit(tmp_path, monkeypatch):
    store = Store(tmp_path / "data.json")
    before = store.snapshot()
    changes = []
    store.changed.connect(changes.append)
    monkeypatch.setattr(store, "_atomic_write", lambda _data: (_ for _ in ()).throw(OSError("disk failure")))
    with pytest.raises(OSError):
        store.add_item("events", {"title": "never committed"})
    assert store.snapshot() == before
    assert not changes
