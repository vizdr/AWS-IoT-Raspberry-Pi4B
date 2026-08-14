"""ESBackend QML module -- SQS-fed port of the original ES_Des_PyQt_QML Backend/ module.

Same QML-facing singleton names/contract as the original (PseudoSensor, TelemetryStore)
so the copied QML tree needs no edits; PseudoSensor is now backed by SqsSensor, fed by
SqsWorker polling raspi4b-telemetry-queue on a background QThread instead of generating
synthetic readings itself.
"""

from PyQt6.QtCore import QThread
from PyQt6.QtQml import qmlRegisterSingletonInstance

from .sqs_sensor import SqsSensor
from .sqs_worker import SqsWorker
from .telemetry_row_model import TelemetryRow, TelemetryRowModel
from .telemetry_store import TelemetryStore

__all__ = ["TelemetryRow", "TelemetryRowModel", "SqsSensor", "SqsWorker", "TelemetryStore", "register"]

_QML_URI = "ESBackend"
_QML_MAJOR = 1
_QML_MINOR = 0

_instances = {}


def register():
    """Create and register the ESBackend QML singletons, and start the SQS worker
    thread. Call once, before engine.load(). Returns a dict including "thread" and
    "worker" so main.py can stop them cleanly on app exit.
    """
    if _instances:
        return _instances

    sensor = SqsSensor()
    qmlRegisterSingletonInstance(_QML_URI, _QML_MAJOR, _QML_MINOR, "PseudoSensor", sensor)

    store = TelemetryStore()
    qmlRegisterSingletonInstance(_QML_URI, _QML_MAJOR, _QML_MINOR, "TelemetryStore", store)

    worker = SqsWorker()
    thread = QThread()
    worker.moveToThread(thread)
    thread.started.connect(worker.run)
    worker.readingReceived.connect(sensor.on_reading_received)
    worker.errorOccurred.connect(store.setErrorText)
    thread.start()

    _instances["PseudoSensor"] = sensor
    _instances["TelemetryStore"] = store
    _instances["worker"] = worker
    _instances["thread"] = thread
    return _instances


def shutdown():
    """Stop the SQS worker thread cleanly. Call from QApplication.aboutToQuit."""
    if not _instances:
        return
    worker = _instances["worker"]
    thread = _instances["thread"]
    worker.stop()
    thread.quit()
    thread.wait(25000)  # up to WaitTimeSeconds(20) + a margin for the in-flight poll to return
