"""剧本杀便签应用入口。"""
import sys
import traceback

from PySide6.QtWidgets import QApplication, QMessageBox

from clueboard.main_window import APP_NAME, create_application


def main() -> int:
    try:
        app, _manager = create_application()
        return app.exec()
    except Exception as exc:
        message = f"{APP_NAME} 启动失败：{exc}"
        try:
            app = QApplication.instance() or QApplication(sys.argv)
            QMessageBox.critical(None, APP_NAME, message)
        except Exception:
            pass
        traceback.print_exc()
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
