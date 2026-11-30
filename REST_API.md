# A1580 REST API Documentation

## Overview

The A1580 firmware provides a JSON-based REST API for device configuration and control. The API runs on a configurable TCP port (default: 80) and provides access to device parameters through simple HTTP requests.

**Runtime parameters base URL:** `http://<device-ip>:<rest_port>/api/v1/`
**Configuration objects base URL:** `http://<device-ip>:<rest_port>/config/`

## Request/Response Format

### Successful GET Response
```json
{
  "status": "success",
  "data": {
    "<parameter>": "<value>"
  }
}
```

### Successful POST/PUT Request
**Request body:**
```json
{
  "value": "<string|number>"
}
```
This format applies to `/api/v1/*` endpoints. `/config/*` endpoints use object payloads defined in the Configuration API section below.

**Response:**
```json
{
  "status": "success",
  "data": {
    "<parameter>": "<value>"
  }
}
```

### Error Response
```json
{
  "status": "error",
  "message": "<human-readable error message>",
  "details": {
    "code": -1,
    "field": "<parameter_name>",
    "expected": "<expected_value_or_range>",
    "received": "<actual_value_received>"
  }
}
```

## Error Codes

The API provides granular error reporting with the following error codes:

| Code | Name | Description | Example |
|------|------|-------------|---------|
| `0` | `REST_ERR_SUCCESS` | Operation successful | N/A (no error) |
| `-1` | `REST_ERR_INVALID_VALUE` | Value not in allowed list | Setting tvg_mode to "INVALID" when only "OFF", "LINEAR", "ARBITRARY" are valid |
| `-2` | `REST_ERR_OUT_OF_RANGE` | Numeric value outside valid range | Setting sampling_freq to 500000000 when max is 100000000 |
| `-3` | `REST_ERR_MISSING_FIELD` | Required field missing from request | POST request without "value" field in JSON body |
| `-4` | `REST_ERR_NOT_FOUND` | Parameter does not exist | Accessing non-existent parameter |
| `-5` | `REST_ERR_READ_ONLY` | Attempt to modify read-only parameter | Trying to set firmware_version |
| `-6` | `REST_ERR_PROTOCOL_FAILED` | Internal protocol error | Communication failure with device subsystem |

## HTTP Methods

| Method | Purpose | Body Required |
|--------|---------|---------------|
| `GET` | Read parameter value | No |
| `POST` | Set parameter value | Yes (JSON with "value" field) |
| `PUT` | Set parameter value (alias for POST) | Yes (JSON with "value" field) |
| `OPTIONS` | CORS preflight | No |

POST and PUT are equivalent for writable `/api/v1/<parameter>` endpoints,
including `adc_zero` and `gain_fix`. The full calibration import also accepts
POST and PUT; GET exports saved defaults. Read-only and `/config/` endpoints
have their own method restrictions.

## User Data Endpoint

**Firmware availability:** GET and POST /config/user-data from firmware 1.15; the documented 256 KiB payload limit is available from firmware 1.16.

The firmware provides a separate endpoint for storing an opaque user-defined payload:

- `GET /config/user-data` returns the stored payload as `application/octet-stream`.
- `POST /config/user-data` replaces the stored payload.
- If no payload has been stored, `GET` returns `200 OK` with an empty body.
- Empty `POST` bodies are rejected.
- The maximum payload size is 256 KiB (`262144` bytes).

### GET User Data

```bash
curl -X GET "http://192.168.200.18/config/user-data" --output user-data.bin
```

```powershell
Invoke-WebRequest -Method Get -Uri "http://192.168.200.18/config/user-data" -OutFile "user-data.bin"
```

### POST User Data

```bash
curl -X POST \
  -H "Content-Type: application/octet-stream" \
  --data-binary @user-data.bin \
  "http://192.168.200.18/config/user-data"
```

```powershell
$bytes = [System.IO.File]::ReadAllBytes("user-data.bin")
Invoke-RestMethod -Method Post -Uri "http://192.168.200.18/config/user-data" -ContentType "application/octet-stream" -Body $bytes
```

**Response (200 OK):**
```json
{
  "status": "success"
}
```

## Hardware plate revisions (read-only)

**Firmware availability:** From firmware 1.20; the pwr response field is available from firmware 1.21 (previously pep_tr).

`GET /api/v1/hardware_info` returns all four provisioned plate revisions in one
JSON document. In the complete Python example, call `get_parameter("hardware_info")`
to obtain the `data.plates` dictionary alongside the scalar getters.

