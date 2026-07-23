import argparse
import json
import logging

import boto3  # Boto3 is the AWS SDK for Python, which allows to write software that makes use of Amazon services like SQS.

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
log = logging.getLogger("sqs_client")

# AWS SQS queue configuration
REGION = "eu-central-1"
QUEUE_URL = "https://sqs.eu-central-1.amazonaws.com/596633517506/raspi4b-telemetry-queue"

# Function to process the message body, which is expected to be a JSON string containing telemetry data about humidity, temperature, and timestamp.
def process_message(body):
    reading = json.loads(body)
    log.info(
        "H=%.2f T=%.2f ts=%s",
        reading["humidity"],
        reading["temperature"],
        reading["ts"],
    )

# Function to run the SQS client, which continuously polls the specified SQS queue for messages, processes them, and deletes them from the queue after processing.
def run(queue_url):
    sqs = boto3.client("sqs", region_name=REGION)  # Create an SQS client using Boto3
    log.info("Polling %s", queue_url)
    while True:
        # Poll for messages from the SQS queue with long polling (WaitTimeSeconds=20)
        response = sqs.receive_message(
            QueueUrl=queue_url,
            MaxNumberOfMessages=10,
            WaitTimeSeconds=20,
        )
        # Get the list of messages from the response; if there are no messages, continue polling
        messages = response.get("Messages", [])
        if not messages:
            continue
        # Process each message in the list of messages, and delete it from the queue after processing
        for message in messages:
            process_message(message["Body"])
            sqs.delete_message(
                QueueUrl=queue_url,
                ReceiptHandle=message["ReceiptHandle"],
            )

# Entry point of the script; it sets up argument parsing for the queue URL and starts the SQS client.
if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Boto3 SQS telemetry consumer")
    parser.add_argument("--queue-url", default=QUEUE_URL)
    args = parser.parse_args()

    try:
        run(args.queue_url)
    except KeyboardInterrupt:
        log.info("SQS client stopped")
