from .main_window import create_application


def main() -> int:
    app, _manager = create_application()
    return app.exec()


if __name__ == "__main__":
    raise SystemExit(main())