```bash
curl --fail-with-body "http://192.168.200.18/api/v1/hardware_info"
```

```powershell
Invoke-RestMethod -Uri "http://192.168.200.18/api/v1/hardware_info"
```

```json
{"status":"success","data":{"plates":{"sys":"1.0","con":"1.0","ana":"1.0","pwr":"1.0"}}}
```

The keys `sys`, `con`, `ana`, and `pwr` are always present. The `pwr` field
reports the power supply plate revision. A missing,
malformed, duplicate, or oversized entry is `null` for that plate. Versions are
strings, preserving major/minor components (for example `"1.10"`). These are the
revisions supplied with the device, not live detection of fitted hardware. The
provisioned revisions are cached at startup. Restart the instrument after changing
them.

If the file cannot be read at startup, HTTP 503 returns:

```json
{"status":"error","message":"hardware information unavailable"}
```

POST, PUT, and DELETE return HTTP 405; this endpoint has no setter. An empty
readable file returns success with all four revisions `null`. The SCPI query
`SYST:HARD:INFO?` carries the same document in a definite-length block.

## Available Parameters

The API provides access to the following parameter categories:

### System Information (Read-Only)
- `system.hostname` — Device hostname
- `system.version` — System version
- `device_type` — Device type identifier
- `serial_number` — Device serial number
- `protocol_version` — Protocol version
- `firmware_version` — Firmware version

### Network Configuration
- `ip_address` — Ethernet IP address
- `ap_address` — Wi-Fi AP IP address
- `ap_type` — Wi-Fi AP band, `2G` or `5G`
- `ssid_2g` — SSID for the 2.4 GHz AP
- `pass_2g` — Password for the 2.4 GHz AP
- `ssid_5g` — SSID for the 5 GHz AP
- `pass_5g` — Password for the 5 GHz AP

### Acquisition Settings
- `sampling_freq` — Sampling frequency in MHz (see list of available freqs in SCPI)
- `ascan_length` — A-scan length in samples
- `accumulations` — Number of accumulations, 0-8 (power of 2)
- `current_mode` — Current operating mode (Master/Slave)
- `ping_pong` — Ping-pong mode setting (set to 0 to disable)

### Time Variable Gain (TVG) Control
- `tvg_mode` — TVG mode: "OFF", "LINEAR", "ARBITRARY"
- `tvg_bypass` — Bypass gain in dB (when TVG is OFF)
- `tvg_linear` — Linear TVG parameters
- `tvg_arbitrary` — Arbitrary TVG curve data

### Triggering
- `triggering_mode` — Trigger source mode, INTERNAL/CTP/TTL/SENSOR
- `triggering_interval` — Internal trigger interval, us
- `trigger_delay` — Trigger delay in samples before acquisition
- `constant_delay` — Constant delay value for averaging
- `random_delay` — Random delay range for averaging

### Pulser/Receiver (Zonder) Control
- `zonder_frequency` — Pulse frequency, kHz
- `zonder_periods` — Number of pulse periods, from 0.5 to 8
- `zonder_amplitude` — Pulse amplitude, V
- `zonder_enable` — Enable/disable pulser, ON/OFF
- `zonder_reverse_polarity` — Reverse polarity setting, ON/OFF
- `zonder_mode` — Pulser operating mode, COMBINED/SPLIT
- `zonder_damp_enable` — Enable damping, ON/OFF
- `high_pass_filter` — High-pass filter setting
- `split_preamp` — Split preamplifier gain (+20 dB), ON/OFF
- `combined_preamp` — Combined preamplifier gain (+20 dB), ON/OFF
- `impedance` — Split input impedance setting, HIGH/200/1000
- `zonder_load` — Nominal pulser output load at the shared OUT(COMB) transmit/receive connector, in Ohms: 50, 100, 200, or 1000 (default 1000). It loads the pulser output in both SPLIT and COMBINED modes and is separate from split receiver input impedance. It can affect excitation, probe ringing, and the combined-mode received response, depending on the probe, cable, and hardware. The 1000 setting releases the optional load relays; it is not an open circuit. Physical switching requires fitted output-load relays. Readback reports the requested setting, not a measured impedance or physical relay feedback. Switching may produce a relay click.

**Firmware availability:** `zonder_load` is available from firmware 1.23.

**Warning:** `zonder_load` value `100` Ohm is for testing only and is not for production use. Apply it only if you understand its consequences.

