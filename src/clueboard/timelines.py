"""Event and route timeline views backed by the shared Store."""
from __future__ import annotations

from datetime import datetime
from typing import Any

from PySide6.QtCore import QRect, Qt
from PySide6.QtGui import QColor, QPainter, QPen
from PySide6.QtWidgets import (
    QComboBox, QDialog, QDialogButtonBox, QFormLayout, QInputDialog, QLabel,
    QListWidget, QListWidgetItem, QPushButton, QScrollArea, QTabWidget,
    QVBoxLayout, QWidget,
)

from .store import ChangeSet, Store


def _known_time(item: dict[str, Any]) -> datetime | None:
    date, time = str(item.get("date", "")).strip(), str(item.get("time", "")).strip()
    if not date:
        return None
    try:
        return datetime.fromisoformat(f"{date}T{time or '00:00'}")
    except ValueError:
        return None


def ordered_items(items: list[dict[str, Any]], collection: str) -> list[dict[str, Any]]:
    """Known events sort by timestamp; undated entries occupy stored order slots."""
    if collection == "routes":
        def route_key(row):
            timestamp = _known_time(row)
            if timestamp is None and str(row.get("time", "")).strip():
                try:
                    timestamp = datetime.fromisoformat(f"2000-01-01T{row['time']}")
                except ValueError:
                    pass
            return (timestamp or datetime.max, int(row.get("manual_order", 0)), str(row.get("id", "")))
        return sorted(items, key=route_key)
    dated = sorted((row for row in items if _known_time(row) is not None),
                   key=lambda row: (_known_time(row), int(row.get("manual_order", 0)), str(row.get("id", ""))))
    undated = sorted((row for row in items if _known_time(row) is None),
                     key=lambda row: (int(row.get("manual_order", 0)), str(row.get("id", ""))))
    if not dated:
        return undated
    ordered = list(dated)
    for row in undated:
        slot = max(0, min(len(ordered), int(row.get("manual_order", len(ordered)))))
        ordered.insert(slot, row)
    return ordered


class _TimelineCanvas(QWidget):
    """带真实轴线的时间线列表；列表支持拖放并将顺序持久化。"""
    def __init__(self, collection: str, parent=None):
        super().__init__(parent)
        self.collection = collection
        self.items: list[dict[str, Any]] = []
        self.person_filter = ""
        self.setMinimumWidth(280)

    def set_items(self, items: list[dict[str, Any]]) -> None:
        self.items = [row for row in items if not self.person_filter or row.get("person") == self.person_filter]
        self.updateGeometry()
        self.update()

    def sizeHint(self):
        from PySide6.QtCore import QSize
        return QSize(360, max(220, 126 * len(self.items)))

    def paintEvent(self, event):
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        axis_x = 25
        color = QColor("#c96255" if self.collection == "events" else "#5486a8")
        painter.setPen(QPen(color, 3))
        painter.drawLine(axis_x, 18, axis_x, max(18, self.height() - 18))
        for index, row in enumerate(self.items):
            y = 28 + index * 126
            painter.setBrush(color)
            painter.setPen(QPen(color, 1))
            painter.drawEllipse(axis_x - 6, y + 7, 12, 12)
            painter.setPen(QPen(QColor("#314437"), 1))
            painter.setBrush(QColor("#fffef9"))
            painter.drawRoundedRect(48, y - 1, max(180, self.width() - 60), 108, 5, 5)
            if self.collection == "events":
                title = row.get("title", "")
                stamp = " ".join(x for x in (row.get("date", ""), row.get("time", "")) if x) or "未注明时间"
                desc = row.get("desc", "")
            else:
                title = f"{row.get('person_name', row.get('person', ''))} · {row.get('place', '')}"
                stamp = " ".join(x for x in (row.get("date", ""), row.get("time", "")) if x) or "未注明时间"
                desc = row.get("action", "")
            painter.setPen(QColor("#607263"))
            painter.drawText(QRect(60, y + 7, self.width() - 86, 18), Qt.AlignmentFlag.AlignLeft, stamp)
            painter.setPen(QColor("#263b2d"))
            painter.drawText(QRect(60, y + 28, self.width() - 86, 22), Qt.AlignmentFlag.AlignLeft, title)
            painter.setPen(QColor("#56635a"))
            painter.drawText(QRect(60, y + 52, self.width() - 86, 48), Qt.TextFlag.TextWordWrap, desc[:180])


