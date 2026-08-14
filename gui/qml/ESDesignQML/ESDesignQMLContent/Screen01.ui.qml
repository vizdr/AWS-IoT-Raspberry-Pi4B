

/*
This is a UI file (.ui.qml) that is intended to be edited in Qt Design Studio only.
It is supposed to be strictly declarative and only uses a subset of QML. If you edit
this file manually, you might introduce QML code that is not supported by Qt Design Studio.
Check out https://doc.qt.io/qtcreator/creator-quick-ui-forms.html for details on .ui.qml files.
*/
import QtQuick
import QtQuick.Controls
import ESDesignQML
import ESBackend
import QtQuick.Layouts
import QtCharts

Rectangle {
    id: root
    width: Constants.width
    height: Constants.height

    color: Constants.backgroundColor

    // Exposed so the wrapper .qml can attach onClicked handlers.
    // A .ui.qml file must not contain JavaScript itself.
    property alias snapshotButton: snapshotButton
    property alias readButton: readButton
    property alias statisticButton: statisticButton
    property alias closeButton: closeButton
    property alias humThresholdSpin: humThresholdSpin
    property alias tempThresholdSpin: tempThresholdSpin
    property alias tempUnitToggle: tempUnitToggle
    property alias tempLineSeries: tempLineSeries
    property alias humLineSeries: humLineSeries

    // Shared geometry for header + delegate so the columns stay aligned.
    readonly property int valueColumnWidth: 110
    readonly property int tableRowHeight: 26

    ColumnLayout {
        id: columnLayout
        anchors.fill: parent
        anchors.topMargin: 10
        anchors.leftMargin: 10
        anchors.rightMargin: 10
        anchors.bottomMargin: 2
        spacing: 12

        RowLayout {
            id: rowLayoutTop

            spacing: 12
            Layout.fillWidth: true

            Button {
                id: snapshotButton
                text: qsTr("Take snapshot")
                Layout.minimumWidth: 120
            }

            Button {
                id: readButton
                text: qsTr("Read last 10")
                Layout.minimumWidth: 120
            }

            Button {
                id: statisticButton
                text: qsTr("Statistics")
                Layout.minimumWidth: 120
            }

            Label {
                text: qsTr("Humidity limit (%)")
            }

            SpinBox {
                id: humThresholdSpin
                from: 0
                to: 100
                stepSize: 1
                editable: true
                value: PseudoSensor.thresholdHumValue
                Layout.preferredWidth: 150
            }

            Label {
                text: tempUnitToggle.checked ? qsTr("Temp. limit (°F)") : qsTr(
                                                   "Temp. limit (°C)")
            }

            SpinBox {
                id: tempThresholdSpin
                from: PseudoSensor.thresholdTempMin
                to: PseudoSensor.thresholdTempMax
                stepSize: 1
                editable: true
                value: PseudoSensor.thresholdTempValue
                Layout.preferredWidth: 150
            }

            Button {
                id: tempUnitToggle
                checkable: true
                text: checked ? qsTr("Show °C") : qsTr("Show °F")
                Layout.minimumWidth: 110
            }
            // Spacer: absorbs all leftover width and pushes the close
            // button to the right edge at any window size.
            Item {
                id: item1
                Layout.fillWidth: true
                Layout.preferredWidth: 1
            }

            RoundButton {
                id: closeButton
                text: "\u00D7"
            }
        }

        // ------------------------------------------------------------------
        // Telemetry table
        // ------------------------------------------------------------------

        // ------------------------------------------------------------------
        // Latest reading
        // ------------------------------------------------------------------
        Frame {
            id: snapshotFrame
            Layout.fillWidth: true
            Layout.preferredHeight: 100

            ColumnLayout {
                id: columnLayoutCurr
                anchors.fill: parent
                spacing: 4

                RowLayout {
                    id: rowLayoutCurrentVal
                    Layout.fillWidth: true
                    height: 20

                    Item {
                        id: itemRight
                        Layout.fillWidth: true
                        height: 20
                    }

                    Label {
                        id: labelCurrent
                        Layout.fillWidth: true
                        text: qsTr("Current Values")
                        font.bold: true
                        font.pixelSize: 14
                        horizontalAlignment: "AlignHCenter"
                    }

                    Item {
                        id: itemLeft
                        Layout.fillWidth: true
                        height: 20
                    }
                }

                GridLayout {
                    Layout.fillWidth: true
                    Layout.fillHeight: true
                    columns: 3
                    rows: 3
                    columnSpacing: 24
                    rowSpacing: 4

                    Label {

                        text: qsTr("Humidity")
                        color: PseudoSensor.humidityExceeded ? "#b3261e" : "black"
                    }
                    Label {
                        text: qsTr("Temperature")
                        color: PseudoSensor.temperatureExceeded ? "#b3261e" : "black"
                    }
                    Label {
                        text: qsTr("Last update")
                    }

                    TextField {
                        text: PseudoSensor.snapHumidity
                        Layout.fillWidth: true
                        Layout.minimumWidth: 120
                        readOnly: true
                        color: PseudoSensor.humidityExceeded ? "#b3261e" : "black"
                    }

                    TextField {
                        Layout.fillWidth: true
                        Layout.minimumWidth: 120
                        readOnly: true
                        text: PseudoSensor.snapTemperature
                        color: PseudoSensor.temperatureExceeded ? "#b3261e" : "black"
                    }

                    TextField {
                        Layout.fillWidth: true
                        Layout.minimumWidth: 160
                        readOnly: true
                        text: PseudoSensor.snapTimeStamp
                    }
                }
            }
        }

        // ------------------------------------------------------------------
        // Status line — stays out of the layout flow when there is no error
        // ------------------------------------------------------------------
        Label {
            Layout.fillWidth: true
            visible: TelemetryStore.errorText !== ""
            color: "#b3261e"
            text: TelemetryStore.errorText
        }

        Frame {
            id: statisticsFrame

            Layout.fillWidth: true
            Layout.fillHeight: false
            Layout.minimumHeight: 0

            ColumnLayout {
                id: columnLayoutStat
                anchors.fill: parent
                RowLayout {
                    id: rowLayoutStatTop
                    Layout.fillWidth: true
                    Layout.preferredWidth: 950
                    Layout.preferredHeight: 20
                    Item {
                        id: item2
                        width: 800
                        height: 20
                    }

                    Label {
                        id: labelStatTop
                        height: 20
                        text: PseudoSensor.statStatusText
                        font.bold: true
                        font.pixelSize: 14
                    }
                }

                RowLayout {
                    id: rowLayoutStertHead
                    Layout.fillWidth: true
                    Layout.fillHeight: false
                    Layout.preferredHeight: 70
                    Rectangle {
                        id: rectangleHumMin
                        color: "#e4e6e9"
                        border.color: "#c4c8cc"
                        Layout.fillHeight: false
                        Layout.preferredHeight: 52
                        Layout.fillWidth: true

                        ColumnLayout {
                            id: columnLayouHumStattMin
                            anchors.fill: parent

                            Text {
                                id: textHumStat

                                text: qsTr("Humidity Min.")
                                font.pixelSize: 12
                            }

                            TextField {
                                id: textFieldHum
                                Layout.preferredWidth: 120
                                readOnly: true
                                text: PseudoSensor.minHumidity
                            }
                        }
                    }

                    Rectangle {
                        id: rectangleHumMax
                        color: "#e4e6e9"
                        border.color: "#c4c8cc"
                        ColumnLayout {
                            id: columnLayouHumStattMax
                            anchors.fill: parent
                            Text {
                                id: textHumStat1
                                text: qsTr("Humidity Max.")
                                font.pixelSize: 12
                            }

                            TextField {
                                id: textFieldHumMin
                                readOnly: true
                                text: PseudoSensor.maxHumidity
                                Layout.preferredWidth: 120
                            }
                        }
                        Layout.preferredHeight: 52
                        Layout.fillWidth: true
                        Layout.fillHeight: false
                    }

                    Rectangle {
                        id: rectangleHumAv
                        color: "#e4e6e9"
                        border.color: "#c4c8cc"
                        Layout.fillHeight: false
                        Layout.preferredHeight: 52
                        Layout.fillWidth: true

                        ColumnLayout {
                            id: columnLayoutHumAv

                            Text {
                                id: textHumAv
                                text: qsTr("Humidity Averaged")
                                font.pixelSize: 12
                            }

                            TextField {
                                id: textFieldHumAv
                                Layout.preferredWidth: 120
                                readOnly: true
                                text: PseudoSensor.avgHumidity
                            }
                        }
                    }

                    Rectangle {
                        id: rectangleTempMin
                        color: "#e4e6e9"
                        border.color: "#c4c8cc"
                        Layout.fillHeight: false
                        Layout.preferredHeight: 52
                        Layout.fillWidth: true

                        ColumnLayout {
                            id: columnLayoutTempStatMin
                            anchors.fill: parent

                            Text {
                                id: textTempStatMin
                                text: qsTr("Temperatue Min.")
                                font.pixelSize: 12
                            }

                            TextField {
                                id: textFieldTempStatMin
                                Layout.preferredWidth: 120
                                readOnly: true
                                text: PseudoSensor.minTemperature
                            }
                        }
                    }

                    Rectangle {
                        id: rectangleTempMax
                        color: "#e4e6e9"
                        border.color: "#c4c8cc"
                        ColumnLayout {
                            id: columnLayoutTempStatMax
                            anchors.fill: parent
                            Text {
                                id: textTempStatMin1
                                text: qsTr("Temperatue Max.")
                                font.pixelSize: 12
                            }

                            TextField {
                                id: textFieldTempStatMin1
                                readOnly: true
                                text: PseudoSensor.maxTemperature
                                Layout.preferredWidth: 120
                            }
                        }
                        Layout.preferredHeight: 52
                        Layout.fillWidth: true
                        Layout.fillHeight: false
                    }

                    Rectangle {
                        id: rectangleTempStatAv
                        color: "#e4e6e9"
                        border.color: "#c4c8cc"
                        ColumnLayout {
                            id: columnLayoutTempStatAv
                            anchors.fill: parent
                            Text {
                                id: textTempStat1
                                text: qsTr("Temperatue Averaged")
                                font.pixelSize: 12
                            }

                            TextField {
                                id: textFieldTempStatAv
                                readOnly: true
                                text: PseudoSensor.avgTemperature
                                Layout.preferredWidth: 120
                            }
                        }
                        Layout.preferredHeight: 52
                        Layout.fillWidth: true
                        Layout.fillHeight: false
                    }
                }

                ListView {
                    id: listViewStatistic
                    Layout.fillHeight: true
                    Layout.fillWidth: true
                    Layout.minimumHeight: 160
                    clip: true
                    boundsBehavior: Flickable.StopAtBounds
                    reuseItems: true

                    model: PseudoSensor.stat_rows

                    ScrollBar.vertical: ScrollBar {}
                    delegate: RowLayout {
                        width: listViewStatistic.width
                        height: root.tableRowHeight
                        spacing: 0

                        Rectangle {
                            Layout.fillWidth: true
                            Layout.fillHeight: true
                            color: index % 2 ? "#f7f8f9" : "#ffffff"
                            border.color: "#e4e6e9"

                            Text {
                                anchors.fill: parent
                                anchors.leftMargin: 8
                                verticalAlignment: Text.AlignVCenter
                                text: model.ts
                            }
                        }

                        Rectangle {
                            Layout.preferredWidth: root.valueColumnWidth
                            Layout.fillHeight: true
                            color: index % 2 ? "#f7f8f9" : "#ffffff"
                            border.color: "#e4e6e9"

                            Text {
                                anchors.fill: parent
                                anchors.rightMargin: 8
                                horizontalAlignment: Text.AlignRight
                                verticalAlignment: Text.AlignVCenter
                                text: model.temperature
                            }
                        }

                        Rectangle {
                            Layout.preferredWidth: root.valueColumnWidth
                            Layout.fillHeight: true
                            color: index % 2 ? "#f7f8f9" : "#ffffff"
                            border.color: "#e4e6e9"

                            Text {
                                anchors.fill: parent
                                anchors.rightMargin: 8
                                horizontalAlignment: Text.AlignRight
                                verticalAlignment: Text.AlignVCenter
                                text: model.humidity
                            }
                        }
                    }
                }
            }
        }

        Frame {
            id: frameGraphs
            Layout.fillWidth: true
            Layout.fillHeight: true
            Layout.minimumHeight: 150
            visible: PseudoSensor.statProgress > 0

            topPadding: 1
            leftPadding: 1
            rightPadding: 1
            bottomPadding: 2

            RowLayout {
                anchors.fill: parent
                spacing: 8

                ColumnLayout {
                    Layout.fillWidth: true
                    Layout.fillHeight: true
                    spacing: 2

                    Label {
                        text: tempUnitToggle.checked ? qsTr("Temperature (°F)") : qsTr(
                                                           "Temperature (°C)")
                        font.bold: true
                        font.pixelSize: 12
                    }

                    ChartView {
                        id: tempGraphsView
                        Layout.fillWidth: true
                        Layout.fillHeight: true
                        legend.visible: false
                        antialiasing: true
                        backgroundRoundness: 0

                        ValueAxis {
                            id: tempAxisX
                            min: 0
                            max: PseudoSensor.statTotal - 1
                            tickCount: PseudoSensor.statTotal
                            gridLineColor: "#d3d3d3"
                        }

                        ValueAxis {
                            id: tempAxisY
                            min: PseudoSensor.statTemperatureAxisMin
                            max: PseudoSensor.statTemperatureAxisMax
                            gridLineColor: "#d3d3d3"
                        }

                        LineSeries {
                            id: tempLineSeries
                            axisX: tempAxisX
                            axisY: tempAxisY
                            color: "magenta"
                        }
                    }
                }

                ColumnLayout {
                    Layout.fillWidth: true
                    Layout.fillHeight: true
                    spacing: 2

                    Label {
                        text: qsTr("Humidity (%)")
                        font.bold: true
                        font.pixelSize: 12
                    }

                    ChartView {
                        id: humGraphsView
                        Layout.fillWidth: true
                        Layout.fillHeight: true
                        legend.visible: false
                        antialiasing: true
                        backgroundRoundness: 0

                        ValueAxis {
                            id: humAxisX
                            min: 0
                            max: PseudoSensor.statTotal - 1
                            tickCount: PseudoSensor.statTotal
                            gridLineColor: "#d3d3d3"
                        }

                        ValueAxis {
                            id: humAxisY
                            min: PseudoSensor.statHumidityAxisMin
                            max: PseudoSensor.statHumidityAxisMax
                            gridLineColor: "#d3d3d3"
                        }

                        LineSeries {
                            id: humLineSeries
                            axisX: humAxisX
                            axisY: humAxisY
                            color: "darkblue"
                        }
                    }
                }
            }
        }

        Frame {
            id: telemetryFrame
            Layout.fillWidth: true
            Layout.fillHeight: true
            Layout.minimumHeight: 200

            topPadding: 1
            leftPadding: 1
            rightPadding: 1
            bottomPadding: 2

            ColumnLayout {
                id: columnLayoutTel
                anchors.fill: parent
                spacing: 4
                // header row -------------------------------------------
                RowLayout {
                    id: rowLayoutHeaderT

                    Layout.fillWidth: true
                    Layout.fillHeight: false
                    Layout.preferredHeight: root.tableRowHeight
                    Layout.maximumHeight: root.tableRowHeight
                    Rectangle {
                        id: rectangle

                        color: "#e4e6e9"
                        border.color: "#c4c8cc"
                        Layout.fillHeight: true
                        Layout.fillWidth: true

                        Text {
                            id: textTSH
                            text: qsTr("Timestamp")
                            anchors.fill: parent
                            anchors.leftMargin: 8
                            verticalAlignment: Text.AlignVCenter
                            font.pixelSize: 12
                            font.bold: true
                        }
                    }

                    Rectangle {
                        Layout.preferredWidth: root.valueColumnWidth
                        Layout.fillHeight: true
                        color: "#e4e6e9"
                        border.color: "#c4c8cc"

                        Text {
                            anchors.fill: parent
                            anchors.rightMargin: 8
                            horizontalAlignment: Text.AlignRight
                            verticalAlignment: Text.AlignVCenter
                            font.bold: true
                            text: tempUnitToggle.checked ? qsTr("Temp (°F)") : qsTr(
                                                               "Temp (°C)")
                        }
                    }

                    Rectangle {
                        Layout.preferredWidth: root.valueColumnWidth
                        Layout.fillHeight: true
                        color: "#e4e6e9"
                        border.color: "#c4c8cc"

                        Text {
                            anchors.fill: parent
                            anchors.rightMargin: 8
                            horizontalAlignment: Text.AlignRight
                            verticalAlignment: Text.AlignVCenter
                            font.bold: true
                            text: qsTr("Humidity (%)")
                        }
                    }
                }

                ListView {
                    id: telemetryView
                    Layout.fillHeight: true
                    Layout.fillWidth: true
                    Layout.minimumHeight: 120

                    clip: true
                    boundsBehavior: Flickable.StopAtBounds
                    reuseItems: true
                    model: PseudoSensor.rows

                    ScrollBar.vertical: ScrollBar {}
                    delegate: RowLayout {
                        width: telemetryView.width
                        height: root.tableRowHeight
                        spacing: 0

                        Rectangle {
                            Layout.fillWidth: true
                            Layout.fillHeight: true
                            color: index % 2 ? "#f7f8f9" : "#ffffff"
                            border.color: "#e4e6e9"

                            Text {
                                anchors.fill: parent
                                anchors.leftMargin: 8
                                verticalAlignment: Text.AlignVCenter
                                text: model.ts
                            }
                        }

                        Rectangle {
                            Layout.preferredWidth: root.valueColumnWidth
                            Layout.fillHeight: true
                            color: index % 2 ? "#f7f8f9" : "#ffffff"
                            border.color: "#e4e6e9"

                            Text {
                                anchors.fill: parent
                                anchors.rightMargin: 8
                                horizontalAlignment: Text.AlignRight
                                verticalAlignment: Text.AlignVCenter
                                text: model.temperature
                            }
                        }

                        Rectangle {
                            Layout.preferredWidth: root.valueColumnWidth
                            Layout.fillHeight: true
                            color: index % 2 ? "#f7f8f9" : "#ffffff"
                            border.color: "#e4e6e9"

                            Text {
                                anchors.fill: parent
                                anchors.rightMargin: 8
                                horizontalAlignment: Text.AlignRight
                                verticalAlignment: Text.AlignVCenter
                                text: model.humidity
                            }
                        }
                    }
                }
            }
        }
    }
}
