import os
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

import pytest
from PySide6.QtWidgets import QApplication
from clueboard.clues_view import CluesView
from clueboard.store import Store


@pytest.fixture(scope="module", autouse=True)
def qt_app():
    app = QApplication.instance() or QApplication([])
    yield app


def test_case_crud_and_clue_reassignment_on_case_delete(tmp_path):
    store = Store(tmp_path / "data.json")
    main = store.snapshot()["cases"][0]
    side = store.create_case("支线案")
    clue = store.add_item("clues", {"case": side["id"], "title": "钥匙", "content": "旧钥匙"})
    store.rename_case(side["id"], "西厢案")
    assert next(c for c in store.snapshot()["cases"] if c["id"] == side["id"])["name"] == "西厢案"
    store.delete_case(side["id"])
    data = store.snapshot()
    assert len(data["cases"]) == 1
    assert data["cases"][0]["id"] == main["id"]
    assert next(c for c in data["clues"] if c["id"] == clue["id"])["case"] == main["id"]
    with pytest.raises(ValueError):
        store.delete_case(main["id"])


def test_clue_form_preserves_literal_html_and_person_selection(tmp_path, monkeypatch):
    store = Store(tmp_path / "data.json")
    person = store.add_item("characters", {"name": "张三"})
    clue = store.add_item("clues", {"case": store.snapshot()["cases"][0]["id"],
                                    "title": "记录", "content": "<b>证词</b>",
                                    "chars": [person["id"]]})
    view = CluesView(store)
    captured = {}
    def inspect_dialog(dialog):
        editor = dialog.findChild(__import__("PySide6.QtWidgets", fromlist=["QTextEdit"]).QTextEdit)
        captured["content"] = editor.toPlainText()
        selected = dialog.findChild(__import__("PySide6.QtWidgets", fromlist=["QListWidget"]).QListWidget)
        captured["checks"] = [selected.item(i).checkState().name for i in range(selected.count())]
        return 0
    monkeypatch.setattr("PySide6.QtWidgets.QDialog.exec", inspect_dialog)
    assert view._clue_form(clue) is None
    assert captured["content"] == "<b>证词</b>"
    assert captured["checks"] == ["Checked"]
    assert "记录" in view.list.item(0).text()
    assert "张三" in view.list.item(0).text()
