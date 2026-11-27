"""Windows hotkey, capture and offline OCR services; no business-UI dependencies.

WinRT OCR runs on an MTA worker thread. Calling its async decoder from Qt's GUI
STA can block inside BitmapDecoder.create_async.
"""
from __future__ import annotations

import asyncio
import ctypes
from ctypes import wintypes
from dataclasses import dataclass
import inspect
import math
import sys
from typing import Callable

from PySide6.QtCore import (
    QAbstractNativeEventFilter, QBuffer, QByteArray, QIODevice, QObject,
    QPoint, QRect, QRectF, QSize, Qt, QThread, Signal, Slot,
)
from PySide6.QtGui import QColor, QGuiApplication, QImage, QPainter, QPen
from PySide6.QtWidgets import QApplication, QPushButton, QWidget

WM_HOTKEY = 0x0312
MOD_NOREPEAT = 0x4000
_MODIFIERS = {"alt": 1, "ctrl": 2, "shift": 4, "win": 8}
_KEYS = {"`": 0xC0, "space": 0x20, "tab": 0x09, "enter": 0x0D,
         "escape": 0x1B, "backspace": 0x08, "delete": 0x2E,
         "insert": 0x2D, "home": 0x24, "end": 0x23,
         "pageup": 0x21, "pagedown": 0x22, "left": 0x25,
         "up": 0x26, "right": 0x27, "down": 0x28,
         "-": 0xBD, "=": 0xBB, "[": 0xDB, "]": 0xDD,
         "\\": 0xDC, ";": 0xBA, "'": 0xDE, ",": 0xBC,
         ".": 0xBE, "/": 0xBF}
_ALIASES = {"control": "ctrl", "windows": "win", "meta": "win",
            "esc": "escape", "return": "enter", "pgup": "pageup",
            "pgdown": "pagedown", "del": "delete", "backtick": "`"}


@dataclass(frozen=True)
class HotkeySpec:
    """与 Qt 本地化键名无关的可持久化 Win32 组合键。"""
    modifiers: int
    virtual_key: int
    key: str

    @classmethod
    def parse(cls, text: str) -> "HotkeySpec":
        if not isinstance(text, str):
            raise ValueError("快捷键必须是文本")
        parts = [_ALIASES.get(part.strip().lower(), part.strip().lower())
                 for part in text.split("+")]
        if not parts or any(not part for part in parts):
            raise ValueError("请输入组合键，例如 Ctrl+`")
        modifiers = 0
        keys = []
        for part in parts:
            if part in _MODIFIERS:
                if modifiers & _MODIFIERS[part]:
                    raise ValueError("快捷键修饰键重复")
                modifiers |= _MODIFIERS[part]
            else:
                keys.append(part)
        if len(keys) != 1 or not modifiers:
            raise ValueError("快捷键需要至少一个修饰键和一个普通键")
        key = keys[0]
        if key in _KEYS:
            vk = _KEYS[key]
        elif len(key) == 1 and key.isascii() and key.isalnum():
            vk = ord(key.upper())
        elif key.startswith("f") and key[1:].isdigit() and 1 <= int(key[1:]) <= 24:
            key = f"f{int(key[1:])}"
            vk = 0x70 + int(key[1:]) - 1
        else:
            raise ValueError("不支持此快捷键，请使用字母、数字、F1–F24 或常用按键")
        if vk == 0x7B:
            raise ValueError("F12 为 Windows 调试器保留，请更换快捷键")
        return cls(modifiers, vk, key)

    @property
    def canonical(self) -> str:
        return "+".join([name for name in ("ctrl", "alt", "shift", "win")
                         if self.modifiers & _MODIFIERS[name]] + [self.key])


