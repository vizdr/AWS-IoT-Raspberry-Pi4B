import json
import threading

import boto3
from PyQt6.QtCore import QObject, pyqtSignal, pyqtSlot

# Must match ../sqs_client.py -- this worker replaces that console consumer.
REGION = "eu-central-1"
QUEUE_URL = "https://sqs.eu-central-1.amazonaws.com/596633517506/raspi4b-telemetry-queue"


class SqsWorker(QObject):
    """Long-polls the telemetry queue on a background thread.

    Must run off the Qt main thread: receive_message(WaitTimeSeconds=20) blocks for up
    to 20s per call, which would freeze the UI if run there. Move an instance of this
    to a QThread and connect thread.started to run().
    """

    readingReceived = pyqtSignal(dict)
    errorOccurred = pyqtSignal(str)

    def __init__(self, queue_url: str = QUEUE_URL, parent=None):
        super().__init__(parent)
        self._queue_url = queue_url
        self._stop_event = threading.Event()

    @pyqtSlot()
    def stop(self):
        # Sets the flag checked between polls; since a poll can already be blocked for
        # up to WaitTimeSeconds, the thread may take that long to actually exit.
        self._stop_event.set()

    @pyqtSlot()
    def run(self):
        try:
            sqs = boto3.client("sqs", region_name=REGION)
        except Exception as exc:
            self.errorOccurred.emit(f"Failed to create SQS client: {exc}")
            return

        while not self._stop_event.is_set():
            try:
                response = sqs.receive_message(
                    QueueUrl=self._queue_url,
                    MaxNumberOfMessages=10,
                    WaitTimeSeconds=20,
                )
            except Exception as exc:
                self.errorOccurred.emit(f"SQS receive_message failed: {exc}")
                self._stop_event.wait(5)
                continue

            for message in response.get("Messages", []):
                try:
                    reading = json.loads(message["Body"])
                except (KeyError, json.JSONDecodeError) as exc:
                    self.errorOccurred.emit(f"Malformed message: {exc}")
                else:
                    self.readingReceived.emit(reading)

                sqs.delete_message(QueueUrl=self._queue_url, ReceiptHandle=message["ReceiptHandle"])
