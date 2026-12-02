#!/usr/bin/env python3
"""Read or explicitly update A1580 saved calibration values."""
import argparse
import json
import math
from pathlib import Path
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen

MAX_BYTES = 1024


def request(base, path, method="GET", body=None, timeout=60):
    headers = {"Accept": "application/json"}
    if body is not None:
        headers["Content-Type"] = "application/json"
    req = Request(base + path, data=body, headers=headers, method=method)
    try:
        with urlopen(req, timeout=timeout) as response:
            return response.status, response.read()
    except HTTPError as error:
        detail = error.read().decode("utf-8", "replace")
        raise RuntimeError(f"HTTP {error.code}: {detail}") from error
    except TimeoutError as error:
        raise RuntimeError("REST request timed out; calibration write outcome is unknown. Read defaults before retrying.") from error
    except URLError as error:
        raise RuntimeError(f"REST request failed: {error.reason}") from error


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--host", default="192.168.200.18")
    parser.add_argument("--port", type=int, default=80)
    parser.add_argument("--timeout", type=float, default=60)
    sub = parser.add_subparsers(dest="action", required=True)
    sub.add_parser("defaults", help="read saved defaults (read-only)")
    runtime = sub.add_parser("get", help="read one selected calibration value")
    runtime.add_argument("parameter", choices=("adc_zero", "gain_fix_split", "gain_fix_combined"))
    setter = sub.add_parser("set", help="save and apply one calibration value")
    setter.add_argument("parameter", choices=("adc_zero", "gain_fix_split", "gain_fix_combined"))
    setter.add_argument("value", type=float)
    importer = sub.add_parser("import", help="save and immediately apply a JSON file")
    importer.add_argument("file", type=Path)
    args = parser.parse_args()
    base = f"http://{args.host}:{args.port}/api/v1"

    if args.action == "defaults":
        status, payload = request(base, "/calibration", timeout=args.timeout)
        if status != 200:
            raise RuntimeError(f"Unexpected HTTP status {status}")
        document = json.loads(payload.decode("utf-8"))
        print(json.dumps(document, indent=2, ensure_ascii=False))
    elif args.action == "get":
        _, payload = request(base, "/" + args.parameter, timeout=args.timeout)
        print(payload.decode("utf-8"))
    elif args.action == "set":
        if not math.isfinite(args.value):
            raise ValueError("Value must be finite")
        if args.parameter == "adc_zero":
            if not args.value.is_integer() or not -1000 <= args.value <= 1000:
                raise ValueError("adc_zero must be an integer from -1000 to 1000")
            value = int(args.value)
        else:
            if not -10 <= args.value <= 10:
                raise ValueError("gain correction must be from -10 to 10 dB")
            value = args.value
        body = json.dumps({"value": value}, separators=(",", ":")).encode("utf-8")
        _, payload = request(base, "/" + args.parameter, "POST", body, args.timeout)
        print(payload.decode("utf-8"))
        print("Calibration value saved and applied.")
    else:
        payload = args.file.read_bytes()
        if len(payload) > MAX_BYTES:
            raise ValueError(f"Calibration JSON exceeds {MAX_BYTES} bytes")
        json.loads(payload.decode("utf-8"))
        _, response = request(base, "/calibration", "POST", payload, args.timeout)
        print(response.decode("utf-8"))
        print("Saved defaults were replaced and applied immediately.")


if __name__ == "__main__":
    try:
        main()
    except (OSError, UnicodeError, json.JSONDecodeError, RuntimeError, ValueError) as error:
        raise SystemExit(str(error))