class Win32Registrar:
    """单独封装 ctypes，便于测试注册冲突及资源释放。"""
    def __init__(self):
        if sys.platform != "win32":
            raise RuntimeError("全局截图快捷键仅支持 Windows")
        self._dll = ctypes.WinDLL("user32", use_last_error=True)
        self._dll.RegisterHotKey.argtypes = [wintypes.HWND, ctypes.c_int,
                                            wintypes.UINT, wintypes.UINT]
        self._dll.RegisterHotKey.restype = wintypes.BOOL
        self._dll.UnregisterHotKey.argtypes = [wintypes.HWND, ctypes.c_int]
        self._dll.UnregisterHotKey.restype = wintypes.BOOL

    def register(self, hwnd: int, identifier: int, modifiers: int, key: int) -> bool:
        return bool(self._dll.RegisterHotKey(hwnd, identifier, modifiers, key))

    def unregister(self, hwnd: int, identifier: int) -> bool:
        return bool(self._dll.UnregisterHotKey(hwnd, identifier))


class _HotkeyFilter(QAbstractNativeEventFilter):
    def __init__(self, owner: "GlobalHotkey"):
        super().__init__()
        self.owner = owner

    def nativeEventFilter(self, event_type, message):
        if bytes(event_type) in (b"windows_generic_MSG", b"windows_dispatcher_MSG"):
            msg = wintypes.MSG.from_address(int(message))
            owner = self.owner
            if (not owner._closed and msg.message == WM_HOTKEY
                    and int(msg.wParam) == owner._active_id
                    and msg.hWnd == owner._hwnd):
                owner.activated.emit()
                return True, 0
        return False, 0


class GlobalHotkey(QObject):
    """创建后显式 set_hotkey；关闭前始终保留 HWND 和原生过滤器。"""
    activated = Signal()
    error = Signal(str)

    def __init__(self, parent=None, *, registrar=None):
        super().__init__(parent)
        app = QApplication.instance()
        if not isinstance(app, QApplication):
            raise RuntimeError("请先创建 QApplication")
        self._registrar = registrar if registrar is not None else Win32Registrar()
        self._window = QWidget(None, Qt.WindowType.Tool | Qt.WindowType.FramelessWindowHint)
        self._window.setAttribute(Qt.WidgetAttribute.WA_DontShowOnScreen)
        self._window.setAttribute(Qt.WidgetAttribute.WA_NativeWindow)
        self._hwnd = int(self._window.winId())
        self._filter = _HotkeyFilter(self)
        self._app = app
        self._active_id: int | None = None
        self._spec: HotkeySpec | None = None
        self._closed = False
        app.installNativeEventFilter(self._filter)
        app.aboutToQuit.connect(self.close)

    @property
    def current_hotkey(self) -> str:
        return self._spec.canonical if self._spec else ""

    def set_hotkey(self, text: str) -> bool:
        if self._closed:
            self.error.emit("快捷键服务已关闭")
            return False
        try:
            candidate = HotkeySpec.parse(text)
        except ValueError as exc:
            self.error.emit(str(exc))
            return False
        if candidate == self._spec:
            return True
        new_id = 0x4C01 if self._active_id != 0x4C01 else 0x4C02
        if not self._registrar.register(self._hwnd, new_id,
                                        candidate.modifiers | MOD_NOREPEAT,
                                        candidate.virtual_key):
            message = "该快捷键可能被占用，请更换"
            if self._spec is not None:
                message += "；原快捷键仍然有效"
            self.error.emit(message)
            return False
        old_id = self._active_id
        if old_id is not None and not self._registrar.unregister(self._hwnd, old_id):
            self._registrar.unregister(self._hwnd, new_id)
            self.error.emit("无法替换快捷键；原快捷键仍然有效")
            return False
        self._active_id, self._spec = new_id, candidate
        return True

    @Slot()
    def close(self):
        if self._closed:
            return
        self._closed = True
        if self._active_id is not None:
            self._registrar.unregister(self._hwnd, self._active_id)
        self._active_id = None
        self._app.removeNativeEventFilter(self._filter)
        self._window.close()
        self._window.deleteLater()


@dataclass
class ScreenTile:
    geometry: QRect
    image: QImage


