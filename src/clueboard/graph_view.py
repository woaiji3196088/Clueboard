"""人物档案与关系画布。"""
from __future__ import annotations

import math
from collections import defaultdict
from typing import Any

from PySide6.QtCore import QPointF, QRectF, Qt
from PySide6.QtGui import QColor, QBrush, QPen, QPainter
from PySide6.QtWidgets import (
    QGraphicsEllipseItem, QGraphicsItem, QGraphicsScene, QGraphicsTextItem,
    QGraphicsView, QInputDialog, QMenu, QMessageBox, QPushButton, QToolTip,
    QVBoxLayout, QWidget,
)

from .store import ChangeSet, Store

RELATION_COLORS = {
    "family": "#4f9264", "love": "#ce5d67", "enemy": "#db744d",
    "benefit": "#c39b35", "friend": "#5486a8", "other": "#858b80",
}
RELATION_NAMES = {"亲情": "family", "爱情": "love", "敌对": "enemy",
                  "利益": "benefit", "朋友": "friend", "其他": "other"}


class _Node(QGraphicsEllipseItem):
    def __init__(self, view: "GraphView", record: dict[str, Any]):
        self.view, self.record = view, record
        super().__init__(-55, -55, 110, 110)
        self.setBrush(QBrush(QColor("#e5efe2")))
        self.setPen(QPen(QColor("#557b5d"), 2))
        self.setFlags(QGraphicsItem.GraphicsItemFlag.ItemIsMovable
                      | QGraphicsItem.GraphicsItemFlag.ItemIsSelectable
                      | QGraphicsItem.GraphicsItemFlag.ItemSendsGeometryChanges)
        self.setPos(float(record.get("x", 100)), float(record.get("y", 100)))
        self.setZValue(2)
        self.label = QGraphicsTextItem(record.get("name", "未命名"), self)
        self.label.setTextWidth(96)
        self.label.setDefaultTextColor(QColor("#20372a"))
        self.label.setPos(-48, -13)
        self.label.setTextInteractionFlags(Qt.TextInteractionFlag.NoTextInteraction)
        self.setToolTip(self._details())
        tags = [record.get("gender", ""), record.get("identity", ""), record.get("faction", "")]
        self.tag_label = QGraphicsTextItem(" · ".join(x for x in tags if x), self)
        self.tag_label.setDefaultTextColor(QColor("#425a47"))
        self.tag_label.setTextWidth(160)
        self.tag_label.setPos(-80, 60)

    def _details(self) -> str:
        r = self.record
        attrs = "\n".join(f"{x.get('k', '')}: {x.get('v', '')}" for x in r.get("attrs", []))
        return "\n".join(x for x in (
            r.get("name", ""), f"身份: {r.get('identity', '')}",
            f"真实身份: {r.get('real_identity', '')}", f"阵营: {r.get('faction', '')}",
            f"技能: {r.get('skills', '')}", f"标签: {'、'.join(r.get('tags', []))}",
            attrs, r.get("detail", "")) if x)

    def itemChange(self, change, value):
        result = super().itemChange(change, value)
        if change == QGraphicsItem.GraphicsItemChange.ItemPositionHasChanged:
            self.view._position_changed(self)
        return result

    def hoverEnterEvent(self, event):
        QToolTip.showText(event.screenPos(), self._details())
        super().hoverEnterEvent(event)

    def contextMenuEvent(self, event):
        menu = QMenu()
        edit = menu.addAction("编辑人物")
        add_rel = menu.addAction("添加关系")
        menu.addSeparator()
        fixed = menu.addAction("解除固定位置" if self.record.get("fixed") else "固定位置")
        copy_name = menu.addAction("复制姓名")
        delete = menu.addAction("删除人物")
        chosen = menu.exec(event.screenPos())
        if chosen == edit:
            self.view.edit_character(self.record)
        elif chosen == add_rel:
            self.view.add_relation(self.record["id"])
        elif chosen == fixed:
            self.view.store.update_item("characters", self.record["id"],
                                        {"fixed": not self.record.get("fixed", False)},
                                        self.view.source_window_id)
        elif chosen == copy_name:
            from PySide6.QtWidgets import QApplication
            QApplication.clipboard().setText(self.record.get("name", ""))
        elif chosen == delete:
            if QMessageBox.question(None, "删除人物", "删除人物及其关系？") == QMessageBox.StandardButton.Yes:
                self.view.store.delete_item("characters", self.record["id"], self.view.source_window_id)
        event.accept()