- `clean_memory` — Clear device memory (write-only)
- `start_auto_ascan` — Start automatic A-scan acquisition (write-only)
- `stop_auto_ascan` — Stop automatic A-scan acquisition (write-only)

## ADC calibration

**Availability:** From firmware 1.24.

Each device has its own calibration. At startup, the instrument loads its saved
calibration. Individual setters change active runtime values only. A full JSON
import replaces both saved defaults and applies both values immediately.

| Method | Path | Effect |
|---|---|---|
| `GET` | `/api/v1/adc_zero` | Read active runtime offset. |
| `POST` / `PUT` | `/api/v1/adc_zero` | Set runtime offset; integer -1000..1000 ADC counts. |
| `GET` | `/api/v1/gain_fix` | Read active runtime correction. |
| `POST` / `PUT` | `/api/v1/gain_fix` | Set runtime correction; finite -10..10 dB. |
| `GET` | `/api/v1/calibration` | Export saved defaults as raw JSON. |
| `POST` / `PUT` | `/api/v1/calibration` | Replace both saved defaults and both active values. |

Runtime setters use the usual `{"value":number}` request and wrapped response.
The calibration endpoint accepts and returns raw JSON without a `status`/`data`
envelope. Its schema requires exactly these fields:

```json
{"schema_version":1,"gain_fix":0.0,"adc_zero":0}
```

`schema_version` must be integer 1. `gain_fix` must be finite and within
-10..10 dB; `adc_zero` must be an integer within -1000..1000 ADC counts. Missing,
duplicate, unknown, or incorrectly typed fields are invalid. The limit is 1024
UTF-8 bytes. Invalid objects return HTTP 400; a storage error returns HTTP 500.
For firmware builds with the method update, POST and PUT are equivalent for a
full import. Use POST as the primary method in new clients. Earlier firmware
builds may require PUT.

**Calibration warning:** Calibration values supplied with each device are specific to that instrument.
Incorrect values reduce measurement accuracy. Before changing calibration, export
and keep the saved JSON from this same device. Use only measured or authorized
values for this device; do not import example values or another device's values.
Individual setters affect active readings until the instrument restarts but do
not change saved defaults. A full JSON import replaces both saved defaults and both
active values immediately. The saved calibration remains after restart and normal
firmware updates.

Set individual runtime values:

```bash
curl --fail-with-body -X POST -H 'Content-Type: application/json' \
  -d '{"value":120}' 'http://192.168.200.18/api/v1/adc_zero'
curl --fail-with-body -X POST -H 'Content-Type: application/json' \
  -d '{"value":1.5}' 'http://192.168.200.18/api/v1/gain_fix'
```

Export saved defaults, or explicitly import a replacement file:

```bash
curl --fail-with-body 'http://192.168.200.18/api/v1/calibration' --output calibration.json
curl --fail-with-body -X POST -H 'Content-Type: application/json' \
  --data-binary @calibration.json 'http://192.168.200.18/api/v1/calibration'
```

Legacy text commands `ADC ZERO` and `TVG ZERO` also affect runtime only. A timeout
leaves an import outcome unknown; read the saved defaults before retrying.

Use [the REST calibration example](REST_API_Python/calibration.py) for export,
runtime changes, and import. Its `defaults` subcommand performs a read-only
export; `set` and `import` explicitly write to the device.

### Calibration workflows

**Temporary tuning.** Use the individual endpoints to change runtime values. The
values `120` and `1.5` below are syntax examples only.
These changes do not update the saved JSON. Read them back from the individual endpoints;
`GET /api/v1/calibration` continues to return the saved defaults. The values revert
to those defaults at the next restart.

```bash
curl --fail-with-body -X POST -H 'Content-Type: application/json' \
  -d '{"value":120}' 'http://192.168.200.18/api/v1/adc_zero'
curl --fail-with-body -X POST -H 'Content-Type: application/json' \
  -d '{"value":1.5}' 'http://192.168.200.18/api/v1/gain_fix'
curl --fail-with-body 'http://192.168.200.18/api/v1/adc_zero'
curl --fail-with-body 'http://192.168.200.18/api/v1/calibration'
```

**Save a new calibration.** Export this instrument's saved values and keep the
backup. Copy it to a working file. Edit one field using the value calibrated for
this instrument, retain the other field and `schema_version`, then import the whole
object. The import saves it as the new per-device default and applies both values
immediately. Restore the backup by importing it if you need to roll back.