@dataclass
class DesktopCapture:
    """全局逻辑坐标 + 原始像素；保留各屏 DPR 避免副屏模糊或偏移。"""
    geometry: QRect
    tiles: list[ScreenTile]

    def crop(self, selection: QRect) -> QImage:
        rect = selection.intersected(self.geometry)
        tiles = [tile for tile in self.tiles if tile.geometry.intersects(rect)]
        if rect.isEmpty() or not tiles:
            raise ValueError("请选择有效的屏幕区域")
        scale = max(tile.image.width() / tile.geometry.width() for tile in tiles)
        result = QImage(math.ceil(rect.width() * scale), math.ceil(rect.height() * scale),
                        QImage.Format.Format_ARGB32)
        result.fill(Qt.GlobalColor.black)
        painter = QPainter(result)
        for tile in tiles:
            intersection = rect.intersected(tile.geometry)
            sx = tile.image.width() / tile.geometry.width()
            sy = tile.image.height() / tile.geometry.height()
            source = QRectF((intersection.x() - tile.geometry.x()) * sx,
                            (intersection.y() - tile.geometry.y()) * sy,
                            intersection.width() * sx, intersection.height() * sy)
            target = QRectF((intersection.x() - rect.x()) * scale,
                            (intersection.y() - rect.y()) * scale,
                            intersection.width() * scale, intersection.height() * scale)
            painter.drawImage(target, tile.image, source)
        painter.end()
        return result


def capture_desktop() -> DesktopCapture:
    """遮罩显示前逐屏抓取，避免把遮罩本身截入图像。"""
    tiles = []
    geometry = QRect()
    for screen in QGuiApplication.screens():
        bounds = screen.geometry()
        image = screen.grabWindow(0).toImage()
        if image.isNull():
            raise RuntimeError("无法截取屏幕，请检查远程桌面或受保护内容")
        image.setDevicePixelRatio(1)
        tiles.append(ScreenTile(QRect(bounds), image))
        geometry = geometry.united(bounds)
    if not tiles:
        raise RuntimeError("没有可用的显示器")
    return DesktopCapture(geometry, tiles)


def selection_rect(start: QPoint, end: QPoint, bounds: QRect) -> QRect:
    return QRect(start, end).normalized().intersected(bounds)


