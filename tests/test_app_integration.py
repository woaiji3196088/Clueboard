import os
import weakref
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6.QtWidgets import QApplication, QLineEdit, QWidget, QVBoxLayout
from clueboard.main_window import WindowManager, create_application
from clueboard.store import Store

APP = QApplication.instance() or QApplication([])


def test_window_switch_capsule_and_shell_controls(tmp_path):
    manager = WindowManager(Store(tmp_path / "data.json"), APP)
    window = manager.open_window("关系图")
    assert window.windowTitle().endswith("关系图")
    assert window.close_button.toolTip() == "关闭窗口"
    window._switch_view("时间线")
    assert window.view_name == "时间线"
    window.collapse()
    assert window in manager.capsules
    window.restore()
    assert window not in manager.capsules
    window.close()
    manager.shutdown()


def test_ocr_insert_restores_cursor_and_protects_concurrent_edit(tmp_path):
    manager = WindowManager(Store(tmp_path / "data.json"), APP)
    host = QWidget()
    layout = QVBoxLayout(host)
    edit = QLineEdit("甲乙")
    layout.addWidget(edit)
    host.show()
    edit.setFocus()
    edit.setCursorPosition(1)
    manager._target = weakref.ref(edit)
    manager._cursor = (1, "")
    manager._target_text = edit.text()
    manager._ocr_text("丙")
    assert edit.text() == "甲丙乙"

    edit.setText("新内容")
    edit.setCursorPosition(2)
    manager._target = weakref.ref(edit)
    manager._cursor = (2, "")
    manager._target_text = edit.text()
    edit.setCursorPosition(0)
    edit.insert("用户修改")
    manager._ocr_text("识别字")
    assert edit.text() == "用户修改新内容"
    assert APP.clipboard().text() == "识别字"
    host.close()
    manager.shutdown()


def test_create_application_constructs_paths_window_and_tray(tmp_path, monkeypatch):
    from clueboard import main_window
    monkeypatch.setattr(main_window, "data_path", lambda: tmp_path / "data.json")
    app, manager = create_application()
    assert manager.store.path == tmp_path / "data.json"
    assert manager.store.path.exists()
    assert len(manager.windows) == 1
    assert manager.tray.isVisible()
    manager.shutdown()
    app.quit()
