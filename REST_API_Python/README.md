# A1580 REST API Python Examples

Python examples for integrating with the A1580 device using REST API and WebSocket.

## Files

### Main Files

- **[example_rest_api.py](example_rest_api.py)** - Complete examples demonstrating REST API and WebSocket usage
  - Configuration and device control via REST API
  - Real-time data acquisition via WebSocket
  - Data analysis and file saving examples

- **[ascan_websocket.py](ascan_websocket.py)** - **Standalone WebSocket client module**
  - Copy this file directly into your project
  - Self-contained with full documentation
  - No dependencies except `websocket-client` library

- **[requirements.txt](requirements.txt)** - Python package dependencies

- **[REST_API.md](../REST_API.md)** - Complete REST API documentation

## Quick Start

### 1. Install Dependencies

```bash
pip install -r requirements.txt
```

### 2. Configure Device Connection

Edit the configuration section in `example_rest_api.py`:

```python
DEVICE_IP = "192.168.200.18"    # Your device IP
REST_PORT = 80                   # REST API port (default: 80)
WEBSOCKET_PORT = 80            # WebSocket port (default: 80)
```

### 3. Run Examples

```bash
python example_rest_api.py
```

## Using the WebSocket Client in Your Project

The `ascan_websocket.py` module is designed to be copied directly into your project:

### Basic Usage

```python
from ascan_websocket import AScanWebSocketClient

# Create client (match device ascan_length!)
client = AScanWebSocketClient(
    url="ws://192.168.200.18:80",
    ascan_length=2048
)

# Define callback for data processing
def on_data(packet):
    samples = packet['data']  # List of Int16 values
    print(f"Received {len(samples)} samples")
    print(f"Peak: {max(samples)}")

# Connect and receive data
client.on_data(on_data)
client.connect()

# ... process data ...

client.disconnect()
```

## Key Concepts

### REST API
- **GET**: Read parameter values from device
- **POST**: Set parameter values on device
- Used for configuration and control

Use `get_parameter()` to read device information and acquisition settings:

```python
serial_number = get_parameter("serial_number")
firmware_version = get_parameter("firmware_version")
protocol_version = get_parameter("protocol_version")
sampling_freq = get_parameter("sampling_freq")
plates = get_parameter("hardware_info")
```

Scalar parameters return their values. `hardware_info` returns a dictionary with
`sys`, `con`, `ana`, and `pwr` (power supply) revisions; an unknown revision is `None`.
Failed requests return `None`. Use `set_parameter(name, value)` to change writable
parameters. See [the REST reference](../REST_API.md) for response formats and errors.

This configuration example sets `zonder_load`, the nominal pulser output load at
the shared OUT(COMB) transmit/receive connector, to its default `1000` Ohm. The
available settings are `50`, `100`, `200`, and `1000` Ohm. The load remains on the
pulser output in SPLIT and COMBINED modes; it is separate from split receiver
input impedance. It can affect excitation, probe ringing, and the combined-mode
received response, depending on the probe, cable, and hardware. The `1000` setting
releases the optional load relays; it is not an open circuit. Physical switching
requires fitted output-load relays. This setting is available from firmware 1.23.
Readback shows the requested setting, not a measured impedance or physical relay
feedback. Switching may produce a relay click. `100` Ohm is for testing only, not
production, and should be applied only by operators who understand its consequences.

### WebSocket
- **Real-time streaming**: Continuous A-scan data packets
- **Binary protocol**: Header (28 bytes) + Int16 sample data
- **CRITICAL**: `ascan_length` must match device configuration!

### Raw socket alternative

Instead of WebSocket, you can also connect to the device's raw TCP socket (port 2758) to receive the same binary data stream. This may be useful for low-level integration or if WebSocket support is not available in your environment.
See [common_functions.py](../SCPI_Python/common_functions.py) for example code to connect to the raw socket and parse data packets.