class CaptureOverlay(QWidget):
    """冻结桌面上的可移动、可缩放选区；所有坐标为 Qt 逻辑像素。"""
    accepted = Signal(QImage)
    cancelled = Signal()

    def __init__(self, capture: DesktopCapture):
        super().__init__(None, Qt.WindowType.FramelessWindowHint
                         | Qt.WindowType.WindowStaysOnTopHint | Qt.WindowType.Tool)
        self.capture = capture
        self.setGeometry(capture.geometry)
        self.setCursor(Qt.CursorShape.CrossCursor)
        self.setMouseTracking(True)
        self.setFocusPolicy(Qt.FocusPolicy.StrongFocus)
        self.selection = QRect()
        self._anchor = QPoint()
        self._original = QRect()
        self._mode = ""
        self._edges = ""
        self._done = False
        self._confirm = QPushButton("确认 (Enter)", self)
        self._confirm.setStyleSheet("QPushButton { background:#f6f3e9;color:#203c2d;"
                                   "border:1px solid #659470;border-radius:4px;padding:6px; }")
        self._confirm.clicked.connect(self.confirm)
        self._confirm.hide()

    def paintEvent(self, event):
        painter = QPainter(self)
        offset = self.capture.geometry.topLeft()
        for tile in self.capture.tiles:
            painter.drawImage(QRectF(tile.geometry.translated(-offset)), tile.image)
        painter.fillRect(self.rect(), QColor(0, 0, 0, 115))
        if not self.selection.isEmpty():
            painter.save()
            painter.setClipRect(self.selection)
            for tile in self.capture.tiles:
                painter.drawImage(QRectF(tile.geometry.translated(-offset)), tile.image)
            painter.restore()
            painter.setPen(QPen(QColor("#8be6a8"), 2))
            painter.drawRect(self.selection)
            for point in (self.selection.topLeft(), self.selection.topRight(),
                          self.selection.bottomLeft(), self.selection.bottomRight()):
                painter.fillRect(QRect(point - QPoint(3, 3), QSize(7, 7)), QColor("#8be6a8"))
            width = max(145, min(250, self.width()))
            x = min(max(self.selection.left(), 0), max(0, self.width() - width))
            y = self.selection.top() - 28
            if y < 0:
                y = self.selection.top() + 3
            label = QRect(x, y, width, 24)
            painter.fillRect(label, QColor(20, 35, 25, 230))
            painter.setPen(Qt.GlobalColor.white)
            global_rect = self.selection.translated(offset)
            scales = [tile.image.width() / tile.geometry.width()
                      for tile in self.capture.tiles if tile.geometry.intersects(global_rect)]
            scale = max(scales, default=1.0)
            painter.drawText(label, Qt.AlignmentFlag.AlignCenter,
                             f"{math.ceil(self.selection.width() * scale)} × "
                             f"{math.ceil(self.selection.height() * scale)}   Esc 取消")
        else:
            painter.setPen(Qt.GlobalColor.white)
            painter.drawText(self.rect().adjusted(20, 20, -20, -20),
                             Qt.AlignmentFlag.AlignTop | Qt.AlignmentFlag.AlignHCenter,
                             "拖动选择区域 · Enter / 双击确认 · Esc / 右键取消")

    def _hit_edges(self, point: QPoint) -> str:
        r = self.selection
        if r.isEmpty() or not r.adjusted(-7, -7, 7, 7).contains(point):
            return ""
        return (("l" if abs(point.x() - r.left()) <= 7 else
                 "r" if abs(point.x() - r.right()) <= 7 else "")
                + ("t" if abs(point.y() - r.top()) <= 7 else
                   "b" if abs(point.y() - r.bottom()) <= 7 else ""))

    def mousePressEvent(self, event):
        if event.button() == Qt.MouseButton.RightButton:
            self.cancel()
            return
        if event.button() != Qt.MouseButton.LeftButton:
            return
        self._anchor = event.position().toPoint()
        self._original = QRect(self.selection)
        self._edges = self._hit_edges(self._anchor)
        self._mode = "resize" if self._edges else (
            "move" if self.selection.contains(self._anchor) else "new")
        if self._mode == "new":
            self.selection = QRect()
        self._confirm.hide()
        self.update()

    def mouseMoveEvent(self, event):
        point = event.position().toPoint()
        if not self._mode:
            edges = self._hit_edges(point)
            cursor = (Qt.CursorShape.SizeFDiagCursor if edges in ("lt", "rb") else
                      Qt.CursorShape.SizeBDiagCursor if edges in ("rt", "lb") else
                      Qt.CursorShape.SizeHorCursor if edges in ("l", "r") else
                      Qt.CursorShape.SizeVerCursor if edges else
                      Qt.CursorShape.SizeAllCursor if self.selection.contains(point) else
                      Qt.CursorShape.CrossCursor)
            self.setCursor(cursor)
            return
        delta = point - self._anchor
        if self._mode == "new":
            self.selection = selection_rect(self._anchor, point, self.rect())
        elif self._mode == "move":
            rect = self._original.translated(delta)
            rect.moveLeft(max(0, min(rect.left(), self.width() - rect.width())))
            rect.moveTop(max(0, min(rect.top(), self.height() - rect.height())))
            self.selection = rect
        else:
            rect = QRect(self._original)
            if "l" in self._edges:
                rect.setLeft(point.x())
            if "r" in self._edges:
                rect.setRight(point.x())
            if "t" in self._edges:
                rect.setTop(point.y())
            if "b" in self._edges:
                rect.setBottom(point.y())
            self.selection = rect.normalized().intersected(self.rect())
        self.update()

    def mouseReleaseEvent(self, event):
        if event.button() == Qt.MouseButton.LeftButton:
            self._mode = ""
            if self.selection.width() >= 2 and self.selection.height() >= 2:
                self._confirm.adjustSize()
                x = min(self.selection.right(), self.width() - self._confirm.width())
                y = self.selection.bottom() + 7
                if y + self._confirm.height() > self.height():
                    y = max(0, self.selection.bottom() - self._confirm.height() - 7)
                self._confirm.move(max(0, x), y)
                self._confirm.show()

    def mouseDoubleClickEvent(self, event):
        if event.button() == Qt.MouseButton.LeftButton:
            self.confirm()

    def keyPressEvent(self, event):
        if event.key() == Qt.Key.Key_Escape:
            self.cancel()
        elif event.key() in (Qt.Key.Key_Return, Qt.Key.Key_Enter):
            self.confirm()

    @Slot()
    def confirm(self):
        if self._done or self.selection.width() < 2 or self.selection.height() < 2:
            return
        image = self.capture.crop(self.selection.translated(self.capture.geometry.topLeft()))
        self._done = True
        self.hide()
        self.accepted.emit(image)
        self.close()

    @Slot()
    def cancel(self):
        if not self._done:
            self._done = True
            self.hide()
            self.cancelled.emit()
        self.close()

    def closeEvent(self, event):
        if not self._done:
            self._done = True
            self.cancelled.emit()
        event.accept()


