from PyQt6.QtCore import QObject, pyqtProperty, pyqtSignal, pyqtSlot

from .telemetry_row_model import TelemetryRow, TelemetryRowModel

# Fixed physical bounds for the temperature threshold, always in Celsius.
_THRESHOLD_TEMP_MIN_C = -50.0
_THRESHOLD_TEMP_MAX_C = 150.0


def _celsius_to_fahrenheit(celsius: float) -> float:
    return celsius * 9.0 / 5.0 + 32.0


def _fahrenheit_to_celsius(fahrenheit: float) -> float:
    return (fahrenheit - 32.0) * 5.0 / 9.0


def _format_stat(values: list[float], reduce, to_fahrenheit: bool = False) -> str:
    if not values:
        return "—"  # em dash: no data yet
    value = reduce(values)
    if to_fahrenheit:
        value = _celsius_to_fahrenheit(value)
    return f"{value:.1f}"


def _stat_avg(values: list[float]) -> float:
    return sum(values) / len(values)


class SqsSensor(QObject):
    """QML-facing data source, registered under the singleton name PseudoSensor so the
    QML tree (copied unchanged from ES_Des_PyQt_QML) needs no edits. Unlike the
    original, readings are not self-generated -- they arrive via on_reading_received(),
    fed by SqsWorker's readingReceived signal for real messages drained from
    raspi4b-telemetry-queue.
    """

    readoutChanged = pyqtSignal()
    thresholdHumChanged = pyqtSignal()
    thresholdTempChanged = pyqtSignal()
    statisticsChanged = pyqtSignal()
    alertStateChanged = pyqtSignal()
    useFahrenheitChanged = pyqtSignal()

    def __init__(self, parent=None):
        super().__init__(parent)

        self._hum_value = 0.0
        self._temp_value = 0.0
        self._last_update = ""

        self._thresh_hum = 70.0
        self._thresh_temp = 35.0

        self._rows = TelemetryRowModel(self)
        self._stat_rows = TelemetryRowModel(self)

        self._stat_collecting = False
        self._stat_ready = False
        self._stat_humidity: list[float] = []
        self._stat_temperature: list[float] = []

        self._use_fahrenheit = False

    # -- current reading -------------------------------------------------

    @pyqtProperty(str, notify=readoutChanged)
    def snapHumidity(self):
        return f"{self._hum_value:.1f}"

    @pyqtProperty(str, notify=readoutChanged)
    def snapTemperature(self):
        value = _celsius_to_fahrenheit(self._temp_value) if self._use_fahrenheit else self._temp_value
        return f"{value:.1f}"

    @pyqtProperty(str, notify=readoutChanged)
    def snapTimeStamp(self):
        return self._last_update

    # -- thresholds --------------------------------------------------------

    def _getThresholdHum(self):
        return f"{self._thresh_hum:.1f}"

    def _setThresholdHum(self, thresh_hum: str):
        threshold = float(thresh_hum)
        if self._thresh_hum == threshold:
            return
        self._thresh_hum = threshold
        self.thresholdHumChanged.emit()
        self.alertStateChanged.emit()

    thresholdHum = pyqtProperty(str, fget=_getThresholdHum, fset=_setThresholdHum, notify=thresholdHumChanged)

    def _getThresholdTemp(self):
        return f"{self._thresh_temp:.1f}"

    def _setThresholdTemp(self, thresh_temp: str):
        threshold = float(thresh_temp)
        if self._thresh_temp == threshold:
            return
        self._thresh_temp = threshold
        self.thresholdTempChanged.emit()
        self.alertStateChanged.emit()

    thresholdTemp = pyqtProperty(str, fget=_getThresholdTemp, fset=_setThresholdTemp, notify=thresholdTempChanged)

    @pyqtProperty(bool, notify=alertStateChanged)
    def humidityExceeded(self):
        return self._hum_value > self._thresh_hum

    @pyqtProperty(bool, notify=alertStateChanged)
    def temperatureExceeded(self):
        return self._temp_value > self._thresh_temp

    @pyqtProperty(int, notify=thresholdHumChanged)
    def thresholdHumValue(self):
        return round(self._thresh_hum)

    def _getThresholdTempValue(self):
        value = _celsius_to_fahrenheit(self._thresh_temp) if self._use_fahrenheit else self._thresh_temp
        return round(value)

    def _setThresholdTempValue(self, value: int):
        celsius = _fahrenheit_to_celsius(value) if self._use_fahrenheit else float(value)
        self._setThresholdTemp(f"{celsius:.1f}")

    thresholdTempValue = pyqtProperty(
        int, fget=_getThresholdTempValue, fset=_setThresholdTempValue, notify=thresholdTempChanged
    )

    @pyqtProperty(int, notify=thresholdTempChanged)
    def thresholdTempMin(self):
        value = _celsius_to_fahrenheit(_THRESHOLD_TEMP_MIN_C) if self._use_fahrenheit else _THRESHOLD_TEMP_MIN_C
        return round(value)

    @pyqtProperty(int, notify=thresholdTempChanged)
    def thresholdTempMax(self):
        value = _celsius_to_fahrenheit(_THRESHOLD_TEMP_MAX_C) if self._use_fahrenheit else _THRESHOLD_TEMP_MAX_C
        return round(value)

    def _getUseFahrenheit(self):
        return self._use_fahrenheit

    def _setUseFahrenheit(self, value: bool):
        if self._use_fahrenheit == value:
            return
        self._use_fahrenheit = value
        self._rows.setUseFahrenheit(value)
        self._stat_rows.setUseFahrenheit(value)

        self.useFahrenheitChanged.emit()
        self.readoutChanged.emit()
        self.statisticsChanged.emit()
        self.thresholdTempChanged.emit()

    useFahrenheit = pyqtProperty(bool, fget=_getUseFahrenheit, fset=_setUseFahrenheit, notify=useFahrenheitChanged)

    # -- models --------------------------------------------------------------

    @pyqtProperty(QObject, constant=True)
    def rows(self):
        return self._rows

    @pyqtProperty(QObject, constant=True)
    def stat_rows(self):
        return self._stat_rows

    # -- reading ingestion (replaces the original's random-based generation) --------

    @pyqtSlot(dict)
    def on_reading_received(self, reading: dict):
        """Connected to SqsWorker.readingReceived -- one call per real SQS message."""
        self._hum_value = float(reading["humidity"])
        self._temp_value = float(reading["temperature"])
        self._last_update = str(reading["ts"])

        row = TelemetryRow(ts=self.snapTimeStamp, temperature=self._temp_value, humidity=self.snapHumidity)
        self._rows.prependRow(row, TelemetryRowModel.kMaxRows)

        if self._stat_collecting:
            self._stat_rows.prependRow(row, TelemetryRowModel.kStatisticRows)
            self._stat_humidity.insert(0, self._hum_value)
            self._stat_temperature.insert(0, self._temp_value)

            if len(self._stat_humidity) >= TelemetryRowModel.kStatisticRows:
                self._stat_collecting = False
                self._stat_ready = True

            self.statisticsChanged.emit()

        self.readoutChanged.emit()
        self.alertStateChanged.emit()

    # -- QML button hooks (same names/signatures as the original so App.qml needs no
    #    edits: PseudoSensor.generate_values() and PseudoSensor.generate_values(true)) --

    @pyqtSlot()
    @pyqtSlot(bool)
    def generate_values(self, isStatistic: bool = False):
        if not isStatistic:
            # Snapshot button: data is already live-updating on every arrival, so
            # there's nothing to manufacture -- no-op.
            return

        # "Read last 10" button: start accumulating the next 10 messages as they
        # arrive, event-paced rather than QTimer-paced.
        self._stat_rows.clear()
        self._stat_humidity.clear()
        self._stat_temperature.clear()
        self._stat_collecting = True
        self._stat_ready = False
        self.statisticsChanged.emit()

    # -- statistics --------------------------------------------------------

    @pyqtProperty(str, notify=statisticsChanged)
    def minHumidity(self):
        return _format_stat(self._stat_humidity, min)

    @pyqtProperty(str, notify=statisticsChanged)
    def maxHumidity(self):
        return _format_stat(self._stat_humidity, max)

    @pyqtProperty(str, notify=statisticsChanged)
    def avgHumidity(self):
        return _format_stat(self._stat_humidity, _stat_avg)

    @pyqtProperty(str, notify=statisticsChanged)
    def minTemperature(self):
        return _format_stat(self._stat_temperature, min, self._use_fahrenheit)

    @pyqtProperty(str, notify=statisticsChanged)
    def maxTemperature(self):
        return _format_stat(self._stat_temperature, max, self._use_fahrenheit)

    @pyqtProperty(str, notify=statisticsChanged)
    def avgTemperature(self):
        return _format_stat(self._stat_temperature, _stat_avg, self._use_fahrenheit)

    @pyqtProperty(list, notify=statisticsChanged)
    def statHumidityPoints(self):
        # _stat_humidity is newest-first; reverse to chronological order for the graph.
        return list(reversed(self._stat_humidity))

    @pyqtProperty(list, notify=statisticsChanged)
    def statTemperaturePoints(self):
        values = reversed(self._stat_temperature)
        if self._use_fahrenheit:
            return [_celsius_to_fahrenheit(v) for v in values]
        return list(values)

    @pyqtProperty(float, notify=statisticsChanged)
    def statHumidityAxisMin(self):
        return 0.0 if not self._stat_humidity else min(self._stat_humidity) - 1.0

    @pyqtProperty(float, notify=statisticsChanged)
    def statHumidityAxisMax(self):
        return 10.0 if not self._stat_humidity else max(self._stat_humidity) + 1.0

    @pyqtProperty(float, notify=statisticsChanged)
    def statTemperatureAxisMin(self):
        if not self._stat_temperature:
            return 0.0
        value = min(self._stat_temperature)
        return (_celsius_to_fahrenheit(value) if self._use_fahrenheit else value) - 1.0

    @pyqtProperty(float, notify=statisticsChanged)
    def statTemperatureAxisMax(self):
        if not self._stat_temperature:
            return 10.0
        value = max(self._stat_temperature)
        return (_celsius_to_fahrenheit(value) if self._use_fahrenheit else value) + 1.0

    @pyqtProperty(int, notify=statisticsChanged)
    def statProgress(self):
        return len(self._stat_humidity)

    @pyqtProperty(int, constant=True)
    def statTotal(self):
        return TelemetryRowModel.kStatisticRows

    @pyqtProperty(bool, notify=statisticsChanged)
    def statReady(self):
        return self._stat_ready

    @pyqtProperty(str, notify=statisticsChanged)
    def statStatusText(self):
        if self._stat_collecting:
            return f"Collecting statistics… {len(self._stat_humidity)}/{TelemetryRowModel.kStatisticRows}"
        if self._stat_ready:
            return "Statistic over the last 10 readings"
        return 'Press "Read last 10" to collect statistics'