class _TimelineList(QWidget):
    def __init__(self, store: Store, collection: str, source_window_id: str):
        super().__init__()
        self.store, self.collection, self.source_window_id = store, collection, source_window_id
        layout = QVBoxLayout(self)
        self.items = QListWidget()
        self.items.setDragDropMode(QListWidget.DragDropMode.InternalMove)
        self.items.setDefaultDropAction(Qt.DropAction.MoveAction)
        self.items.setMaximumHeight(110)
        self.items.model().rowsMoved.connect(self._persist_order)
        self.items.itemDoubleClicked.connect(self._edit_item)
        self.canvas = _TimelineCanvas(collection)
        self.scroll = QScrollArea()
        self.scroll.setWidgetResizable(True)
        self.scroll.setWidget(self.canvas)
        layout.addWidget(self.scroll, 1)
        layout.addWidget(QLabel("下方列表可拖动；无日期事件按插入位置排序，有日期事件按时间排序"))
        layout.addWidget(self.items)
        self.add_button = QPushButton("添加事件" if collection == "events" else "添加动线")
        self.add_button.clicked.connect(self._add_item)
        layout.addWidget(self.add_button)
        self.refresh()

    def refresh(self) -> None:
        self.items.clear()
        data = self.store.snapshot()
        rows = ordered_items(data[self.collection], self.collection)
        people = {c.get("id"): c.get("name", "") for c in data["characters"]}
        for row in rows:
            row = dict(row)
            if self.collection == "events":
                stamp = " ".join(filter(None, (row.get("date", ""), row.get("time", ""))))
                text = f"{stamp or '未注明时间'}  {row.get('title', '')}"
                row["people_names"] = [people.get(pid, pid) for pid in row.get("involved", [])]
                if row["people_names"]:
                    row["desc"] = f"{row.get('desc', '')}  人物：{'、'.join(row['people_names'])}"
            else:
                person = people.get(row.get("person"), row.get("person", ""))
                row["person_name"] = person
                stamp = " ".join(filter(None, (row.get("date", ""), row.get("time", ""))))
                text = f"{stamp or '未注明时间'}  {person} · {row.get('place', '')}"
            item = QListWidgetItem(text)
            item.setData(Qt.ItemDataRole.UserRole, row.get("id"))
            self.items.addItem(item)
        self.canvas.set_items(rows)
        self.canvas.setMinimumHeight(max(220, 126 * len(rows) + 20))

    def _persist_order(self, *_: Any) -> None:
        ids = [self.items.item(i).data(Qt.ItemDataRole.UserRole) for i in range(self.items.count())]
        self.store.reorder(self.collection, ids, self.source_window_id)
        self.refresh()

    def _add_item(self) -> None:
        row: dict[str, Any] = {"manual_order": self.items.count()}
        if self.collection == "events":
            row.update(date="", time="", title="", desc="", involved=[])
            fields = (("标题", "title"), ("日期 (YYYY-MM-DD，可留空)", "date"), ("时间 (HH:MM)", "time"), ("描述", "desc"))
        else:
            row.update(date="", time="", person="", place="", action="")
            fields = (("日期 (YYYY-MM-DD)", "date"), ("时间 (HH:MM)", "time"), ("人物 ID", "person"), ("地点", "place"), ("动作", "action"))
        for label, key in fields:
            value, ok = QInputDialog.getText(self, "新增", label)
            if not ok:
                return
            row[key] = value
        self.store.add_item(self.collection, row, self.source_window_id)

    def _edit_item(self, item: QListWidgetItem) -> None:
        item_id = item.data(Qt.ItemDataRole.UserRole)
        row = next(x for x in self.store.snapshot()[self.collection] if x.get("id") == item_id)
        keys = ("title", "date", "time", "desc") if self.collection == "events" else ("date", "time", "person", "place", "action")
        changes = {}
        for key in keys:
            value, ok = QInputDialog.getText(self, "编辑", key, text=str(row.get(key, "")))
            if not ok:
                return
            changes[key] = value
        self.store.update_item(self.collection, item_id, changes, self.source_window_id)


class TimelinesView(QWidget):
    def __init__(self, store: Store, source_window_id: str = ""):
        super().__init__()
        self.store, self.source_window_id = store, source_window_id
        layout = QVBoxLayout(self)
        self.tabs = QTabWidget()
        self.events = _TimelineList(store, "events", source_window_id)
        self.routes = _TimelineList(store, "routes", source_window_id)
        self.tabs.addTab(self.events, "时间线")
        route_page = QWidget()
        route_layout = QVBoxLayout(route_page)
        self.person_filter = QComboBox()
        self.person_filter.currentIndexChanged.connect(self._filter_routes)
        route_layout.addWidget(self.person_filter)
        route_layout.addWidget(self.routes)
        self.tabs.addTab(route_page, "案件动线")
        layout.addWidget(self.tabs)
        store.changed.connect(self._on_changed)
        self.refresh()

    def _on_changed(self, change: ChangeSet) -> None:
        self.refresh()

    def refresh(self) -> None:
        current = self.person_filter.currentData() if hasattr(self, "person_filter") else None
        self.events.refresh()
        self.routes.refresh()
        self.person_filter.blockSignals(True)
        self.person_filter.clear()
        self.person_filter.addItem("全部人物", "")
        for person in self.store.snapshot()["characters"]:
            self.person_filter.addItem(person.get("name", ""), person.get("id", ""))
        index = self.person_filter.findData(current)
        self.person_filter.setCurrentIndex(max(index, 0))
        self.person_filter.blockSignals(False)
        self._filter_routes()

    def _filter_routes(self) -> None:
        person_id = self.person_filter.currentData()
        self.routes.canvas.person_filter = person_id or ""
        self.routes.canvas.set_items(ordered_items(self.store.snapshot()["routes"], "routes"))
        self.routes.canvas.setMinimumHeight(max(220, 126 * len(self.routes.canvas.items) + 20))
        for i in range(self.routes.items.count()):
            item = self.routes.items.item(i)
            row_id = item.data(Qt.ItemDataRole.UserRole)
            row = next((x for x in self.store.snapshot()["routes"] if x.get("id") == row_id), {})
            item.setHidden(bool(person_id) and row.get("person") != person_id)
