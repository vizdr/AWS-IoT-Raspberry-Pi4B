# Pseudo-Sensor → AWS IoT → SQS Pipeline

Pipeline architecture:

```
Pseudo-Sensor Code -> Python Server -> Paho MQTT Lib -> MQTT -> AWS IoT Thing
   -> AWS IoT Thing SQS Rule -> AWS SQS Queue -> Boto3 SQS Lib -> Python Client
```

Target device: Raspberry Pi 4B (aarch64, Raspberry Pi OS / Debian 13).
AWS account: `596633517506`, region `eu-central-1`.
IoT Thing: `RasPi4B-VZ-180726` (cert/key/root-CA/policy provisioned under the
[`cert/`](cert/) subdirectory).

## Step-by-step plan

1. **Pseudo-Sensor Code → Python Server** — wrap the pseudo sensor in a long-running
   loop that periodically generates a reading and hands it off to a pluggable callback.
2. **Paho MQTT Lib → MQTT → AWS IoT Thing** — publish each reading over MQTT with
   mutual TLS (X.509 cert/key) to AWS IoT Core, on a dedicated topic. Requires updating
   the device's IoT policy to allow the new topic/client ID.
3. **AWS IoT Thing SQS Rule → AWS SQS Queue** — an IoT Topic Rule matches messages on
   that topic and forwards them into an SQS queue via an IAM role.
4. **Boto3 SQS Lib → Python Client** — a consumer polls the SQS queue with boto3,
   processes messages, and deletes them once handled.
5. **Ops** — run the publisher as a systemd service on the Pi for unattended operation.

---

## Step 1 — Pseudo-Sensor Code → Python Server

Files:
- [`psuedoSensor.py`](psuedoSensor.py) — the `PseudoSensor` class (unchanged from the
  original code), cycling through fixed humidity/temperature ranges with random jitter.
- [`sensor_server.py`](sensor_server.py) — a long-running loop:
  - Builds a reading dict `{"humidity": ..., "temperature": ..., "ts": <ISO8601 UTC>}`
    every `--interval` seconds (default 5s).
  - Hands each reading to an `on_reading(reading)` callback instead of hardcoding what
    happens to it — this is the plug point for step 2, so the loop itself never needed
    to change when MQTT publishing was added.
  - `--no-publish` flag keeps the old log-only behavior for offline testing.

Verified: running `sensor_server.py` prints readings like
`H=28.66 T=-0.96 ts=2026-07-19T11:19:03.708649+00:00` on a timer.

---

## Step 2 — Paho MQTT Lib → MQTT → AWS IoT Thing

### Policy update

The existing device policy (`RasPi4B-VZ-180726-Policy`) only allowed the sample topics
(`sdk/test/*`) and client IDs (`basicPubSub`, etc.) used by the AWS SDK sample. It was
extended to also allow:

- Publish/Receive on topic `sensors/raspi4b/telemetry`
- Subscribe on topic filter `sensors/raspi4b/telemetry`
- Connect as client `raspi4b-sensor-server`

Applied via:
```bash
aws iot create-policy-version \
  --policy-name RasPi4B-VZ-180726-Policy \
  --policy-document file://cert/RasPi4B-VZ-180726-Policy \
  --set-as-default
```
(`--set-as-default` is the correct flag — the console labels the equivalent action
"set as active".) The local `cert/RasPi4B-VZ-180726-Policy` file is the source of
truth and was edited directly, then pushed as policy version 2.

> Note: the certificate, keys, root CA, and policy file were originally at the
> project root and were later moved into `cert/`. That move required updating the
> hardcoded relative paths in [`mqtt_publisher.py`](mqtt_publisher.py) (`CA_CERT`,
> `CERT_FILE`, `KEY_FILE`) and in [`start.sh`](start.sh) (the root-CA check/download
> and the `--cert`/`--key` arguments) to point at `cert/...` instead of the project
> root — both now reflect the current layout.

### AWS CLI setup (prerequisite)

- Installed AWS CLI v2 for Linux ARM64 (`awscli-exe-linux-aarch64.zip`) since the Pi is
  aarch64.
- Configured credentials via `aws configure` using an IAM access key generated in
  IAM → Users → (user) → Security credentials → Create access key.
- Verified with `aws sts get-caller-identity` → confirmed account `596633517506`, user
  `VladiZ`.

