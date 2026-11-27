import os
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6.QtWidgets import QApplication
from clueboard.graph_view import GraphView
from clueboard.store import Store

APP = QApplication.instance() or QApplication([])


def test_graph_add_and_multiedges_are_rendered(tmp_path):
    store = Store(tmp_path / "data.json")
    a = store.add_item("characters", {"name": "甲", "x": 100, "y": 100})
    b = store.add_item("characters", {"name": "乙", "x": 300, "y": 100})
    store.add_item("relations", {"a": a["id"], "b": b["id"], "type": "family", "label": "父女"})
    store.add_item("relations", {"a": b["id"], "b": a["id"], "type": "enemy", "label": "仇人"})
    view = GraphView(store)
    assert len(view._nodes) == 2
    assert len(view._edges) == 4
    assert view.scene.itemsBoundingRect().width() > 0


def test_graph_auto_layout_respects_fixed_nodes(tmp_path):
    store = Store(tmp_path / "data.json")
    fixed = store.add_item("characters", {"name": "固定", "x": 20, "y": 30, "fixed": True})
    store.add_item("characters", {"name": "可动", "x": 30, "y": 40})
    view = GraphView(store)
    view.auto_layout()
    after = next(x for x in store.snapshot()["characters"] if x["id"] == fixed["id"])
    assert (after["x"], after["y"]) == (20, 30)