class GraphView(QWidget):
    def __init__(self, store: Store, source_window_id: str = ""):
        super().__init__()
        self.store, self.source_window_id = store, source_window_id
        self.scene = QGraphicsScene(self)
        self.canvas = QGraphicsView(self.scene)
        self.canvas.setRenderHint(QPainter.RenderHint.Antialiasing)
        self.canvas.setDragMode(QGraphicsView.DragMode.RubberBandDrag)
        root = QVBoxLayout(self)
        toolbar = QWidget(self)
        from PySide6.QtWidgets import QHBoxLayout
        actions = QHBoxLayout(toolbar)
        actions.setContentsMargins(0, 0, 0, 0)
        add = QPushButton("＋ 人物")
        add.clicked.connect(self.add_character)
        layout = QPushButton("自动布局")
        layout.clicked.connect(self.auto_layout)
        relation = QPushButton("添加关系")
        relation.clicked.connect(lambda: self.add_relation())
        actions.addWidget(add)
        actions.addWidget(relation)
        actions.addWidget(layout)
        actions.addStretch(1)
        root.addWidget(toolbar)
        root.addWidget(self.canvas, 1)
        self._nodes: dict[str, _Node] = {}
        self._edges: list[QGraphicsItem] = []
        self._position_timer = None
        self._refresh_pending = False
        store.changed.connect(self._on_changed)
        self.refresh()

    def _on_changed(self, change: ChangeSet) -> None:
        if change.source_window_id == self.source_window_id and set(change.collections).issubset({"characters", "revision"}):
            return
        if self.hasFocus() or self.canvas.hasFocus():
            self._refresh_pending = True
            return
        self.refresh()

    def focusOutEvent(self, event):
        super().focusOutEvent(event)
        if self._refresh_pending:
            self._refresh_pending = False
            self.refresh()

    def _position_changed(self, node: _Node) -> None:
        if node.record.get("fixed"):
            return
        from PySide6.QtCore import QTimer
        if self._position_timer is None:
            self._position_timer = QTimer(self)
            self._position_timer.setSingleShot(True)
            self._position_timer.timeout.connect(self._save_positions)
        self._position_timer.start(350)

    def _save_positions(self) -> None:
        if not self._nodes:
            return
        positions = {key: (round(node.pos().x(), 1), round(node.pos().y(), 1))
                     for key, node in self._nodes.items()}
        def update(data):
            for row in data["characters"]:
                if row.get("id") in positions:
                    row["x"], row["y"] = positions[row["id"]]
        self.store.transact(update, self.source_window_id)

    def refresh(self) -> None:
        self.scene.clear()
        self._nodes.clear()
        data = self.store.snapshot()
        for record in data["characters"]:
            node = _Node(self, record)
            self.scene.addItem(node)
            self._nodes[record["id"]] = node
        pairs = defaultdict(list)
        for relation in data["relations"]:
            a, b = relation.get("a"), relation.get("b")
            if a in self._nodes and b in self._nodes and a != b:
                key = tuple(sorted((a, b)))
                pairs[key].append(relation)
        for (a, b), relations in pairs.items():
            start, end = self._nodes[a].pos(), self._nodes[b].pos()
            dx, dy = end.x() - start.x(), end.y() - start.y()
            length = max(1.0, math.hypot(dx, dy))
            normal = QPointF(-dy / length, dx / length)
            for index, relation in enumerate(relations):
                offset = (index - (len(relations) - 1) / 2) * 28
                middle = (start + end) / 2 + normal * offset
                path_item = self.scene.addPath(self._curve(start, middle, end),
                    QPen(QColor(RELATION_COLORS.get(relation.get("type"), "#858b80")), 2))
                path_item.setZValue(0)
                path_item.setData(0, relation.get("id"))
                path_item.setToolTip(relation.get("label", ""))
                label = self.scene.addText(relation.get("label", ""))
                label.setDefaultTextColor(QColor(RELATION_COLORS.get(relation.get("type"), "#555")))
                label.setPos(middle.x() - 25, middle.y() - 10)
                label.setZValue(1)
                self._edges.extend([path_item, label])
        rect = self.scene.itemsBoundingRect().adjusted(-90, -90, 90, 90)
        self.scene.setSceneRect(rect if not rect.isEmpty() else QRectF(0, 0, 640, 480))

    @staticmethod
    def _curve(start, middle, end):
        from PySide6.QtGui import QPainterPath
        path = QPainterPath(start)
        path.quadTo(middle, end)
        return path

    def add_character(self) -> None:
        name, ok = QInputDialog.getText(self, "新增人物", "姓名")
        if ok and name.strip():
            self.store.add_item("characters", {"name": name.strip(), "gender": "未知",
                "identity": "", "real_identity": "", "faction": "", "skills": "",
                "tags": [], "attrs": [], "detail": "", "x": 120 + len(self._nodes) * 35,
                "y": 120 + len(self._nodes) * 35, "fixed": False}, self.source_window_id)

    def edit_character(self, record: dict[str, Any]) -> None:
        fields = (("姓名", "name"), ("性别", "gender"), ("表面身份", "identity"),
                  ("真实身份", "real_identity"), ("阵营", "faction"), ("技能", "skills"),
                  ("标签（逗号分隔）", "tags"), ("详细备注", "detail"))
        changes = {}
        for label, key in fields:
            value, ok = QInputDialog.getText(self, "编辑人物", label,
                text=", ".join(record.get(key, [])) if key == "tags" else str(record.get(key, "")))
            if not ok:
                return
            changes[key] = [x.strip() for x in value.split(",") if x.strip()] if key == "tags" else value
        self.store.update_item("characters", record["id"], changes, self.source_window_id)

    def add_relation(self, source_id: str | None = None) -> None:
        data = self.store.snapshot()
        people = data["characters"]
        if len(people) < 2:
            QMessageBox.information(self, "关系", "至少需要两个人物")
            return
        names = [p.get("name", "") for p in people]
        a = next((i for i, p in enumerate(people) if p.get("id") == source_id), 0)
        first, ok = QInputDialog.getItem(self, "关系", "人物 A", names, a, False)
        if not ok:
            return
        second, ok = QInputDialog.getItem(self, "关系", "人物 B", names, 1 if names.index(first) == 0 else 0, False)
        if not ok or first == second:
            return
        kind, ok = QInputDialog.getItem(self, "关系", "类型", list(RELATION_NAMES), 0, False)
        if not ok:
            return
        label, ok = QInputDialog.getText(self, "关系", "关系标签（如父子）")
        if not ok:
            return
        directed = QMessageBox.question(self, "关系方向", "设为单向关系？") == QMessageBox.StandardButton.Yes
        self.store.add_item("relations", {"a": people[names.index(first)]["id"],
            "b": people[names.index(second)]["id"], "type": RELATION_NAMES[kind],
            "label": label, "directed": directed}, self.source_window_id)

    def auto_layout(self) -> None:
        data = self.store.snapshot()
        rows = data["characters"]
        if not rows:
            return
        positions = {r["id"]: QPointF(float(r.get("x", 0)), float(r.get("y", 0))) for r in rows}
        for _ in range(120):
            force = {r["id"]: QPointF() for r in rows if not r.get("fixed")}
            for i, left in enumerate(rows):
                for right in rows[i + 1:]:
                    delta = positions[left["id"]] - positions[right["id"]]
                    distance = max(1.0, math.hypot(delta.x(), delta.y()))
                    push = delta * (850.0 / (distance ** 2))
                    if left["id"] in force: force[left["id"]] += push
                    if right["id"] in force: force[right["id"]] -= push
            for rel in data["relations"]:
                if rel.get("a") not in positions or rel.get("b") not in positions: continue
                delta = positions[rel["b"]] - positions[rel["a"]]
                pull = delta * 0.008
                if rel["a"] in force: force[rel["a"]] += pull
                if rel["b"] in force: force[rel["b"]] -= pull
            for key, vector in force.items():
                scale = min(5, 0.04 * math.hypot(vector.x(), vector.y()))
                norm = max(0.001, math.hypot(vector.x(), vector.y()))
                positions[key] += vector * (scale / norm)
        def commit(state):
            for row in state["characters"]:
                if row["id"] in positions and not row.get("fixed"):
                    row["x"], row["y"] = positions[row["id"]].x(), positions[row["id"]].y()
        self.store.transact(commit, self.source_window_id)

    def closeEvent(self, event):
        if self._position_timer is not None:
            self._position_timer.stop()
            self._save_positions()
        event.accept()
