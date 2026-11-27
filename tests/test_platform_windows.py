"""平台模块测试：无需真实热键、屏幕内容或 OCR 模型的可重复测试。"""
import asyncio
import ctypes
from ctypes import wintypes
import os
import time
import unittest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
from PySide6.QtCore import QPoint, QRect, Qt, QThread
from PySide6.QtGui import QColor, QImage
from PySide6.QtWidgets import QApplication
from clueboard.platform.windows import (
    CaptureOverlay, DesktopCapture, GlobalHotkey, HotkeySpec, MOD_NOREPEAT,
    ScreenTile, SnipOcrService, WM_HOTKEY, _LIVE_WORKERS, image_png_bytes,
    selection_rect,
)

APP = QApplication.instance() or QApplication([])


def pump_until(predicate, seconds=3):
    deadline = time.monotonic() + seconds
    while time.monotonic() < deadline:
        APP.processEvents()
        if predicate():
            return True
        time.sleep(0.005)
    return False


def image(width, height, color):
    result = QImage(width, height, QImage.Format.Format_ARGB32)
    result.fill(QColor(color))
    return result


class FakeRegistrar:
    def __init__(self):
        self.calls = []
        self.conflict = False
        self.fail_unregister = False

    def register(self, *args):
        self.calls.append(("register", *args))
        return not self.conflict

    def unregister(self, *args):
        self.calls.append(("unregister", *args))
        return not self.fail_unregister


class HotkeyTests(unittest.TestCase):
    def test_parse_default_and_aliases(self):
        spec = HotkeySpec.parse("Control + `")
        self.assertEqual(spec.canonical, "ctrl+`")
        self.assertEqual((spec.modifiers, spec.virtual_key), (2, 0xC0))
        self.assertEqual(HotkeySpec.parse("SHIFT+CTRL+s").canonical, "ctrl+shift+s")
        self.assertEqual(HotkeySpec.parse("alt+f24").virtual_key, 0x87)

    def test_reject_invalid(self):
        for text in ("", "ctrl", "a", "ctrl+ctrl+a", "ctrl+a+b", "ctrl++",
                     "ctrl+f25", "ctrl+f12", "ctrl+中文"):
            with self.subTest(text=text), self.assertRaises(ValueError):
                HotkeySpec.parse(text)

    def test_replacement_keeps_old_when_conflict(self):
        registrar = FakeRegistrar()
        hotkey = GlobalHotkey(registrar=registrar)
        self.addCleanup(hotkey.close)
        errors = []
        hotkey.error.connect(errors.append)
        self.assertTrue(hotkey.set_hotkey("ctrl+`"))
        self.assertTrue(registrar.calls[0][1])
        self.assertEqual(registrar.calls[0][3], 2 | MOD_NOREPEAT)
        registrar.conflict = True
        self.assertFalse(hotkey.set_hotkey("ctrl+shift+s"))
        self.assertEqual(hotkey.current_hotkey, "ctrl+`")
        self.assertEqual([call[0] for call in registrar.calls], ["register", "register"])
        self.assertIn("占用", errors[-1])
        registrar.conflict = False
        self.assertTrue(hotkey.set_hotkey("ctrl+shift+s"))
        self.assertEqual([call[0] for call in registrar.calls][-2:], ["register", "unregister"])
        hotkey.close()
        count = len(registrar.calls)
        hotkey.close()
        self.assertEqual(count, len(registrar.calls))
        self.assertFalse(hotkey.set_hotkey("ctrl+a"))

    def test_same_hotkey_is_noop(self):
        registrar = FakeRegistrar()
        hotkey = GlobalHotkey(registrar=registrar)
        self.addCleanup(hotkey.close)
        self.assertTrue(hotkey.set_hotkey("Control+S"))
        self.assertTrue(hotkey.set_hotkey("ctrl+s"))
        self.assertEqual(len(registrar.calls), 1)

    def test_failed_release_rolls_back_candidate(self):
        registrar = FakeRegistrar()
        hotkey = GlobalHotkey(registrar=registrar)
        self.addCleanup(hotkey.close)
        hotkey.set_hotkey("ctrl+`")
        registrar.fail_unregister = True
        self.assertFalse(hotkey.set_hotkey("ctrl+a"))
        self.assertEqual(hotkey.current_hotkey, "ctrl+`")
        self.assertEqual([call[0] for call in registrar.calls],
                         ["register", "register", "unregister", "unregister"])
        registrar.fail_unregister = False

    def test_native_message_checks_window_and_identifier(self):
        hotkey = GlobalHotkey(registrar=FakeRegistrar())
        self.addCleanup(hotkey.close)
        hotkey.set_hotkey("ctrl+`")
        signals = []
        hotkey.activated.connect(lambda: signals.append(True))
        msg = wintypes.MSG()
        msg.message = WM_HOTKEY
        msg.hWnd = hotkey._hwnd
        msg.wParam = hotkey._active_id
        self.assertEqual(hotkey._filter.nativeEventFilter(
            b"windows_generic_MSG", ctypes.addressof(msg)), (True, 0))
        self.assertEqual(signals, [True])
        msg.wParam += 1
        self.assertFalse(hotkey._filter.nativeEventFilter(
            b"windows_generic_MSG", ctypes.addressof(msg))[0])


