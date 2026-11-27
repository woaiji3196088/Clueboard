"""Shared, atomic JSON data store for Clueboard."""
from __future__ import annotations

import copy
import json
import os
import tempfile
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Callable

from PySide6.QtCore import QObject, Signal


DEFAULT_DATA: dict[str, Any] = {
    "version": 1,
    "hotkey": "ctrl+`",
    "cases": [],
    "characters": [],
    "relations": [],
    "events": [],
    "routes": [],
    "clues": [],
}
COLLECTIONS = ("cases", "characters", "relations", "events", "routes", "clues")


@dataclass(frozen=True)
class ChangeSet:
    revision: int
    source_window_id: str
    collections: tuple[str, ...]


class Store(QObject):
    """Owns the canonical in-memory snapshot and persists each transaction first."""

    changed = Signal(object)

    def __init__(self, path: str | os.PathLike[str], parent: QObject | None = None):
        super().__init__(parent)
        self.path = Path(path)
        self._data = self._load()
        if not self.path.exists():
            self._atomic_write(self._data)

    def _load(self) -> dict[str, Any]:
        if not self.path.exists():
            return self._normalize(copy.deepcopy(DEFAULT_DATA))
        with self.path.open("r", encoding="utf-8") as stream:
            raw = json.load(stream)
        if not isinstance(raw, dict):
            raise ValueError("Clueboard data must be a JSON object")
        result = copy.deepcopy(raw)
        for key, value in DEFAULT_DATA.items():
            result.setdefault(key, copy.deepcopy(value))
        result.setdefault("schema_version", 1)
        result.setdefault("revision", 0)
        for name in COLLECTIONS:
            if not isinstance(result.get(name), list):
                result[name] = []
        return self._normalize(result)

    @staticmethod
    def _normalize(data: dict[str, Any]) -> dict[str, Any]:
        data.setdefault("schema_version", 1)
        data.setdefault("revision", 0)
        data.setdefault("version", 1)
        for key in COLLECTIONS:
            data.setdefault(key, [])
            if not isinstance(data[key], list):
                data[key] = []
        if not data["cases"]:
            data["cases"].append({"id": "case_main", "name": "主案"})
        for collection in ("events", "routes"):
            for i, item in enumerate(data[collection]):
                if isinstance(item, dict):
                    item.setdefault("manual_order", i)
        return data

    def snapshot(self) -> dict[str, Any]:
        return copy.deepcopy(self._data)

    def _atomic_write(self, data: dict[str, Any]) -> None:
        self.path.parent.mkdir(parents=True, exist_ok=True)
        fd, temp_name = tempfile.mkstemp(prefix=f".{self.path.name}.", suffix=".tmp", dir=self.path.parent)
        try:
            with os.fdopen(fd, "w", encoding="utf-8", newline="\n") as stream:
                json.dump(data, stream, ensure_ascii=False, indent=2)
                stream.write("\n")
                stream.flush()
                os.fsync(stream.fileno())
            os.replace(temp_name, self.path)
        except BaseException:
            try:
                os.unlink(temp_name)
            except OSError:
                pass
            raise

    def transact(self, mutator: Callable[[dict[str, Any]], Any], source_window_id: str = "") -> Any:
        working = self.snapshot()
        before = self._data
        result = mutator(working)
        working["revision"] = int(before.get("revision", 0)) + 1
        self._normalize(working)
        changed = tuple(key for key in set(before) | set(working) if before.get(key) != working.get(key))
        self._atomic_write(working)
        self._data = working
        self.changed.emit(ChangeSet(working["revision"], source_window_id, changed))
        return result

    def add_item(self, collection: str, item: dict[str, Any], source_window_id: str = "") -> dict[str, Any]:
        if collection not in COLLECTIONS:
            raise ValueError(f"Unsupported collection: {collection}")
        value = copy.deepcopy(item)
        if not value.get("id"):
            import uuid
            value["id"] = f"{collection.rstrip('s')}_{uuid.uuid4().hex}"
        self.transact(lambda data: data[collection].append(value), source_window_id)
        return copy.deepcopy(value)

    def update_item(self, collection: str, item_id: str, changes: dict[str, Any], source_window_id: str = "") -> None:
        if collection not in COLLECTIONS:
            raise ValueError(f"Unsupported collection: {collection}")
        def update(data: dict[str, Any]) -> None:
            for item in data[collection]:
                if item.get("id") == item_id:
                    item.update(copy.deepcopy(changes))
                    return
            raise KeyError(item_id)
        self.transact(update, source_window_id)

    def delete_item(self, collection: str, item_id: str, source_window_id: str = "") -> None:
        if collection not in COLLECTIONS:
            raise ValueError(f"Unsupported collection: {collection}")
        def delete(data: dict[str, Any]) -> None:
            data[collection] = [item for item in data[collection] if item.get("id") != item_id]
            if collection == "characters":
                data["relations"] = [r for r in data["relations"] if r.get("a") != item_id and r.get("b") != item_id]
        self.transact(delete, source_window_id)

    def reorder(self, collection: str, ordered_ids: list[str], source_window_id: str = "") -> None:
        if collection not in ("events", "routes"):
            raise ValueError("Only timeline collections can be reordered")
        rank = {item_id: i for i, item_id in enumerate(ordered_ids)}
        def reorder_items(data: dict[str, Any]) -> None:
            for item in data[collection]:
                if item.get("id") in rank:
                    item["manual_order"] = rank[item["id"]]
        self.transact(reorder_items, source_window_id)

    def save(self, source_window_id: str = "") -> None:
        self.transact(lambda _data: None, source_window_id)

    def create_case(self, name: str, source_window_id: str = "") -> dict[str, Any]:
        return self.add_item("cases", {"name": name}, source_window_id)

    def rename_case(self, case_id: str, name: str, source_window_id: str = "") -> None:
        self.update_item("cases", case_id, {"name": name}, source_window_id)

    def delete_case(self, case_id: str, source_window_id: str = "") -> None:
        def remove(data: dict[str, Any]) -> None:
            if len(data["cases"]) <= 1:
                raise ValueError("At least one case must remain")
            data["cases"] = [c for c in data["cases"] if c.get("id") != case_id]
            fallback = data["cases"][0]["id"]
            for clue in data["clues"]:
                if clue.get("case") == case_id:
                    clue["case"] = fallback
        self.transact(remove, source_window_id)
