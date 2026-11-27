"""紧凑便签窗口与应用级多窗口协调。"""
from __future__ import annotations

import os
import sys
import uuid
import weakref
from pathlib import Path

from PySide6.QtCore import QPoint, QRect, Qt, QTimer
from PySide6.QtGui import QCursor, QGuiApplication
from PySide6.QtWidgets import (
    QApplication, QComboBox, QDialog, QFormLayout, QHBoxLayout, QLabel, QLineEdit,
    QMainWindow, QMenu, QMessageBox, QPushButton, QSystemTrayIcon, QTextEdit,
    QPlainTextEdit, QSizeGrip, QVBoxLayout, QWidget,
)

from .clues_view import CluesView
from .graph_view import GraphView
from .instance import SingleInstance
from .platform.windows import GlobalHotkey, SnipOcrService
from .store import Store
from .timelines import TimelinesView

APP_NAME = "剧本杀便签"
APP_STYLE = """
QWidget { background: #f6f3e9; color: #263b2d; font-family: 'Microsoft YaHei UI'; font-size: 12px; }
QMainWindow, QDialog { background: #f6f3e9; }
QLineEdit, QTextEdit, QComboBox, QListWidget { background: #fffef9; color: #263b2d; border: 1px solid #c8cbbb; border-radius: 4px; padding: 4px; }
QPushButton { background: #e5ede1; color: #24392b; border: 1px solid #bccbb8; border-radius: 5px; padding: 5px 8px; }
QPushButton:hover { background: #d8e6d4; }
QMenu { background: #fffef9; color: #263b2d; border: 1px solid #c8cbbb; }
QMenu::item:selected { background: #e5ede1; }
"""


def _activate_existing(manager: "WindowManager") -> None:
    server = manager.single_instance.server if manager.single_instance else None
    if server is not None:
        while server.hasPendingConnections():
            connection = server.nextPendingConnection()
            connection.readAll()
            if manager.windows:
                window = manager.windows[0]
                if window._collapsed:
                    window.restore()
                window.showNormal()
                window.raise_()
                window.activateWindow()
            connection.disconnectFromServer()


def data_path() -> Path:
    if getattr(sys, "frozen", False):
        root = Path(os.environ.get("APPDATA", Path.home() / "AppData" / "Roaming")) / APP_NAME
    else:
        root = Path(__file__).resolve().parents[2]
    root.mkdir(parents=True, exist_ok=True)
    return root / "data.json"