class CaptureTests(unittest.TestCase):
    def test_normalizes_and_clips_drag(self):
        self.assertEqual(selection_rect(QPoint(30, 40), QPoint(-10, -10), QRect(0, 0, 100, 100)),
                         QRect(0, 0, 30, 40))

    def test_crop_negative_origin_mixed_dpi(self):
        capture = DesktopCapture(QRect(-100, 0, 200, 100), [
            ScreenTile(QRect(-100, 0, 100, 100), image(100, 100, "red")),
            ScreenTile(QRect(0, 0, 100, 100), image(200, 200, "blue")),
        ])
        crop = capture.crop(QRect(-50, 10, 100, 50))
        self.assertEqual((crop.width(), crop.height()), (200, 100))
        self.assertEqual(crop.pixelColor(10, 10), QColor("red"))
        self.assertEqual(crop.pixelColor(150, 10), QColor("blue"))
        self.assertTrue(image_png_bytes(crop).startswith(b"\x89PNG"))

    def test_empty_crop_rejected(self):
        capture = DesktopCapture(QRect(0, 0, 100, 100), [
            ScreenTile(QRect(0, 0, 100, 100), image(100, 100, "white"))])
        with self.assertRaises(ValueError):
            capture.crop(QRect(200, 200, 10, 10))

    def test_overlay_confirm_once_and_cancel(self):
        capture = DesktopCapture(QRect(-100, 20, 100, 100), [
            ScreenTile(QRect(-100, 20, 100, 100), image(200, 200, "white"))])
        overlay = CaptureOverlay(capture)
        results, cancellations = [], []
        overlay.accepted.connect(results.append)
        overlay.cancelled.connect(lambda: cancellations.append(True))
        overlay.selection = QRect(10, 10, 20, 30)
        overlay.confirm()
        overlay.confirm()
        overlay.cancel()
        self.assertEqual(len(results), 1)
        self.assertEqual((results[0].width(), results[0].height()), (40, 60))
        self.assertEqual(cancellations, [])
        other = CaptureOverlay(capture)
        other.cancelled.connect(lambda: cancellations.append(True))
        other.cancel()
        self.assertEqual(cancellations, [True])


class OcrServiceTests(unittest.TestCase):
    def setUp(self):
        self.capture = DesktopCapture(QRect(0, 0, 100, 100), [
            ScreenTile(QRect(0, 0, 100, 100), image(100, 100, "white"))])

    def tearDown(self):
        self.assertTrue(pump_until(lambda: not _LIVE_WORKERS))

    def test_async_ocr_runs_off_gui_thread(self):
        threads = []
        async def recognizer(png):
            threads.append(QThread.currentThread() == APP.thread())
            await asyncio.sleep(0.03)
            self.assertTrue(png.startswith(b"\x89PNG"))
            return "张三\n线索 123"
        service = SnipOcrService(capture_provider=lambda: self.capture, recognizer=recognizer)
        self.addCleanup(service.close)
        texts, statuses = [], []
        service.text_ready.connect(texts.append)
        service.status.connect(statuses.append)
        service.start_capture()
        self.assertTrue(service.busy)
        overlay = service._overlay
        service.start_capture()
        self.assertIs(overlay, service._overlay)
        overlay.selection = QRect(0, 0, 20, 20)
        overlay.confirm()
        self.assertTrue(pump_until(lambda: bool(texts)))
        self.assertEqual(texts, ["张三\n线索 123"])
        self.assertEqual(threads, [False])
        self.assertIn("识别中…", statuses)
        self.assertFalse(service.busy)

    def test_capture_failure_is_recoverable(self):
        def fail():
            raise RuntimeError("屏幕不可用")
        service = SnipOcrService(capture_provider=fail)
        self.addCleanup(service.close)
        errors = []
        service.failed.connect(errors.append)
        service.start_capture()
        self.assertEqual(errors, ["屏幕不可用"])
        self.assertFalse(service.busy)

    def test_empty_and_error_results(self):
        for recognizer, expected in ((lambda png: " ", "未识别到文字"),
                                    (self._failing_recognizer, "测试错误")):
            service = SnipOcrService(capture_provider=lambda: self.capture, recognizer=recognizer)
            errors = []
            service.failed.connect(errors.append)
            service.start_capture()
            service._overlay.selection = QRect(0, 0, 20, 20)
            service._overlay.confirm()
            self.assertTrue(pump_until(lambda: bool(errors)))
            self.assertIn(expected, errors[0])
            self.assertFalse(service.busy)
            service.close()
            self.assertTrue(pump_until(lambda: not _LIVE_WORKERS))

    @staticmethod
    def _failing_recognizer(png):
        raise RuntimeError("测试错误")

    def test_close_cancels_worker_and_suppresses_text(self):
        async def delayed(png):
            await asyncio.sleep(10)
            return "late"
        service = SnipOcrService(capture_provider=lambda: self.capture, recognizer=delayed)
        results = []
        service.text_ready.connect(results.append)
        service.start_capture()
        service._overlay.selection = QRect(0, 0, 20, 20)
        service._overlay.confirm()
        service.close()
        self.assertTrue(pump_until(lambda: not _LIVE_WORKERS))
        self.assertEqual(results, [])
        self.assertFalse(service.busy)

    def test_cancel_does_not_invoke_ocr(self):
        calls = []
        service = SnipOcrService(capture_provider=lambda: self.capture,
                                 recognizer=lambda png: calls.append(png))
        self.addCleanup(service.close)
        cancelled = []
        service.cancelled.connect(lambda: cancelled.append(True))
        service.start_capture()
        service._overlay.cancel()
        self.assertEqual(cancelled, [True])
        self.assertEqual(calls, [])
        self.assertFalse(service.busy)


if __name__ == "__main__":
    unittest.main()
