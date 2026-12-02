#!/usr/bin/env python3
"""Read or explicitly update A1580 saved calibration over the SCPI socket."""
import argparse
import json
import math
import socket
from pathlib import Path

MAX_BYTES = 1024


class SCPI:
    def __init__(self, host, port, timeout):
        self.sock = socket.create_connection((host, port), timeout=timeout)
        self.sock.settimeout(timeout)
        self.buffer = bytearray()

    def close(self):
        self.sock.close()

    def send(self, payload):
        self.sock.sendall(payload)

    def line(self):
        while b"\n" not in self.buffer:
            chunk = self.sock.recv(4096)
            if not chunk:
                raise ConnectionError("SCPI connection closed before line response")
            self.buffer.extend(chunk)
        end = self.buffer.index(b"\n") + 1
        value = bytes(self.buffer[:end])
        del self.buffer[:end]
        return value.rstrip(b"\r\n").decode("ascii")

    def exact(self, count):
        while len(self.buffer) < count:
            chunk = self.sock.recv(max(4096, count - len(self.buffer)))
            if not chunk:
                raise ConnectionError("SCPI connection closed inside data block")
            self.buffer.extend(chunk)
        value = bytes(self.buffer[:count])
        del self.buffer[:count]
        return value

    def block(self, command):
        self.send((command + "\r\n").encode("ascii"))
        if self.exact(1) != b"#":
            raise ValueError("SCPI response does not start with an IEEE block")
        digits = self.exact(1)
        if digits < b"1" or digits > b"9":
            raise ValueError("Indefinite or invalid IEEE block length")
        count_digits = int(digits)
        count_text = self.exact(count_digits).decode("ascii")
        if not count_text.isdigit():
            raise ValueError("Invalid IEEE block byte count")
        count = int(count_text)
        if count > MAX_BYTES:
            raise ValueError(f"SCPI block exceeds {MAX_BYTES} bytes")
        payload = self.exact(count)
        terminator = self.line()
        if terminator:
            raise ValueError(f"Unexpected data after SCPI block: {terminator!r}")
        return payload

    def query(self, command):
        self.send((command + "\r\n").encode("ascii"))
        return self.line()

    def write(self, command):
        self.send((command + "\r\n").encode("ascii"))
        self.check_error()

    def write_block(self, command, payload):
        if len(payload) > MAX_BYTES:
            raise ValueError(f"Calibration JSON exceeds {MAX_BYTES} bytes")
        length = str(len(payload)).encode("ascii")
        prefix = b"#" + str(len(length)).encode("ascii") + length
        self.send(command.encode("ascii") + b" " + prefix + payload + b"\r\n")
        self.check_error()

    def check_error(self):
        try:
            result = self.query("SYST:ERR?")
        except socket.timeout as error:
            raise RuntimeError("SCPI write result is unknown; query CAL:DATA? before retrying.") from error
        try:
            code_text, message = result.split(",", 1)
            code = int(code_text.strip())
        except (ValueError, TypeError) as error:
            raise RuntimeError(f"Cannot parse SYST:ERR? response: {result!r}") from error
        if code != 0:
            raise RuntimeError(f"SCPI error {code}: {message.strip()}")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--host", default="192.168.200.18")
    parser.add_argument("--port", type=int, default=5025)
    parser.add_argument("--timeout", type=float, default=60.0)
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
    instrument = SCPI(args.host, args.port, args.timeout)
    try:
        if args.action == "defaults":
            payload = instrument.block("CAL:DATA?")
            document = json.loads(payload.decode("utf-8"))
            print(json.dumps(document, indent=2, ensure_ascii=False))
        elif args.action == "get":
            commands = {
                "adc_zero": "CAL:ADC:ZERO?",
                "gain_fix_split": "CAL:GAIN:FIX:SPL?",
                "gain_fix_combined": "CAL:GAIN:FIX:COMB?",
            }
            command = commands[args.parameter]
            print(instrument.query(command))
        elif args.action == "set":
            if not math.isfinite(args.value):
                raise ValueError("Value must be finite")
            if args.parameter == "adc_zero":
                if not args.value.is_integer() or not -1000 <= args.value <= 1000:
                    raise ValueError("adc_zero must be an integer from -1000 to 1000")
                command = f"CAL:ADC:ZERO {int(args.value)}"
            else:
                if not -10 <= args.value <= 10:
                    raise ValueError("gain correction must be from -10 to 10 dB")
                commands = {
                    "gain_fix_split": "CAL:GAIN:FIX:SPL",
                    "gain_fix_combined": "CAL:GAIN:FIX:COMB",
                }
                command = f"{commands[args.parameter]} {args.value}"
            instrument.write(command)
            print("Calibration value saved and applied.")
        else:
            payload = args.file.read_bytes()
            if len(payload) > MAX_BYTES:
                raise ValueError(f"Calibration JSON exceeds {MAX_BYTES} bytes")
            json.loads(payload.decode("utf-8"))
            instrument.write_block("CAL:DATA", payload)
            print("Saved defaults were replaced and applied immediately.")
    finally:
        instrument.close()


if __name__ == "__main__":
    try:
        main()
    except (OSError, UnicodeError, json.JSONDecodeError, RuntimeError, ValueError) as error:
        raise SystemExit(str(error))
