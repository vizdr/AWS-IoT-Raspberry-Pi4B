from PyQt6.QtCore import QObject, pyqtProperty, pyqtSignal, pyqtSlot


class TelemetryStore(QObject):
    """Minimal port of the original TelemetryStore -- QML only binds errorText from it
    (an error banner: `visible: TelemetryStore.errorText !== ""`). Repurposed here to
    surface SqsWorker connection/parse errors instead of generating its own readings.
    """

    errorTextChanged = pyqtSignal()

    def __init__(self, parent=None):
        super().__init__(parent)
        self._error_text = ""

    @pyqtProperty(str, notify=errorTextChanged)
    def errorText(self):
        return self._error_text

    @pyqtSlot(str)
    def setErrorText(self, text: str):
        if self._error_text == text:
            return
        self._error_text = text
        self.errorTextChanged.emit()