### Publisher module

[`mqtt_publisher.py`](mqtt_publisher.py) — `MqttPublisher` class:
- Endpoint: `a3dp4umq4qv6ul-ats.iot.eu-central-1.amazonaws.com:8883`
- Client ID: `raspi4b-sensor-server`
- Topic: `sensors/raspi4b/telemetry`
- TLS: mutual auth using `cert/root-CA.crt` + `cert/RasPi4B-VZ-180726.cert.pem` +
  `cert/RasPi4B-VZ-180726.private.key`
- Publishes each reading as JSON with QoS 1, waiting for the publish to complete.

`sensor_server.py` now instantiates `MqttPublisher` by default and publishes every
reading (unless `--no-publish` is passed).

### Environment note

Raspberry Pi OS blocks system-wide `pip install` (PEP 668, "externally managed
environment"). Created a project-local virtualenv instead of using
`--break-system-packages`:
```bash
python3 -m venv venv
./venv/bin/pip install paho-mqtt
```
Run scripts with `./venv/bin/python3 sensor_server.py`, not the bare system `python3`.

### Verification

- Ran `sensor_server.py` and confirmed successful connect/publish log lines.
- Independently confirmed in the **AWS IoT Console → MQTT test client**, subscribed to
  `sensors/raspi4b/telemetry`, that the same messages arrive in real time (subscribing
  must happen *before* publishing — MQTT doesn't retain messages by default, so a test
  client opened after the fact sees nothing even though publishing succeeded).

---

## Step 3 — AWS IoT Thing SQS Rule → AWS SQS Queue

### SQS queue

```bash
aws sqs create-queue --queue-name raspi4b-telemetry-queue
```
Queue ARN: `arn:aws:sqs:eu-central-1:596633517506:raspi4b-telemetry-queue`
Queue URL: `https://sqs.eu-central-1.amazonaws.com/596633517506/raspi4b-telemetry-queue`

This is the durable buffer between AWS IoT and any consumer — messages persist here
until explicitly read and deleted, so nothing is lost if a consumer is offline.

### IAM role for the Rules Engine

The Rules Engine needs explicit permission to write to the queue. Two parts:

**Trust policy** — only the IoT service can assume this role. Stored at
[`iam/iot-rule-trust-policy.json`](iam/iot-rule-trust-policy.json):
```json
{
  "Version": "2012-10-17",
  "Statement": [{
    "Effect": "Allow",
    "Principal": { "Service": "iot.amazonaws.com" },
    "Action": "sts:AssumeRole"
  }]
}
```
```bash
aws iam create-role \
  --role-name raspi4b-iot-to-sqs-rule-role \
  --assume-role-policy-document file://iam/iot-rule-trust-policy.json
```

**Permissions policy** — send-message rights on just this one queue. Stored at
[`iam/iot-rule-sqs-permissions.json`](iam/iot-rule-sqs-permissions.json):
```json
{
  "Version": "2012-10-17",
  "Statement": [{
    "Effect": "Allow",
    "Action": "sqs:SendMessage",
    "Resource": "arn:aws:sqs:eu-central-1:596633517506:raspi4b-telemetry-queue"
  }]
}
```
```bash
aws iam put-role-policy \
  --role-name raspi4b-iot-to-sqs-rule-role \
  --policy-name raspi4b-iot-sqs-send \
  --policy-document file://iam/iot-rule-sqs-permissions.json
```
Role ARN: `arn:aws:iam::596633517506:role/raspi4b-iot-to-sqs-rule-role`

### IoT Topic Rule

Stored at [`iam/iot-rule-payload.json`](iam/iot-rule-payload.json):
```json
{
  "sql": "SELECT * FROM 'sensors/raspi4b/telemetry'",
  "description": "Route pseudo-sensor telemetry from RasPi4B to SQS",
  "actions": [{
    "sqs": {
      "roleArn": "arn:aws:iam::596633517506:role/raspi4b-iot-to-sqs-rule-role",
      "queueUrl": "https://sqs.eu-central-1.amazonaws.com/596633517506/raspi4b-telemetry-queue",
      "useBase64": false
    }
  }]
}
```
```bash
aws iot create-topic-rule \
  --rule-name raspi4b_telemetry_to_sqs \
  --topic-rule-payload file://iam/iot-rule-payload.json
```
- `sql`: matches every message published to `sensors/raspi4b/telemetry` (`SELECT *`,
  no filtering).
- `useBase64: false`: keeps the JSON payload as plain text in the SQS message body
  rather than base64-encoding it.
- IoT rule names may only contain letters, digits, and underscores (no hyphens),
  hence `raspi4b_telemetry_to_sqs` rather than a hyphenated name.

### Verification

- `aws iot get-topic-rule --rule-name raspi4b_telemetry_to_sqs` confirmed the rule is
  active (`ruleDisabled: false`) with the correct SQL and action.
- Ran the publisher for ~10s; `ApproximateNumberOfMessages` on the queue went from 0
  to 6.
- `aws sqs receive-message` returned an intact JSON body, e.g.:
  ```json
  {"humidity": 28.46, "temperature": -3.53, "ts": "2026-07-19T11:49:26.758350+00:00"}
  ```
  confirming the payload survives the MQTT → Rules Engine → SQS hop unchanged.

---

## Step 4 — Boto3 SQS Lib → Python Client

> **Superseded by Step 6.** [`gui/`](gui/) now serves as the queue consumer for normal
> use — its background worker performs the same long-poll/parse/delete cycle
> `sqs_client.py` does, but feeds a live GUI instead of the console. `sqs_client.py`
> is kept for reference/headless testing, but **don't run both at the same time**
> against the same queue: SQS delivers each message to only one receiver, so two
> concurrent consumers would silently split the traffic between them rather than both
> seeing everything.

[`sqs_client.py`](sqs_client.py) — a boto3-based consumer, run on the same Raspberry
Pi:
- Long-polls `raspi4b-telemetry-queue` (`receive_message` with `MaxNumberOfMessages=10`,
  `WaitTimeSeconds=20`) — long polling avoids busy-waiting and empty-response cost
  compared to short polling.
- Parses each message body as JSON and logs the reading.
- Calls `delete_message` with the message's `ReceiptHandle` once processed, so it
  isn't redelivered.
- Credentials are picked up automatically from `~/.aws/credentials` (the same profile
  configured earlier for the CLI) — no keys hardcoded in the script.

### Environment

Installed into the same project venv as the publisher:
```bash
./venv/bin/pip install boto3
```
Run with `./venv/bin/python3 sqs_client.py`.

### Verification

- Drained the 6 backlog messages left over from Step 3's test — all logged correctly
  and the queue's `ApproximateNumberOfMessages` dropped to 0 afterward, confirming
  `delete_message` worked (not just `receive_message`).
- Ran `sensor_server.py` (publisher) and `sqs_client.py` (consumer) concurrently:
  every reading generated by the publisher appeared in the consumer's log within
  1–2 seconds, with matching humidity/temperature/timestamp values, and the queue
  returned to empty afterward.

This closes the loop end-to-end: **Pseudo-Sensor → Python Server → Paho MQTT →
AWS IoT Thing → IoT Rule → SQS Queue → Boto3 → Python Client**, all running on the
Raspberry Pi 4B.

## Step 6 — GUI Observer (PyQt6/QML)

[`gui/`](gui/) is a PyQt6/QML dashboard, run on this same Pi's attached display, that
observes the telemetry flowing through the pipeline in real time instead of reading
console logs. It's a port of a separate Coursera project
(`~/MyProjects/Coursera/ES-Design/ES_Des_PyQt_QML`) — same UI (rolling 20-row history,
10-reading statistics batch with Min/Max/Avg and live chart, configurable alert
thresholds, °C/°F toggle) — with the backend swapped from a synthetic random-value
generator to a real SQS consumer.

### What's reused vs. what's new

**Reused, with one Pi-specific fix**: the QML tree (`gui/qml/Main.qml`,
`gui/qml/ESDesignQML/`) — copied verbatim from the reference project, pure
declarative QML with no backend-specific code beyond binding to a singleton named
`PseudoSensor`, so nothing needed porting. One display-fit issue surfaced running it
on this Pi's actual desktop, requiring a small edit to
[`App.qml`](gui/qml/ESDesignQML/ESDesignQMLContent/App.qml): the window's `fitScale`
was computed from `Screen.desktopAvailableHeight`, but under this Pi's `labwc`
Wayland compositor that value doesn't subtract the taskbar's reserved space — so the
frameless window was sized/placed as if the taskbar didn't exist, and its top toolbar
row rendered behind it. Fixed with an explicit `topPanelMargin: 48` subtracted from
the available height before computing `fitScale`, plus explicit `x`/`y` positioning
(centered horizontally, offset by the margin vertically) rather than relying on the
compositor's default placement.

**Reused unchanged**: the rest of the QML tree.

**New**: the Python backend feeding that singleton.
- [`gui/backend/sqs_worker.py`](gui/backend/sqs_worker.py) — `SqsWorker(QObject)`,
  moved to a `QThread`. Runs the same long-poll/delete loop as `sqs_client.py`
  (`receive_message` with `WaitTimeSeconds=20`, then `delete_message`), but instead of
  logging, emits a `readingReceived(dict)` signal per message. Must run off the Qt
  main thread — a 20s blocking boto3 call there would freeze the whole window.
- [`gui/backend/sqs_sensor.py`](gui/backend/sqs_sensor.py) — `SqsSensor(QObject)`,
  registered under the QML name `PseudoSensor` (keeping the original name is what let
  the QML stay unedited). Same property/signal/slot surface as the original
  `PseudoSensor`, but `on_reading_received(dict)` — connected to the worker's signal —
  replaces the original's `QTimer`-driven random generation as the update path.
- [`gui/backend/telemetry_store.py`](gui/backend/telemetry_store.py) — trimmed down
  from the original (QML only ever binds its `errorText` for an error banner); now
  surfaces `SqsWorker.errorOccurred` (e.g. AWS credential/network failures) instead of
  generating its own readings.
- [`gui/backend/telemetry_row_model.py`](gui/backend/telemetry_row_model.py) — copied
  unchanged; a generic `QAbstractListModel` with no assumptions about where rows come
  from.
- [`gui/backend/__init__.py`](gui/backend/__init__.py) — `register()` creates the
  singletons, creates the worker + its `QThread`, wires
  `worker.readingReceived → sensor.on_reading_received` and
  `worker.errorOccurred → store.setErrorText` (both cross-thread queued connections,
  handled automatically by Qt), and starts the thread. `shutdown()` stops the worker
  and joins the thread on app exit (connected to `QApplication.aboutToQuit`).
- [`gui/main.py`](gui/main.py) — entry point, otherwise identical to the reference
  project's `main.py`.

### Two design decisions (both by explicit choice, not default)

1. **Replaces `sqs_client.py` as the consumer** (see the note in Step 4) — running
   both against the same queue would split messages between them, so only one should
   be active at a time; the GUI is the intended one for normal use.
2. **Button semantics changed for live/async data.** The original's "Snapshot" and
   "Read last 10" buttons synchronously *generated* a value on click; real SQS data
   arrives on its own schedule, not on demand. `generate_values()` (Snapshot,
   `App.qml`'s `snapshotButton`) is now a no-op — the readout already live-updates on
   every arrival, so there's nothing to manufacture. `generate_values(true)` ("Read
   last 10", `readButton`) now means "start accumulating the next 10 messages as they
   arrive" — event-paced instead of the original's `QTimer`-paced synthetic batch;
   `on_reading_received` appends to the stats batch whenever a collection is in
   progress, same downstream min/max/avg/chart logic as before.

### Environment

A dedicated venv, created with `--system-site-packages` so it reuses the Pi's
already-installed system PyQt6 rather than pip-installing a second copy (a pip-
installed `PyQt6-Qt6` wheel bundles its own private Qt6 runtime, which risks an ABI
mismatch if mixed with apt's system Qt6 build in the same process):
```bash
python3 -m venv --system-site-packages gui/venv
sudo apt install python3-pyqt6 python3-pyqt6.qtquick python3-pyqt6.qtqml \
                  python3-pyqt6.qtcharts qt6-wayland
./gui/venv/bin/pip install -r gui/requirements.txt   # boto3 only
```
`qt6-wayland` specifically was missing initially — only the Qt5 Wayland plugin
(`qtwayland5`) was preinstalled, which doesn't work with a Qt6 app; without it, `main.py`
fails with `Could not find the Qt platform plugin "wayland"`. `python3-pyqt6.qtcharts`
was also missing initially (`Screen01.ui.qml` uses `QtCharts.ChartView`) — installed
from apt rather than pip, for the same ABI-matching reason as above.

Run with:
```bash
./gui/venv/bin/python3 gui/main.py
```
Needs a real display — either run directly from the Pi's own console/desktop session,
or (e.g. over SSH) target the existing desktop session explicitly:
```bash
XDG_RUNTIME_DIR=/run/user/1000 WAYLAND_DISPLAY=wayland-0 ./gui/venv/bin/python3 gui/main.py
```

### Verification

- **Backend logic, standalone** (`QT_QPA_PLATFORM=offscreen`, no display needed): fed
  `SqsSensor.on_reading_received()` fake reading dicts directly and asserted
  `snapHumidity`/`snapTemperature`/`rows.rowCount()` update correctly for a single
  reading; ran a 10-reading batch through `generate_values(True)` and asserted
  `statReady`, `statProgress`, `minHumidity`/`maxHumidity`/`avgHumidity`, and
  `stat_rows.rowCount()` all correct; confirmed `generate_values()` (Snapshot) is a
  no-op; confirmed threshold-exceeded flags react to `thresholdHum` changes.
- **Live, end-to-end, on the Pi's actual attached display**: launched `gui/main.py`
  against the running `labwc` Wayland session (confirmed via `WAYLAND_DISPLAY=wayland-0`,
  `XDG_RUNTIME_DIR=/run/user/1000`), ran `sensor_server.py` continuously, and confirmed
  by inspection that `raspi4b-telemetry-queue`'s `ApproximateNumberOfMessages` returned
  to 0 after each run (the worker thread was draining it). A temporary debug trace in
  `on_reading_received` confirmed the cross-thread signal delivers real data
  (humidity/temperature/ts) to the main-thread sensor object correctly. Visually
  confirmed on the physical monitor that the readout labels update live as new
  messages arrive.

## Running the system

Quick reference for launching the pipeline manually (all commands run from
`connect_device_package` on the Pi). This assumes Steps 1–4 are already done
once: AWS CLI configured (`aws sts get-caller-identity` succeeds), certs present
under `cert/`, the IoT policy active, and the SQS queue + IoT Rule + IAM role created.

### 1. Start the data provider (publisher)

```bash
./venv/bin/python3 sensor_server.py --interval 5
```
Generates a pseudo-sensor reading every 5s (`--interval` adjustable) and publishes it
over MQTT to AWS IoT Core, which the IoT Rule routes into `raspi4b-telemetry-queue`.
Runs until `Ctrl+C`. To log to a file instead of the terminal, redirect both stdout
and stderr (`logging` writes to stderr by default):
```bash
./venv/bin/python3 sensor_server.py --interval 5 > publisher.log 2>&1 &
```

### 2. Start a consumer — pick ONE

Both options drain the same queue; running both at once splits messages between them
rather than both seeing everything (see the note in Step 4). Pick whichever fits what
you're doing right now.

**Option A — `sqs_client.py`** (console, headless, no display needed):
```bash
./venv/bin/python3 sqs_client.py
```
Logs each reading to the terminal as it arrives. Good for quick checks, running over
SSH, or when nothing needs to be watched visually. `Ctrl+C` to stop.

**Option B — `gui/` dashboard** (PyQt6/QML, needs a real display):
```bash
./gui/venv/bin/python3 gui/main.py
```
Run this directly from the Pi's own console/desktop session. If launching remotely
(e.g. over SSH) against the Pi's existing desktop instead of a session of your own,
target it explicitly:
```bash
XDG_RUNTIME_DIR=/run/user/1000 WAYLAND_DISPLAY=wayland-0 ./gui/venv/bin/python3 gui/main.py
```
(`wayland-0` matches the currently running `labwc` session — check `ls /run/user/1000/`
if it's ever different.) Close the window, or `Ctrl+C` the process, to stop; the SQS
worker thread is joined cleanly via `QApplication.aboutToQuit` (see
`gui/backend/__init__.py`'s `shutdown()`).

### Stopping everything

`Ctrl+C` each foreground process (publisher, then whichever consumer). For anything
started in the background with `&`, find and stop it with:
```bash
pgrep -af "sensor_server.py|sqs_client.py|gui/main.py"
kill <pid>
```

## Step 5 — Ops

Not yet implemented. Planned: wrap `sensor_server.py` in a systemd unit so it starts on
boot and restarts on failure, following the dependency-check pattern already used in
`start.sh`.