**Use one data receiver at a time.** WebSocket and raw TCP port 2758 share one device stream; a new connection disconnects the previous receiver. Close all A1580 browser tabs and other stream clients before using raw TCP. A browser can reconnect and take the stream back. See [connection-switching scenarios](../README.md#data-stream-access).

### Typical Workflow

1. Configure device via REST API
   ```python
   set_parameter("sampling_freq", 100)
   set_parameter("ascan_length", 2048)
   ```

2. Start acquisition
   ```python
   set_parameter("start_auto_ascan", 1)
   ```

3. Connect WebSocket and receive data
   ```python
   ascan_length = int(get_parameter("ascan_length"))
   client = AScanWebSocketClient(url=WEBSOCKET_URL, ascan_length=ascan_length)
   client.connect()
   ```

4. Process data in callback
   ```python
   def process_data(packet):
       # Your analysis code here
       pass
   ```

5. Cleanup
   ```python
   client.disconnect()
   set_parameter("stop_auto_ascan", 1)
   ```

Acquisition commands are actions: start with `set_parameter("start_auto_ascan", 1)`
and stop with `set_parameter("stop_auto_ascan", 1)`. Writing zero to
`start_auto_ascan` still starts acquisition. The full example stops a stale run
before connecting and always attempts stop/disconnect during cleanup. Waveform
capture has a ten-second deadline when insufficient data arrives.

## ADC calibration example

**Availability:** Split and combined gain fields and automatic persistence by
individual setters are available from firmware **1.25**.

calibration.py demonstrates the per-device saved calibration object and the
persistent setters. The `defaults` action performs a read-only export. The scripts
write only when you select `set` or `import` explicitly.
The calibration CLI scripts require Python 3.7 or newer.
For direct REST requests, the full `/api/v1/calibration` import accepts POST and
PUT in firmware builds with the method update; GET exports saved defaults.
Earlier builds may accept PUT only. See [the REST reference](../REST_API.md).

The `>` and `cp` commands below use Bash (including Git Bash or WSL). Imported
JSON files must be UTF-8; Windows PowerShell 5.1 `>` redirection writes UTF-16.

**Calibration warning:** Calibration values supplied with each device are specific to that instrument.
Incorrect values reduce measurement accuracy. Before changing calibration, export
and keep the saved JSON from this same device. Use only measured or authorized
values for this device; do not import examples or another device's values.
Each setter saves and applies the selected value. Use `gain_fix_split` or
`gain_fix_combined` to target a specific mode. DIAGNOSTIC mode uses the SPLIT
correction; updating an inactive-mode correction takes effect when that mode is selected. A full import replaces all saved defaults and applies them
immediately. The saved calibration remains after restart and normal firmware
updates. If saving fails before commit, the old saved and active values remain.
There is no automatic factory calibration restore; use the backup made for this
instrument if you need to restore its previous values.
Calibration JSON uses integer `schema_version` 1 with separate split and combined
gain fields. The legacy version 1 object with a single `gain_fix` field remains
accepted and initializes both mode-specific corrections; exports use the four-field shape.

~~~bash
cd REST_API_Python
python calibration.py --host 192.168.200.18 defaults > calibration-backup.json
python calibration.py --host 192.168.200.18 get adc_zero
python calibration.py --host 192.168.200.18 set adc_zero 120
python calibration.py --host 192.168.200.18 set gain_fix_split 1.5
python calibration.py --host 192.168.200.18 set gain_fix_combined 2.0
python calibration.py --host 192.168.200.18 get gain_fix_split
cp calibration-backup.json ../calibration-working.json
# Edit the copy with this instrument's calibrated values.
python calibration.py --host 192.168.200.18 import ../calibration-working.json
# Roll back by importing the saved JSON.
python calibration.py --host 192.168.200.18 import calibration-backup.json
cd ../SCPI_Python
python calibration.py --host 192.168.200.18 defaults > calibration-backup.json
python calibration.py --host 192.168.200.18 get gain_fix_split
python calibration.py --host 192.168.200.18 set adc_zero 120
python calibration.py --host 192.168.200.18 set gain_fix_split 1.5
python calibration.py --host 192.168.200.18 set gain_fix_combined 2.0
cp calibration-backup.json ../calibration-working.json
# Edit the copy with this instrument's calibrated values.
python calibration.py --host 192.168.200.18 import ../calibration-working.json
~~~

The REST example uses Python's standard library. The SCPI example connects to
the command port (default 5025), forms block lengths from UTF-8 byte counts,
reassembles fragmented block responses, and reads SYST:ERR? after writes.
Values `120` and `1.5` in the commands are syntax examples only. The checked-in
`calibration.json` documents the format; do not import it as device calibration.
Both tools use a 60-second command timeout. `defaults` reads the saved object;
`get` reads one selected value; `set` saves and applies one value. Editing the
exported full JSON and running `import` replaces the saved defaults and applies all
three values immediately. Import the backup file to restore the previous calibration.
Saved calibration remains after a
power cycle and a normal firmware update. If import
times out, read `defaults` before retrying because the write may already have
completed.

## Examples Included

The `example_rest_api.py` file contains complete working examples:

1. **System Information** - Reading device details
2. **Acquisition Settings** - Reading current configuration
3. **Setting Parameters** - Changing device settings
4. **TVG Configuration** - Time Variable Gain setup
5. **Triggering Configuration** - Trigger mode and timing
6. **Pulser Configuration** - Pulse parameters
7. **Error Handling** - Handling invalid values
8. **Data Acquisition Control** - Starting/stopping acquisition
9. **WebSocket Data Streaming** - Three complete examples:
   - Basic data reception
   - Real-time data analysis (peak detection, RMS, TOF)
   - Saving data to CSV file

## Troubleshooting

### REST API Issues
- **Connection refused**: Check `DEVICE_IP` and `REST_PORT`
- **Parameter not found**: Verify parameter name spelling
- **Value rejected**: Check valid range in REST_API.md
- **Timeout**: Device may be offline

### WebSocket Issues
- **No connection**: Check `WEBSOCKET_PORT`, verify device WebSocket is running
- **No data received**: Device not streaming (call `start_auto_ascan`)
- **Parse errors**: `ascan_length` mismatch - read from device first!

## Requirements

- Python 3.6 or higher
- `requests` library for REST API
- `websocket-client` library for WebSocket
- Network access to A1580 device

## Documentation

- [REST_API.md](../REST_API.md) - Complete REST API reference
- [SCPI_COMMANDS.md](../SCPI_COMMANDS.md) - SCPI command reference
- [example_rest_api.py](example_rest_api.py) - Inline documentation and examples

## License

MIT - Free to use and modify for your integration needs.