class NoteWindow(QMainWindow):
    def __init__(self, manager: "WindowManager", view_name: str):
        super().__init__()
        self.manager = manager
        self.view_name = view_name
        self.window_id = uuid.uuid4().hex
        self.setWindowFlags(Qt.WindowType.FramelessWindowHint | Qt.WindowType.Window)
        self.setMinimumSize(300, 340)
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)
        self.resize(380, 520)
        self.setStyleSheet("QMainWindow { background: transparent; }")
        self._drag_offset = None
        self._resize_edges = None
        self._resize_origin = None
        self._initial_geometry = None
        self._collapsed = False
        self.setAttribute(Qt.WidgetAttribute.WA_DeleteOnClose)
        root = QWidget(self)
        root.setObjectName("noteRoot")
        root.setStyleSheet("#noteRoot { background:#f6f3e9; border:1px solid #d6d6c9; border-radius:12px; }")
        outer = QVBoxLayout(root)
        outer.setContentsMargins(10, 8, 10, 10)
        outer.setSpacing(6)
        bar = QWidget(root)
        bar.setFixedHeight(34)
        top = QHBoxLayout(bar)
        top.setContentsMargins(0, 0, 0, 0)
        self.pin = QPushButton("◇", bar)
        self.pin.setToolTip("切换窗口置顶")
        self.pin.setCheckable(True)
        self.pin.clicked.connect(self._toggle_pin)
        top.addWidget(self.pin)
        self.view_picker = QComboBox(bar)
        self.view_picker.addItems(["关系图", "时间线", "线索整理", "设置"])
        self.view_picker.setCurrentText(view_name)
        self.view_picker.currentTextChanged.connect(self._switch_view)
        top.addWidget(self.view_picker, 1)
        self.new_clue = self._tool_button("＋", "新建线索整理窗口", lambda: manager.open_window("线索整理"))
        self.new_timeline = self._tool_button("◷", "新建时间线窗口", lambda: manager.open_window("时间线"))
        self.new_graph = self._tool_button("◉", "新建关系图窗口", lambda: manager.open_window("关系图"))
        self.collapse_button = self._tool_button("−", "最小化到屏幕边缘", self.collapse)
        self.close_button = self._tool_button("×", "关闭窗口", self.close)
        for button in (self.new_clue, self.new_timeline, self.new_graph, self.collapse_button, self.close_button):
            top.addWidget(button)
        outer.addWidget(bar)
        self.content = QWidget(root)
        outer.addWidget(self.content, 1)
        grip_row = QHBoxLayout()
        grip_row.addStretch(1)
        grip = QSizeGrip(root)
        grip.setFixedSize(16, 16)
        grip_row.addWidget(grip)
        outer.addLayout(grip_row)
        self.setCentralWidget(root)
        self._bar = bar
        self._install_drag(bar)
        self._render_content()
        self.setWindowTitle(f"{APP_NAME} - {view_name}")
        self.destroyed.connect(lambda *_: manager.remove_window(self))

    @staticmethod
    def _tool_button(text, tip, callback):
        button = QPushButton(text)
        button.setFixedSize(27, 26)
        button.setToolTip(tip)
        button.clicked.connect(callback)
        return button

    def _install_drag(self, widget):
        widget.mousePressEvent = self._drag_press
        widget.mouseMoveEvent = self._drag_move
        widget.mouseReleaseEvent = lambda event: setattr(self, "_drag_offset", None)

    def _drag_press(self, event):
        point = event.position().toPoint()
        if event.button() == Qt.MouseButton.LeftButton and self._bar.childAt(point) is None:
            self._drag_offset = event.globalPosition().toPoint() - self.frameGeometry().topLeft()
            event.accept()

    def _drag_move(self, event):
        if self._drag_offset is not None and event.buttons() & Qt.MouseButton.LeftButton:
            self.move(event.globalPosition().toPoint() - self._drag_offset)
            event.accept()

    def _toggle_pin(self, enabled):
        self.setWindowFlag(Qt.WindowType.WindowStaysOnTopHint, enabled)
        self.show()
        self.pin.setText("●" if enabled else "◇")
        self.pin.setStyleSheet("color:#4f9264;font-weight:bold" if enabled else "color:#7c827b")

    def _switch_view(self, view):
        if view != self.view_name:
            self.view_name = view
            self._render_content()

    def _render_content(self):
        old = self.content.layout()
        if old:
            while old.count():
                item = old.takeAt(0)
                widget = item.widget()
                if widget is not None:
                    widget.deleteLater()
            QWidget().setLayout(old)
        layout = QVBoxLayout(self.content)
        layout.setContentsMargins(0, 0, 0, 0)
        if self.view_name == "关系图":
            view = GraphView(self.manager.store, self.window_id)
        elif self.view_name == "时间线":
            view = TimelinesView(self.manager.store, self.window_id)
        elif self.view_name == "线索整理":
            view = CluesView(self.manager.store, self.window_id)
        else:
            view = SettingsView(self.manager)
        layout.addWidget(view)
        self._view = view

    def collapse(self):
        if self._collapsed:
            return
        self._collapsed = True
        self._restore_geometry = self.geometry()
        self.hide()
        self.manager.add_capsule(self)

    def restore(self):
        if not self._collapsed:
            return
        self._collapsed = False
        self.manager.remove_capsule(self)
        self.showNormal()
        self.setGeometry(self._restore_geometry)
        self.raise_()
        self.activateWindow()

    def closeEvent(self, event):
        self.manager.remove_capsule(self)
        event.accept()


class Capsule(QWidget):
    def __init__(self, manager: "WindowManager", note: NoteWindow, side: str):
        super().__init__(None, Qt.WindowType.Tool | Qt.WindowType.FramelessWindowHint |
                         Qt.WindowType.WindowStaysOnTopHint)
        self.manager, self.note, self.side = manager, note, side
        self.setFixedSize(34, 118)
        self.setStyleSheet("background:#dfead9;border:1px solid #8aa287;border-radius:8px;")
        layout = QVBoxLayout(self)
        layout.setContentsMargins(2, 2, 2, 2)
        close = QPushButton("×")
        close.setFixedHeight(20)
        close.clicked.connect(note.close)
        layout.addWidget(close)
        label = QPushButton("\n".join(note.view_name))
        label.setStyleSheet("border:0;background:transparent;font-weight:bold")
        label.clicked.connect(note.restore)
        layout.addWidget(label, 1)
        self._drag_y = None
        self.show()

    def mousePressEvent(self, event):
        self._drag_y = event.globalPosition().toPoint().y() - self.y()

    def mouseMoveEvent(self, event):
        if self._drag_y is not None and event.buttons() & Qt.MouseButton.LeftButton:
            y = event.globalPosition().toPoint().y() - self._drag_y
            screen = self.screen().availableGeometry()
            self.move(self.x(), max(screen.top(), min(y, screen.bottom() - self.height())))

    def mouseDoubleClickEvent(self, event):
        self.note.restore()


