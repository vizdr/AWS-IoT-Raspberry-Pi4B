from dataclasses import dataclass

from PyQt6.QtCore import QAbstractListModel, QByteArray, QModelIndex, Qt


@dataclass
class TelemetryRow:
    ts: str
    temperature: float  # always stored in Celsius; formatted per TelemetryRowModel.use_fahrenheit
    humidity: str


class TelemetryRowModel(QAbstractListModel):
    kStatisticRows = 10
    kMaxRows = 20

    TsRole = Qt.ItemDataRole.UserRole + 1
    TemperatureRole = TsRole + 1
    HumidityRole = TsRole + 2

    def __init__(self, parent=None):
        super().__init__(parent)
        self._rows: list[TelemetryRow] = []
        self._use_fahrenheit = False

    def rowCount(self, parent=QModelIndex()):
        if parent.isValid():
            return 0
        return len(self._rows)

    def data(self, index, role):
        if not index.isValid() or not (0 <= index.row() < len(self._rows)):
            return None

        row = self._rows[index.row()]
        if role == self.TsRole:
            return row.ts
        if role == self.TemperatureRole:
            celsius = row.temperature
            value = celsius * 9.0 / 5.0 + 32.0 if self._use_fahrenheit else celsius
            return f"{value:.1f}"
        if role == self.HumidityRole:
            return row.humidity
        return None

    def roleNames(self):
        return {
            self.TsRole: QByteArray(b"ts"),
            self.TemperatureRole: QByteArray(b"temperature"),
            self.HumidityRole: QByteArray(b"humidity"),
        }

    def prependRow(self, row: TelemetryRow, maxRows: int):
        self.beginInsertRows(QModelIndex(), 0, 0)
        self._rows.insert(0, row)
        self.endInsertRows()

        if len(self._rows) > maxRows:
            self.beginRemoveRows(QModelIndex(), maxRows, len(self._rows) - 1)
            del self._rows[maxRows:]
            self.endRemoveRows()

    def clear(self):
        if not self._rows:
            return
        self.beginResetModel()
        self._rows.clear()
        self.endResetModel()

    def setUseFahrenheit(self, value: bool):
        if self._use_fahrenheit == value:
            return
        self._use_fahrenheit = value
        if self._rows:
            self.dataChanged.emit(self.index(0), self.index(len(self._rows) - 1), [self.TemperatureRole])