```bash
curl --fail-with-body 'http://192.168.200.18/api/v1/calibration' --output calibration-backup.json
cp calibration-backup.json calibration-working.json
# Edit calibration-working.json with this instrument's calibrated values.
curl --fail-with-body -X POST -H 'Content-Type: application/json' \
  --data-binary @calibration-working.json 'http://192.168.200.18/api/v1/calibration'
# Roll back: import the saved backup.
curl --fail-with-body -X POST -H 'Content-Type: application/json' \
  --data-binary @calibration-backup.json 'http://192.168.200.18/api/v1/calibration'
```

| Event | Result |
|---|---|
| Individual setter | Changes runtime only; saved defaults stay unchanged. |
| Restart or power cycle | Loads the last saved calibration. |
| Normal firmware update | Preserves the saved calibration; it loads at the next startup. |
| Full calibration import | Replaces saved defaults and applies both values at once. |

## Examples with curl

### Successful GET Request
```bash
# Get device hostname
curl -X GET "http://192.168.200.18:8080/api/v1/system.hostname"
```

```powershell
Invoke-RestMethod -Method Get -Uri "http://192.168.200.18:8080/api/v1/system.hostname"
```

**Response (200 OK):**
```json
{
  "status": "success",
  "data": {
    "system.hostname": "A1580-device"
  }
}
```

### Successful POST Request
```bash
# Set sampling frequency to 100 MHz
curl -X POST \
  -H "Content-Type: application/json" \
  -d '{"value": "100"}' \
  "http://192.168.200.18:8080/api/v1/sampling_freq"
```

```powershell
Invoke-RestMethod -Method Post -Uri "http://192.168.200.18:8080/api/v1/sampling_freq" -ContentType "application/json" -Body '{"value":100}'
```
or
```powershell
Invoke-RestMethod -Method Post -Uri 'http://192.168.200.18:8080/api/v1/sampling_freq' -ContentType 'application/json' -Body (@{ value = 100 } | ConvertTo-Json)
```


**Response (200 OK):**
```json
{
  "status": "success",
  "data": {
    "sampling_freq": "100"
  }
}
```

### Network Configuration Requests
```bash
# Get the 2.4 GHz AP SSID
curl -X GET "http://192.168.200.18:8080/api/v1/ssid_2g"

# Switch the AP to 5 GHz
curl -X POST \
  -H "Content-Type: application/json" \
  -d '{"value":"5G"}' \
  "http://192.168.200.18:8080/api/v1/ap_type"
```

### Error: Out of Range
```bash
# Try to set sampling frequency to invalid value (too high)
curl -X POST \
  -H "Content-Type: application/json" \
  -d '{"value": "500"}' \
  "http://192.168.200.18:8080/api/v1/tvg_bypass"
```

```powershell
Invoke-RestMethod -Method Post -Uri "http://192.168.200.18:8080/api/v1/tvg_bypass" -ContentType "application/json" -Body '{"value":500}'
```
or
```powershell
Invoke-RestMethod -Method Post -Uri 'http://192.168.200.18:8080/api/v1/tvg_bypass' -ContentType 'application/json' -Body (@{ value = 500 } | ConvertTo-Json)
```

**Response (400 Bad Request):**
```json
{
    "status":"error",
    "message":"Value out of valid range for parameter",
    "details":{
        "code":-2,
        "field":"tvg_bypass",
        "expected":"0 to 80",
        "received":"500"
        }
    }
```

### Error: Invalid Value (Not in List)
```bash
# Try to set TVG mode to invalid value
curl -X POST \
  -H "Content-Type: application/json" \
  -d '{"value": "INVALID"}' \
  "http://192.168.200.18:8080/api/v1/tvg_mode"
```

```powershell
Invoke-RestMethod -Method Post -Uri "http://192.168.200.18:8080/api/v1/tvg_mode" -ContentType "application/json" -Body '{"value":"INVALID"}'
```
or
```powershell
Invoke-RestMethod -Method Post -Uri 'http://192.168.200.18:8080/api/v1/tvg_mode' -ContentType 'application/json' -Body (@{ value = 'INVALID' } | ConvertTo-Json)
```

**Response (400 Bad Request):**
```json
{
  "status": "error",
  "message": "Invalid value for parameter",
  "details": {
    "code": -1,
    "field": "tvg_mode",
    "expected": "ON, BYPASS",
    "received": "INVALID"
  }
}
```

