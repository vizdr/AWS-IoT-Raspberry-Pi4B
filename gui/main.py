import os
import sys
from pathlib import Path

os.environ.setdefault(
    "QT_QUICK_CONTROLS_CONF", str(Path(__file__).parent / "qml" / "ESDesignQML" / "qtquickcontrols2.conf")
)

from PyQt6.QtWidgets import QApplication  # noqa: E402  (QtCharts needs a real QApplication, not QGuiApplication --
# it depends on QtWidgets internally even when only used from QML; without it, ChartView crashes during load())
from PyQt6.QtQml import QQmlApplicationEngine  # noqa: E402
from PyQt6.QtQuick import QQuickWindow  # noqa: E402, F401 (registers QtQuick types with PyQt6's SIP layer --
# engine.rootObjects() needs to wrap QQuickWindow instances, and without this import PyQt6 falls back to
# wrapping them as plain QWindow, which crashes rather than raising a normal Python exception)

import backend  # noqa: E402

if __name__ == "__main__":
    app = QApplication(sys.argv)
    backend.register()  # must happen before engine.load(); starts the SQS worker thread
    app.aboutToQuit.connect(backend.shutdown)

    engine = QQmlApplicationEngine()
    engine.addImportPath(str(Path(__file__).parent / "qml" / "ESDesignQML"))
    engine.load(str(Path(__file__).parent / "qml" / "Main.qml"))

    if not engine.rootObjects():
        sys.exit(-1)

    sys.exit(app.exec())
