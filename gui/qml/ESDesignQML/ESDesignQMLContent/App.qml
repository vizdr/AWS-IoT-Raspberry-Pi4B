import QtQuick
import QtQuick.Window
import ESDesignQML
import ESBackend

Window {
    id: rootWindow

    // Screen01 is a fixed 1920x1080 design canvas (Constants.width/height) --
    // shrink it to fit whatever display is actually available (e.g. a
    // smaller Pi monitor), but never scale it up past its designed size.
    //
    // Raspberry Pi OS's taskbar (wf-panel-pi) reserves space at the top of the
    // screen, but Screen.desktopAvailableHeight doesn't reflect that under labwc --
    // it reports the full screen height, so without this margin the frameless
    // window is sized/placed as if the taskbar didn't exist and its top edge ends
    // up rendered behind it.
    readonly property real topPanelMargin: 48

    readonly property real fitScale: Math.min(
        1.0,
        Screen.desktopAvailableWidth / mainScreen.width,
        (Screen.desktopAvailableHeight - topPanelMargin) / mainScreen.height
    )

    width: mainScreen.width * fitScale
    height: mainScreen.height * fitScale
    x: Math.max(0, (Screen.desktopAvailableWidth - width) / 2)
    y: topPanelMargin

    visible: true
    title: "ES-Design-QML"
    flags: Qt.Window | Qt.FramelessWindowHint

    Screen01 {
        id: mainScreen

        anchors.centerIn: parent
        scale: rootWindow.fitScale
    }

    Connections {
        target: mainScreen.readButton
        function onClicked() { PseudoSensor.generate_values(true) }
    }

    Connections {
        target: mainScreen.closeButton
        function onClicked() { Qt.quit() }
    }

    Connections {
        target: mainScreen.snapshotButton
        function onClicked()
        {

            PseudoSensor.generate_values()
        }
    }

    Connections {
        target: mainScreen.humThresholdSpin
        function onValueModified() { PseudoSensor.thresholdHum = mainScreen.humThresholdSpin.value }
    }

    Connections {
        target: mainScreen.tempThresholdSpin
        function onValueModified() { PseudoSensor.thresholdTempValue = mainScreen.tempThresholdSpin.value }
    }

    Connections {
        target: mainScreen.tempUnitToggle
        function onToggled() { PseudoSensor.useFahrenheit = mainScreen.tempUnitToggle.checked }
    }

    Connections {
        target: PseudoSensor
        function onStatisticsChanged() {
            const temperatures = PseudoSensor.statTemperaturePoints
            const humidities = PseudoSensor.statHumidityPoints

            mainScreen.tempLineSeries.clear()
            mainScreen.humLineSeries.clear()

            for (let i = 0; i < temperatures.length; ++i)
                mainScreen.tempLineSeries.append(i, temperatures[i])
            for (let i = 0; i < humidities.length; ++i)
                mainScreen.humLineSeries.append(i, humidities[i])
        }
    }
}