### Error: Missing Field
```bash
# POST request without required "value" field
curl -X POST \
  -H "Content-Type: application/json" \
  -d '{"wrong_field": "12000000"}' \
  "http://192.168.200.18:8080/api/v1/sampling_freq"
```

```powershell
Invoke-RestMethod -Method Post -Uri "http://192.168.200.18:8080/api/v1/sampling_freq" -ContentType "application/json" -Body '{"wrong_field":"12000000"}'
```
or
```powershell
Invoke-RestMethod -Method Post -Uri 'http://192.168.200.18:8080/api/v1/sampling_freq' -ContentType 'application/json' -Body (@{ wrong_field = '12000000' } | ConvertTo-Json)
```

**Response (400 Bad Request):**
```json
{
  "status": "error",
  "message": "Missing or invalid 'value' field in request body",
  "details": {
    "code": -3,
    "field": "value",
    "expected": "JSON object with 'value' field",
    "received": "{\"wrong_field\": \"12000000\"}"
  }
}
```

### Error: Parameter Not Found
Try to access non-existent parameter
```bash
curl -X GET "http://192.168.200.18:8080/api/v1/nonexistent_param"
```
```powershell
Invoke-RestMethod -Method Get -Uri 'http://192.168.200.18:8080/api/v1/nonexistent_param'
```

**Response (400 Bad Request):**
```json
{
  "status": "error",
  "message": "parameter not found"
}
```

### Error: Missing Content-Length
```bash
# POST without Content-Length header (malformed request)
curl -X POST \
  -H "Content-Type: application/json" \
  -H "Transfer-Encoding: chunked" \
  -d '{"value": "12000000"}' \
  "http://192.168.200.18:8080/api/v1/sampling_freq"
```

**Response (400 Bad Request):**
```json
{
  "status": "error",
  "message": "missing Content-Length header"
}
```

## Configuration API (`/config`)

The `/config` namespace provides grouped network configuration objects intended for programmatic read/write access.

**Base URL:** `http://<device-ip>:<rest_port>/config/`

### HTTP Methods

| Method | Endpoint | Purpose | Body Required |
|--------|----------|---------|---------------|
| `GET` | `dev.eth` | Read ethernet configuration | No |
| `POST` | `dev.eth` | Update ethernet configuration | Yes (JSON object) |
| `GET` | `dev.wlan` | Read Wi-Fi AP configuration | No |
| `POST` | `dev.wlan` | Update Wi-Fi AP configuration | Yes (JSON object) |

### Payload Definitions

#### Ethernet Configuration (`dev.eth`)

**Firmware availability:** `dhcp_enabled` is available from firmware 1.17.

Both fields are strings. `ip_address` is required in every POST and specifies
the device's IP address. `dhcp_enabled` controls the Ethernet DHCP server:
`"1"` enables it and `"0"` disables it. The device keeps using `ip_address` in
either mode. Omitting `dhcp_enabled` from a POST preserves its stored value.
GET returns the stored flag, defaulting to `"1"` when it has not been stored.
This setting leaves WLAN DHCP service unchanged.
Changes take effect after the next device restart.

```json
{
  "ip_address": "192.168.200.18",
  "dhcp_enabled": "1"
}
```

#### Wi-Fi AP Configuration (`dev.wlan`)

Firmware availability: regdomain, channel_2g, and channel_5g are available from firmware 1.15.

```json
{
  "ap_address": "192.168.210.1",
  "ap_type": "2G",
  "ap_value": {
    "2G": {
      "ssid": "SSID_2G",
      "pass": "PASSWORD"
    },
    "5G": {
      "ssid": "SSID_5G",
      "pass": "PASSWORD"
    }
  }
}
```

### `/config` Examples

#### GET `dev.eth`
```bash
curl -X GET "http://192.168.200.18:80/config/dev.eth"
```

```powershell
Invoke-RestMethod -Method Get -Uri "http://192.168.200.18:80/config/dev.eth"
```

**Response (200 OK):**
```json
{
  "status": "success",
  "data": {
    "ip_address": "192.168.200.18",
    "dhcp_enabled": "1"
  }
}
```

#### POST `dev.eth`
```bash
curl -X POST \
  -H "Content-Type: application/json" \
  -d '{"ip_address":"192.168.200.18","dhcp_enabled":"1"}' \
  "http://192.168.200.18:80/config/dev.eth"
```

```powershell
Invoke-RestMethod -Method Post -Uri "http://192.168.200.18:80/config/dev.eth" -ContentType "application/json" -Body '{"ip_address":"192.168.200.18","dhcp_enabled":"1"}'
```

