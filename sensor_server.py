import argparse
import logging
import time
from datetime import datetime, timezone

# import the PseudoSensor and MqttPublisher classes from their respective modules
from psuedoSensor import PseudoSensor
from mqtt_publisher import MqttPublisher

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
log = logging.getLogger("sensor_server")

# build a reading from the sensor, rounding the values and adding a timestamp
def build_reading(sensor):
    humidity, temperature = sensor.generate_values()
    return {
        "humidity": round(humidity, 2),
        "temperature": round(temperature, 2),
        "ts": datetime.now(timezone.utc).isoformat(),
    }

# the main loop of the sensor server, which reads from the sensor and calls the on_reading callback
def run(interval_seconds, on_reading):
    sensor = PseudoSensor()
    log.info("Sensor server started, publishing every %ss", interval_seconds)
    while True:
        reading = build_reading(sensor)
        on_reading(reading)   # call the callback function with the reading
        time.sleep(interval_seconds)


def log_reading(reading):
    log.info("H=%.2f T=%.2f ts=%s", reading["humidity"], reading["temperature"], reading["ts"])

# the main entry point for the sensor server script
if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Pseudo-sensor server loop")
    parser.add_argument("--interval", type=float, default=5.0, help="seconds between readings")
    parser.add_argument("--no-publish", action="store_true", help="log only, skip MQTT publish")
    args = parser.parse_args()

    if args.no_publish:
        on_reading = log_reading
    else:
        publisher = MqttPublisher()

        # define a callback function that logs the reading and publishes it to MQTT
        def on_reading(reading):
            log_reading(reading)
            publisher.publish(reading)

    try:
        run(args.interval, on_reading)
    except KeyboardInterrupt:
        log.info("Sensor server stopped")