class SettingsView(QWidget):
    def __init__(self, manager: "WindowManager"):
        super().__init__()
        self.manager = manager
        layout = QVBoxLayout(self)
        self.hotkey_label = QLabel(f"当前截图快捷键：{manager.store.snapshot().get('hotkey', 'ctrl+`')}")
        layout.addWidget(self.hotkey_label)
        record = QPushButton("录制新快捷键")
        record.clicked.connect(self._record_hotkey)
        layout.addWidget(record)
        self.message = QLabel("")
        self.message.setWordWrap(True)
        layout.addWidget(self.message)
        layout.addWidget(QLabel(f"数据文件：{manager.store.path}"))
        open_folder = QPushButton("打开数据文件夹")
        open_folder.clicked.connect(self._open_folder)
        layout.addWidget(open_folder)
        export = QPushButton("导出 JSON 备份")
        export.clicked.connect(self._export)
        layout.addWidget(export)
        import_button = QPushButton("从 JSON 恢复")
        import_button.clicked.connect(self._import)
        layout.addWidget(import_button)
        layout.addStretch(1)

    def _record_hotkey(self):
        dialog = _HotkeyDialog(self)
        if dialog.exec() == QDialog.DialogCode.Accepted:
            value = dialog.value
            if self.manager.hotkey.set_hotkey(value):
                self.manager.store.transact(lambda data: data.update(hotkey=self.manager.hotkey.current_hotkey))
                self.hotkey_label.setText(f"当前截图快捷键：{self.manager.hotkey.current_hotkey}")
                self.message.setText("快捷键已更新")
            else:
                self.message.setText("该快捷键可能被占用，请更换；原快捷键仍然有效")

    def _open_folder(self):
        from PySide6.QtGui import QDesktopServices
        QDesktopServices.openUrl(self.manager.store.path.parent.as_uri())

    def _export(self):
        from PySide6.QtWidgets import QFileDialog
        filename, _ = QFileDialog.getSaveFileName(self, "导出数据", "clueboard-backup.json", "JSON (*.json)")
        if filename:
            import json
            Path(filename).write_text(json.dumps(self.manager.store.snapshot(), ensure_ascii=False, indent=2), encoding="utf-8")

    def _import(self):
        from PySide6.QtWidgets import QFileDialog
        filename, _ = QFileDialog.getOpenFileName(self, "导入数据", "", "JSON (*.json)")
        if not filename:
            return
        if QMessageBox.question(self, "恢复数据", "导入将覆盖当前数据，是否继续？") != QMessageBox.StandardButton.Yes:
            return
        import json
        try:
            parsed = json.loads(Path(filename).read_text(encoding="utf-8"))
            required = ("cases", "characters", "relations", "events", "routes", "clues")
            if not isinstance(parsed, dict) or not all(isinstance(parsed.get(k), list) for k in required):
                raise ValueError("JSON 数据格式不完整")
            if not parsed["cases"] or not all(isinstance(row, dict) and row.get("id") for row in parsed["cases"]):
                raise ValueError("案件列表无效")
            for collection in required[1:]:
                if not all(isinstance(row, dict) and row.get("id") for row in parsed[collection]):
                    raise ValueError(f"{collection} 列表无效")
            ids = [row["id"] for key in required for row in parsed[key]]
            if len(ids) != len(set(ids)):
                raise ValueError("数据中存在重复 ID")
            case_ids = {row["id"] for row in parsed["cases"]}
            person_ids = {row["id"] for row in parsed["characters"]}
            for row in parsed["clues"]:
                if row.get("case") not in case_ids or not isinstance(row.get("chars", []), list) or not set(row.get("chars", [])) <= person_ids:
                    raise ValueError("线索中的案件或人物引用无效")
            for row in parsed["relations"]:
                if row.get("a") not in person_ids or row.get("b") not in person_ids:
                    raise ValueError("关系中的人物引用无效")
            for row in parsed["events"]:
                if not isinstance(row.get("involved", []), list) or not set(row.get("involved", [])) <= person_ids:
                    raise ValueError("事件中的人物引用无效")
            for row in parsed["routes"]:
                if row.get("person") and row["person"] not in person_ids:
                    raise ValueError("动线中的人物引用无效")
            new_hotkey = parsed.get("hotkey", "ctrl+`")
            if not isinstance(new_hotkey, str) or not self.manager.hotkey.set_hotkey(new_hotkey):
                raise ValueError("导入数据中的快捷键无法注册，原数据和快捷键均未更改")
            backup = self.manager.store.path.with_suffix(".json.bak")
            backup.write_text(json.dumps(self.manager.store.snapshot(), ensure_ascii=False, indent=2), encoding="utf-8")
            self.manager.store.transact(lambda data: (data.clear(), data.update(parsed)))
            self.message.setText("数据已恢复")
        except Exception as exc:
            QMessageBox.critical(self, "导入失败", str(exc))