**Response (200 OK):**
```json
{
  "status": "success",
  "data": {
    "ip_address": "192.168.200.18",
    "dhcp_enabled": "1"
  }
}
```

#### Disable the Ethernet DHCP server

The request must still include `ip_address`. This example keeps the device IP
unchanged and disables DHCP offers to Ethernet clients.

```bash
curl -X POST \
  -H "Content-Type: application/json" \
  -d '{"ip_address":"192.168.200.18","dhcp_enabled":"0"}' \
  "http://192.168.200.18:80/config/dev.eth"
```

```powershell
Invoke-RestMethod -Method Post -Uri "http://192.168.200.18:80/config/dev.eth" -ContentType "application/json" -Body '{"ip_address":"192.168.200.18","dhcp_enabled":"0"}'
```

**Response (200 OK):**
```json
{
  "status": "success",
  "data": {
    "ip_address": "192.168.200.18",
    "dhcp_enabled": "0"
  }
}
```

#### GET `dev.wlan`
```bash
curl -X GET "http://192.168.200.18:80/config/dev.wlan"
```

```powershell
Invoke-RestMethod -Method Get -Uri "http://192.168.200.18:80/config/dev.wlan"
```

**Response (200 OK):**
```json
{
  "status": "success",
  "data": {
    "ap_address": "192.168.210.1",
    "ap_type": "2G",
    "ap_value": {
      "2G": {
        "ssid": "SSID_2G",
        "pass": "PASSWORD"
      },
      "5G": {
        "ssid": "SSID_5G",
        "pass": "PASSWORD"
      }
    }
  }
}
```

#### POST `dev.wlan`
```bash
curl -X POST \
  -H "Content-Type: application/json" \
  -d '{"ap_address":"192.168.210.1","ap_type":"2G","ap_value":{"2G":{"ssid":"SSID_2G","pass":"PASSWORD"},"5G":{"ssid":"SSID_5G","pass":"PASSWORD"}}}' \
  "http://192.168.200.18:80/config/dev.wlan"
```

```powershell
Invoke-RestMethod -Method Post -Uri "http://192.168.200.18:80/config/dev.wlan" -ContentType "application/json" -Body '{"ap_address":"192.168.210.1","ap_type":"2G","ap_value":{"2G":{"ssid":"SSID_2G","pass":"PASSWORD"},"5G":{"ssid":"SSID_5G","pass":"PASSWORD"}}}'
```

**Response (200 OK):**
```json
{
  "status": "success",
  "data": {
    "ap_address": "192.168.210.1",
    "ap_type": "2G",
    "ap_value": {
      "2G": {
        "ssid": "SSID_2G",
        "pass": "PASSWORD"
      },
      "5G": {
        "ssid": "SSID_5G",
        "pass": "PASSWORD"
      }
    }
  }
}
```

### `/config` Errors

`/config` endpoints return the same error envelope and error code set documented above.

## CORS Support

The API includes CORS headers to allow cross-origin requests from web applications:
- `Access-Control-Allow-Origin: *`
- `Access-Control-Allow-Methods: GET, POST, PUT, OPTIONS`
- `Access-Control-Allow-Headers: Content-Type`

## Implementation Details

- **Per-connection contexts:** Each REST client gets isolated SCPI state and buffers
- **TCP buffering:** Handles HTTP requests split across multiple TCP packets
- **cJSON library:** Uses cJSON for JSON serialization/parsing
- **Parameter validation:** Validates against protocol-defined ranges and allowed values
- **No authentication:** This implementation intentionally does not include authentication or authorization

## Troubleshooting

### 404 Not Found
- Verify REST API port is correct and matches device configuration
- Check that firmware was rebuilt and deployed after adding `rest_port` configuration
- Ensure path starts with `/api/v1/` or `/config/`

### Connection Refused
- Verify device is running and accessible at the specified IP
- Check that REST port matches configuration (default: 80)
- Confirm firewall settings allow incoming connections

### Request Body Not Parsed
- Ensure `Content-Type: application/json` header is present
- Include `Content-Length` header (curl adds this automatically)
- For `/api/v1/*`, verify JSON body contains `"value"` field
- For `/config/*`, verify JSON body matches the endpoint object schema

### Value Rejected
- Check error response `details.expected` field for valid range or list
- Verify value matches expected data type (string vs number)
- Some parameters may be read-only (check `haveSetter` in protocol definition)
