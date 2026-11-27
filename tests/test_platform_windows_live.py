"""显式启用的本机 Windows OCR 集成测试，经过生产 QThread 路径。"""
import os
import time
import unittest

from PySide6.QtGui import QColor, QFont, QImage, QPainter
from PySide6.QtWidgets import QApplication
from clueboard.platform.windows import SnipOcrService, _LIVE_WORKERS


@unittest.skipUnless(os.environ.get("CLUEBOARD_LIVE_OCR") == "1", "set CLUEBOARD_LIVE_OCR=1 for WinRT OCR")
class LiveWindowsOcrTests(unittest.TestCase):
    def test_engine_recognizes_chinese_and_latin_fixture(self):
        app = QApplication.instance() or QApplication([])
        image = QImage(760, 190, QImage.Format.Format_ARGB32)
        image.fill(QColor("white"))
        painter = QPainter(image)
        painter.setPen(QColor("black"))
        painter.setFont(QFont("Microsoft YaHei", 48))
        painter.drawText(24, 72, "张三 线索 123")
        painter.drawText(24, 145, "Evidence ABC 42")
        painter.end()
        service = SnipOcrService()
        texts, errors = [], []
        service.text_ready.connect(texts.append)
        service.failed.connect(errors.append)
        try:
            # Qt 的 Windows GUI 线程是 STA；直接 asyncio.run 会停在 BitmapDecoder。
            # 使用生产服务创建的 MTA QThread，并在主线程处理完成信号。
            service._recognize(image)
            deadline = time.monotonic() + 12
            while not (texts or errors) and time.monotonic() < deadline:
                app.processEvents()
                time.sleep(0.01)
            self.assertFalse(errors, errors)
            self.assertTrue(texts, "Windows OCR 超过 12 秒未完成")
            normalized = "".join(texts[0].split())
            self.assertIn("张三", normalized)
            self.assertIn("线索", normalized)
            self.assertIn("123", normalized)
            self.assertIn("ABC", normalized)
        finally:
            service.close()
            deadline = time.monotonic() + 3
            while _LIVE_WORKERS and time.monotonic() < deadline:
                app.processEvents()
                time.sleep(0.01)
            self.assertFalse(_LIVE_WORKERS, "OCR 工作线程未结束")


if __name__ == "__main__":
    unittest.main()