def image_png_bytes(image: QImage) -> bytes:
    array = QByteArray()
    buffer = QBuffer(array)
    if not buffer.open(QIODevice.OpenModeFlag.WriteOnly):
        raise RuntimeError("无法创建 OCR 图像缓冲区")
    if not image.save(buffer, "PNG"):
        raise RuntimeError("无法编码 OCR 图像")
    buffer.close()
    return bytes(array)


async def recognize_windows_ocr(png: bytes) -> str:
    """只使用本机 Windows OCR，不联网下载。

    必须在 MTA 工作线程调用（生产入口为 _OcrWorker）。Windows Qt GUI
    线程为 STA，直接 asyncio.run 不处理 COM 消息，会停在 BitmapDecoder。
    """
    if sys.platform != "win32":
        raise RuntimeError("离线 OCR 仅支持 Windows 10/11")
    try:
        from winsdk.windows.globalization import Language
        from winsdk.windows.graphics.imaging import (
            BitmapAlphaMode, BitmapDecoder, BitmapPixelFormat, BitmapTransform,
            ExifOrientationMode, ColorManagementMode,
        )
        from winsdk.windows.media.ocr import OcrEngine
        from winsdk.windows.storage.streams import DataWriter, InMemoryRandomAccessStream
    except ImportError as exc:
        raise RuntimeError("离线 OCR 组件缺失，请安装 winsdk；打包需包含 --collect-all winsdk") from exc
    engine = OcrEngine.try_create_from_language(Language("zh-Hans-CN"))
    if engine is None:
        raise RuntimeError("未找到简体中文 OCR 引擎，请在 Windows 设置中安装简体中文语言包的文字识别功能")
    stream = InMemoryRandomAccessStream()
    writer = DataWriter(stream)
    bitmap = None
    try:
        writer.write_bytes(png)
        await writer.store_async()
        await writer.flush_async()
        writer.detach_stream()
        stream.seek(0)
        decoder = await BitmapDecoder.create_async(stream)
        transform = BitmapTransform()
        max_dimension = OcrEngine.max_image_dimension
        scale = min(1.0, max_dimension / max(decoder.pixel_width, decoder.pixel_height))
        if scale < 1.0:
            transform.scaled_width = max(1, int(decoder.pixel_width * scale))
            transform.scaled_height = max(1, int(decoder.pixel_height * scale))
        bitmap = await decoder.get_software_bitmap_async(
            BitmapPixelFormat.BGRA8, BitmapAlphaMode.PREMULTIPLIED, transform,
            ExifOrientationMode.IGNORE_EXIF_ORIENTATION,
            ColorManagementMode.DO_NOT_COLOR_MANAGE)
        result = await engine.recognize_async(bitmap)
        return "\n".join(line.text for line in result.lines).strip()
    finally:
        if bitmap is not None:
            bitmap.close()
        writer.close()
        stream.close()


# 无父级的工作线程保留到 finished；关闭窗口时不销毁仍运行的 QThread。
_LIVE_WORKERS: set[QThread] = set()