class _HotkeyDialog(QDialog):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.value = ""
        self.setWindowTitle("录制快捷键")
        form = QVBoxLayout(self)
        form.addWidget(QLabel("按下新的组合键"))
        self.input = QLineEdit()
        self.input.setReadOnly(True)
        self.input.installEventFilter(self)
        form.addWidget(self.input)
        actions = QHBoxLayout()
        save, cancel = QPushButton("确定"), QPushButton("取消")
        save.clicked.connect(self.accept)
        cancel.clicked.connect(self.reject)
        actions.addWidget(save)
        actions.addWidget(cancel)
        form.addLayout(actions)

    def eventFilter(self, watched, event):
        from PySide6.QtCore import QEvent
        if watched is self.input and event.type() == QEvent.Type.KeyPress:
            mods = []
            if event.modifiers() & Qt.KeyboardModifier.ControlModifier: mods.append("ctrl")
            if event.modifiers() & Qt.KeyboardModifier.AltModifier: mods.append("alt")
            if event.modifiers() & Qt.KeyboardModifier.ShiftModifier: mods.append("shift")
            if event.modifiers() & Qt.KeyboardModifier.MetaModifier: mods.append("win")
            key = event.text().lower() or {Qt.Key.Key_Space: "space", Qt.Key.Key_Tab: "tab"}.get(event.key(), "")
            if key and mods:
                self.value = "+".join(mods + [key])
                self.input.setText(self.value)
            return True
        return super().eventFilter(watched, event)


