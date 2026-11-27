"""按案件整理的线索卡片与编辑表单。"""
from __future__ import annotations

from PySide6.QtCore import QSize, Qt
from PySide6.QtWidgets import (
    QComboBox, QDialog, QFormLayout, QHBoxLayout, QInputDialog, QLineEdit,
    QListWidget, QListWidgetItem, QMessageBox, QPushButton, QTextEdit, QVBoxLayout,
    QWidget,
)

from .store import ChangeSet, Store


class CluesView(QWidget):
    def __init__(self, store: Store, source_window_id: str = ""):
        super().__init__()
        self.store, self.source_window_id = store, source_window_id
        self._editing = False
        self._refresh_pending = False
        root = QVBoxLayout(self)
        bar = QHBoxLayout()
        self.case_picker = QComboBox()
        self.case_picker.currentIndexChanged.connect(self.refresh_clues)
        bar.addWidget(self.case_picker, 1)
        add_case = QPushButton("新增案子")
        add_case.clicked.connect(self._add_case)
        bar.addWidget(add_case)
        rename_case = QPushButton("重命名")
        rename_case.clicked.connect(self._rename_case)
        bar.addWidget(rename_case)
        root.addLayout(bar)
        actions = QHBoxLayout()
        self.add_clue = QPushButton("新增线索")
        self.add_clue.clicked.connect(self._add_clue)
        actions.addWidget(self.add_clue)
        self.edit_clue = QPushButton("编辑")
        self.edit_clue.clicked.connect(self._edit_clue)
        actions.addWidget(self.edit_clue)
        self.delete_clue = QPushButton("删除")
        self.delete_clue.clicked.connect(self._delete_clue)
        actions.addWidget(self.delete_clue)
        root.addLayout(actions)
        self.list = QListWidget()
        self.list.setViewMode(QListWidget.ViewMode.IconMode)
        self.list.setResizeMode(QListWidget.ResizeMode.Adjust)
        self.list.setWordWrap(True)
        self.list.setGridSize(QSize(220, 150))
        self.list.itemDoubleClicked.connect(lambda _item: self._edit_clue())
        root.addWidget(self.list)
        store.changed.connect(self._on_changed)
        self.refresh()

    def _on_changed(self, change: ChangeSet) -> None:
        if self._editing:
            self._refresh_pending = True
        else:
            self.refresh()

    def refresh(self) -> None:
        selected_id = self.case_picker.currentData()
        self.case_picker.blockSignals(True)
        self.case_picker.clear()
        for case in self.store.snapshot()["cases"]:
            self.case_picker.addItem(case.get("name", ""), case.get("id"))
        index = self.case_picker.findData(selected_id)
        self.case_picker.setCurrentIndex(index if index >= 0 else 0)
        self.case_picker.blockSignals(False)
        self.refresh_clues()

    def refresh_clues(self) -> None:
        case_id = self.case_picker.currentData()
        self.list.clear()
        snapshot = self.store.snapshot()
        people = {c.get("id"): c.get("name", "") for c in snapshot["characters"]}
        for clue in snapshot["clues"]:
            if clue.get("case") != case_id:
                continue
            names = "、".join(people.get(pid, pid) for pid in clue.get("chars", []))
            text = f"{clue.get('title', '')}\n{clue.get('content', '')}\n来源：{clue.get('source', '')}"
            if names:
                text += f"\n人物：{names}"
            item = QListWidgetItem(text)
            item.setData(Qt.ItemDataRole.UserRole, clue.get("id"))
            item.setSizeHint(QSize(204, 136))
            self.list.addItem(item)

    def _add_case(self) -> None:
        name, ok = QInputDialog.getText(self, "新增案子", "案子名称")
        if ok and name.strip():
            self.store.create_case(name.strip(), self.source_window_id)

    def _rename_case(self) -> None:
        case_id = self.case_picker.currentData()
        if not case_id:
            return
        name, ok = QInputDialog.getText(self, "重命名案子", "名称", text=self.case_picker.currentText())
        if ok and name.strip():
            self.store.rename_case(case_id, name.strip(), self.source_window_id)

    def _clue_form(self, existing: dict | None = None) -> dict | None:
        existing = existing or {}
        dialog = QDialog(self)
        dialog.setWindowTitle("线索")
        self._editing = True
        form = QFormLayout(dialog)
        title = QLineEdit(str(existing.get("title", "")))
        content = QTextEdit()
        content.setPlainText(str(existing.get("content", "")))
        source = QLineEdit(str(existing.get("source", "")))
        people = QListWidget()
        people.setMaximumHeight(110)
        form.addRow("标题", title)
        form.addRow("内容", content)
        form.addRow("来源", source)
        for person in self.store.snapshot()["characters"]:
            item = QListWidgetItem(person.get("name", ""))
            item.setData(Qt.ItemDataRole.UserRole, person.get("id", ""))
            item.setFlags(item.flags() | Qt.ItemFlag.ItemIsUserCheckable)
            item.setCheckState(Qt.CheckState.Checked if person.get("id") in existing.get("chars", []) else Qt.CheckState.Unchecked)
            people.addItem(item)
        form.addRow("关联人物", people)
        buttons = QHBoxLayout()
        save, cancel = QPushButton("保存"), QPushButton("取消")
        buttons.addWidget(save)
        buttons.addWidget(cancel)
        form.addRow(buttons)
        result = {}
        def accept() -> None:
            selected_ids = [people.item(i).data(Qt.ItemDataRole.UserRole) for i in range(people.count()) if people.item(i).checkState() == Qt.CheckState.Checked]
            result.update(title=title.text(), content=content.toPlainText(), source=source.text(), chars=selected_ids)
            dialog.accept()
        save.clicked.connect(accept)
        cancel.clicked.connect(dialog.reject)
        accepted = dialog.exec() == QDialog.DialogCode.Accepted
        self._editing = False
        if self._refresh_pending:
            self._refresh_pending = False
            self.refresh()
        return result if accepted else None

    def _add_clue(self) -> None:
        data = self._clue_form()
        if data is not None:
            data["case"] = self.case_picker.currentData()
            self.store.add_item("clues", data, self.source_window_id)

    def _edit_clue(self) -> None:
        selected = self.list.currentItem()
        if selected is None:
            return
        clue_id = selected.data(Qt.ItemDataRole.UserRole)
        clue = next((c for c in self.store.snapshot()["clues"] if c.get("id") == clue_id), None)
        if clue is None:
            self.refresh()
            return
        data = self._clue_form(clue)
        if data is not None:
            current = next((c for c in self.store.snapshot()["clues"] if c.get("id") == clue_id), None)
            if current is None:
                QMessageBox.warning(self, "线索已更改", "这条线索已在其他窗口删除，请刷新后重试。")
                self.refresh()
                return
            keys = ("title", "content", "source", "chars", "case")
            if any(current.get(key) != clue.get(key) for key in keys):
                QMessageBox.warning(self, "线索已更改", "这条线索已在其他窗口修改，未覆盖新内容。")
                self.refresh()
                return
            self.store.update_item("clues", clue_id, data, self.source_window_id)

    def _delete_clue(self) -> None:
        selected = self.list.currentItem()
        if selected is None:
            return
        if QMessageBox.question(self, "删除线索", "确定删除所选线索？") == QMessageBox.StandardButton.Yes:
            self.store.delete_item("clues", selected.data(Qt.ItemDataRole.UserRole), self.source_window_id)
