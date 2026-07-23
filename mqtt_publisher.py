import json
import logging
import ssl

import paho.mqtt.client as mqtt

log = logging.getLogger("mqtt_publisher")

# MQTT configuration
ENDPOINT = "a3dp4umq4qv6ul-ats.iot.eu-central-1.amazonaws.com"
PORT = 8883
CLIENT_ID = "raspi4b-sensor-server"
TOPIC = "sensors/raspi4b/telemetry"

# TLS configuration
CA_CERT = "cert/root-CA.crt"
CERT_FILE = "cert/RasPi4B-VZ-180726.cert.pem"
KEY_FILE = "cert/RasPi4B-VZ-180726.private.key"

# create a new MQTT client and configure TLS settings
def build_client():
    client = mqtt.Client(client_id=CLIENT_ID, callback_api_version=mqtt.CallbackAPIVersion.VERSION2)
    client.tls_set(
        ca_certs=CA_CERT,
        certfile=CERT_FILE,
        keyfile=KEY_FILE,
        tls_version=ssl.PROTOCOL_TLSv1_2,
    )
    client.on_connect = _on_connect
    client.on_disconnect = _on_disconnect
    return client

# MQTT callback functions
def _on_connect(client, userdata, flags, reason_code, properties):
    log.info("Connected to %s (reason_code=%s)", ENDPOINT, reason_code)


def _on_disconnect(client, userdata, flags, reason_code, properties):
    log.warning("Disconnected from %s (reason_code=%s)", ENDPOINT, reason_code)

# MqttPublisher class: wraps the MQTT client and provides a simple interface for publishing messages to a topic.
class MqttPublisher:
    def __init__(self):
        self.client = build_client()
        self.client.connect(ENDPOINT, PORT)
        self.client.loop_start()

    def publish(self, reading):
        payload = json.dumps(reading)
        result = self.client.publish(TOPIC, payload, qos=1)
        result.wait_for_publish(timeout=5)
        log.info("Published to %s: %s", TOPIC, payload)

    def close(self):
        self.client.loop_stop()
        self.client.disconnect()