class _OcrWorker(QThread):
    succeeded = Signal(str)
    failed = Signal(str)

    def __init__(self, image: QImage, recognizer: Callable):
        super().__init__()
        self._image = image
        self._recognizer = recognizer
        self._stop_requested = False

    def requestInterruption(self):
        self._stop_requested = True
        super().requestInterruption()

    def run(self):
        async def recognize():
            result = self._recognizer(image_png_bytes(self._image))
            if inspect.isawaitable(result):
                result = await result
            return str(result)

        com_initialized = False
        async def cancellable():
            task = asyncio.create_task(recognize())
            try:
                while not task.done():
                    if self._stop_requested or self.isInterruptionRequested():
                        task.cancel()
                        raise asyncio.CancelledError()
                    await asyncio.wait({task}, timeout=0.05)
                return await task
            finally:
                if not task.done():
                    task.cancel()
                    await asyncio.gather(task, return_exceptions=True)

        try:
            if sys.platform == "win32":
                ole32 = ctypes.OleDLL("ole32")
                result = ole32.CoInitializeEx(None, 0x0)  # COINIT_MULTITHREADED
                if result not in (0, 1):
                    raise OSError(f"COM 初始化失败: 0x{result & 0xffffffff:08X}")
                com_initialized = True
            text = asyncio.run(cancellable())
            if not self.isInterruptionRequested():
                self.succeeded.emit(text)
        except asyncio.CancelledError:
            pass
        except Exception as exc:
            if not self.isInterruptionRequested():
                self.failed.emit(str(exc) or type(exc).__name__)
        finally:
            if com_initialized:
                ctypes.OleDLL("ole32").CoUninitialize()


def _release_worker(worker):
    _LIVE_WORKERS.discard(worker)
    worker.deleteLater()


class SnipOcrService(QObject):
    """只发布 OCR 文本；光标保存、插入及剪贴板策略由调用者负责。"""
    status = Signal(str)
    text_ready = Signal(str)
    failed = Signal(str)
    cancelled = Signal()

    def __init__(self, parent=None, *, capture_provider=None, recognizer=None,
                 overlay_factory=None):
        super().__init__(parent)
        self._capture_provider = capture_provider or capture_desktop
        self._recognizer = recognizer or recognize_windows_ocr
        self._overlay_factory = overlay_factory or CaptureOverlay
        self._overlay = None
        self._worker = None
        self._busy = False
        self._closed = False
        app = QApplication.instance()
        if not isinstance(app, QApplication):
            raise RuntimeError("请先创建 QApplication")
        app.aboutToQuit.connect(self.close)

    @property
    def busy(self) -> bool:
        return self._busy

    @Slot()
    def start_capture(self):
        if self._closed or self._busy:
            return
        self._busy = True
        try:
            overlay = self._overlay_factory(self._capture_provider())
            self._overlay = overlay
            overlay.accepted.connect(self._recognize)
            overlay.cancelled.connect(self._cancelled)
            overlay.show()
            overlay.raise_()
            overlay.activateWindow()
            overlay.setFocus()
            self.status.emit("拖动选择区域，Enter 确认，Esc 取消")
        except Exception as exc:
            self._busy = False
            self.failed.emit(str(exc))

    def _drop_overlay(self):
        overlay, self._overlay = self._overlay, None
        if overlay is not None:
            overlay.deleteLater()

    @Slot()
    def _cancelled(self):
        self._drop_overlay()
        self._busy = False
        if not self._closed:
            self.status.emit("")
            self.cancelled.emit()

    @Slot(QImage)
    def _recognize(self, image):
        self._drop_overlay()
        if self._closed:
            return
        self.status.emit("识别中…")
        worker = _OcrWorker(image.copy(), self._recognizer)
        self._worker = worker
        _LIVE_WORKERS.add(worker)
        worker.succeeded.connect(self._ocr_ready)
        worker.failed.connect(self._ocr_failed)
        worker.finished.connect(lambda worker=worker: _release_worker(worker))
        worker.start()

    @Slot(str)
    def _ocr_ready(self, text):
        self._busy = False
        self._worker = None
        if not self._closed:
            self.status.emit("")
            if text.strip():
                self.text_ready.emit(text)
            else:
                self.failed.emit("未识别到文字，请选择清晰的文字区域重试")

    @Slot(str)
    def _ocr_failed(self, message):
        self._busy = False
        self._worker = None
        if not self._closed:
            self.status.emit("")
            self.failed.emit(message)

    @Slot()
    def close(self):
        if self._closed:
            return
        self._closed = True
        if self._overlay is not None:
            self._overlay.cancel()
            self._drop_overlay()
        if self._worker is not None:
            self._worker.requestInterruption()
            # 应用退出时给 asyncio 一次取消机会；不强杀 WinRT 工作线程。
            self._worker.wait(1000)
        self._busy = False