class WindowManager:
    def __init__(self, store: Store, app: QApplication):
        self.store, self.app = store, app
        self.windows: list[NoteWindow] = []
        self.capsules: dict[NoteWindow, Capsule] = {}
        self.hotkey = GlobalHotkey()
        self.hotkey.error.connect(self._hotkey_error)
        current = store.snapshot().get("hotkey", "ctrl+`")
        if not self.hotkey.set_hotkey(current):
            store.transact(lambda data: data.update(hotkey=""))
        self.ocr = SnipOcrService()
        self.ocr.status.connect(self._status)
        self.ocr.failed.connect(self._ocr_error)
        self.ocr.text_ready.connect(self._ocr_text)
        self.hotkey.activated.connect(self.start_capture)
        self.app.aboutToQuit.connect(self.shutdown)
        self._target = None
        self._cursor = None
        self._target_text = None
        self.tray = None
        self.single_instance = None

    def open_window(self, view_name: str) -> NoteWindow:
        window = NoteWindow(self, view_name)
        self.windows.append(window)
        window.move(QCursor.pos() + QPoint(20, 20))
        screen = QGuiApplication.screenAt(QCursor.pos()) or QGuiApplication.primaryScreen()
        if screen is not None:
            bounds = screen.availableGeometry()
            window.move(max(bounds.left(), min(window.x(), bounds.right() - window.width())),
                        max(bounds.top(), min(window.y(), bounds.bottom() - window.height())))
        window.show()
        return window

    def remove_window(self, window):
        if window in self.windows:
            self.windows.remove(window)
        self.remove_capsule(window)
        if not self.windows and self.tray and not self.tray.isVisible():
            self.app.quit()

    def add_capsule(self, window):
        screens = QGuiApplication.screens()
        screen = next((s for s in screens if s.geometry().intersects(window.geometry())), QGuiApplication.primaryScreen())
        rect = screen.availableGeometry()
        side = "left" if window.x() < rect.center().x() else "right"
        stack = sum(1 for cap in self.capsules.values() if cap.side == side)
        x = rect.left() if side == "left" else rect.right() - 34
        y = min(rect.bottom() - 118, max(rect.top(), window.y() + stack * 124))
        capsule = Capsule(self, window, side)
        capsule.move(x, y)
        self.capsules[window] = capsule

    def remove_capsule(self, window):
        capsule = self.capsules.pop(window, None)
        if capsule:
            capsule.close()
            capsule.deleteLater()

    def shutdown(self):
        self.hotkey.close()
        self.ocr.close()

    def start_capture(self):
        widget = QApplication.focusWidget()
        self._target = weakref.ref(widget) if isinstance(widget, (QLineEdit, QTextEdit, QPlainTextEdit)) else None
        self._cursor = self._capture_cursor(widget) if self._target else None
        self._target_text = self._capture_text(widget) if self._target else None
        self.ocr.start_capture()

    @staticmethod
    def _capture_text(target):
        if isinstance(target, QLineEdit):
            return target.text()
        if isinstance(target, QTextEdit):
            return target.toPlainText()
        if isinstance(target, QPlainTextEdit):
            return target.toPlainText()
        return None

    @staticmethod
    def _capture_cursor(target):
        if isinstance(target, QLineEdit):
            return target.cursorPosition(), target.selectedText()
        if isinstance(target, (QTextEdit, QPlainTextEdit)):
            return target.textCursor()
        return None

    def _ocr_text(self, text):
        target = self._target() if self._target else None
        try:
            if target is not None and target.isVisible() and target.isEnabled() and not target.isReadOnly():
                if isinstance(target, QLineEdit):
                    position, selected = self._cursor
                    current_text = target.text()
                    if current_text != self._target_text:
                        raise RuntimeError("目标输入框内容已变化")
                    target.setFocus()
                    if selected:
                        target.setSelection(position - len(selected), len(selected))
                    else:
                        target.setCursorPosition(min(position, len(current_text)))
                    target.insert(text)
                    return
                if isinstance(target, (QTextEdit, QPlainTextEdit)):
                    cursor = self._cursor
                    if target.toPlainText() != self._target_text:
                        raise RuntimeError("目标输入框内容已变化")
                    if cursor.document() is target.document():
                        target.setFocus()
                        target.setTextCursor(cursor)
                        cursor.insertText(text)
                        return
        except RuntimeError:
            pass
        self.app.clipboard().setText(text)
        self._status("未能回填输入框，识别结果已复制，可粘贴")

    def _status(self, text):
        if text:
            for window in self.windows:
                window.statusBar().showMessage(text, 5000)

    def _ocr_error(self, message):
        self._status(message)

    def _hotkey_error(self, message):
        self._status(message)


class MainWindow(NoteWindow):
    def __init__(self, manager):
        super().__init__(manager, "关系图")


def create_application() -> tuple[QApplication, WindowManager]:
    app = QApplication.instance() or QApplication(sys.argv)
    app.setApplicationName(APP_NAME)
    app.setOrganizationName(APP_NAME)
    app.setStyleSheet(APP_STYLE)
    app.setQuitOnLastWindowClosed(False)
    instance = SingleInstance()
    if not instance.primary:
        raise RuntimeError("剧本杀便签已在运行")
    store = Store(data_path())
    manager = WindowManager(store, app)
    manager.single_instance = instance
    app.aboutToQuit.connect(instance.close)
    instance.server.newConnection.connect(lambda: _activate_existing(manager))
    first = manager.open_window("关系图")
    manager.tray = QSystemTrayIcon(app)
    menu = QMenu()
    show_action = menu.addAction("打开关系图")
    show_action.triggered.connect(first.showNormal)
    quit_action = menu.addAction("退出")
    quit_action.triggered.connect(app.quit)
    manager.tray.setContextMenu(menu)
    manager.tray.setToolTip(APP_NAME)
    manager.tray.setIcon(app.style().standardIcon(app.style().StandardPixmap.SP_ComputerIcon))
    manager.tray.activated.connect(lambda reason: first.showNormal() if reason == QSystemTrayIcon.ActivationReason.Trigger else None)
    manager.tray.show()
    return app, manager
