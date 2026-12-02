import json
import socket
import subprocess
import sys
import threading
import unittest
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]


class CalibrationRestHandler(BaseHTTPRequestHandler):
    requests = []

    def do_GET(self):
        self.requests.append(("GET", self.path, None))
        body = b"1.5\n"
        self.send_response(200)
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_POST(self):
        length = int(self.headers["Content-Length"])
        body = self.rfile.read(length)
        self.requests.append(("POST", self.path, json.loads(body)))
        response = b'{"status":"success"}'
        self.send_response(200)
        self.send_header("Content-Length", str(len(response)))
        self.end_headers()
        self.wfile.write(response)

    def log_message(self, *_):
        pass


class CalibrationCliTests(unittest.TestCase):
    def run_rest_cli(self, *args):
        CalibrationRestHandler.requests.clear()
        server = ThreadingHTTPServer(("127.0.0.1", 0), CalibrationRestHandler)
        thread = threading.Thread(target=server.serve_forever, daemon=True)
        thread.start()
        try:
            script = ROOT / "REST_API_Python" / "calibration.py"
            result = subprocess.run(
                [sys.executable, str(script), "--host", "127.0.0.1", "--port", str(server.server_port), *args],
                text=True,
                capture_output=True,
                check=False,
            )
        finally:
            server.shutdown()
            thread.join()
            server.server_close()
        self.assertEqual(result.returncode, 0, result.stderr)
        return result.stdout, CalibrationRestHandler.requests[:]

    def run_scpi_cli(self, *args, expected_commands):
        captured = []
        listener = socket.socket()
        listener.bind(("127.0.0.1", 0))
        listener.listen(1)
        port = listener.getsockname()[1]

        def serve():
            connection, _ = listener.accept()
            with connection:
                stream = connection.makefile("rwb")
                while len(captured) < len(expected_commands):
                    line = stream.readline()
                    if not line:
                        break
                    command = line.rstrip(b"\r\n").decode("ascii")
                    captured.append(command)
                    if command == "SYST:ERR?":
                        stream.write(b'0,"No error"\r\n')
                    elif command.endswith("?"):
                        stream.write(b"1.5\r\n")
                    stream.flush()

        thread = threading.Thread(target=serve, daemon=True)
        thread.start()
        try:
            script = ROOT / "SCPI_Python" / "calibration.py"
            result = subprocess.run(
                [sys.executable, str(script), "--host", "127.0.0.1", "--port", str(port), *args],
                text=True,
                capture_output=True,
                check=False,
            )
        finally:
            listener.close()
            thread.join(timeout=2)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(captured, expected_commands)
        return result.stdout

    def test_rest_cli_maps_mode_specific_setters_and_getters(self):
        output, requests = self.run_rest_cli("set", "gain_fix_split", "1.5")
        self.assertEqual(requests, [("POST", "/api/v1/gain_fix_split", {"value": 1.5})])
        self.assertIn("saved and applied", output)

        _, requests = self.run_rest_cli("set", "gain_fix_combined", "2.0")
        self.assertEqual(requests, [("POST", "/api/v1/gain_fix_combined", {"value": 2.0})])

        _, requests = self.run_rest_cli("get", "gain_fix_split")
        self.assertEqual(requests, [("GET", "/api/v1/gain_fix_split", None)])

        _, requests = self.run_rest_cli("get", "gain_fix_combined")
        self.assertEqual(requests, [("GET", "/api/v1/gain_fix_combined", None)])

    def test_scpi_cli_maps_mode_specific_setters_and_getters(self):
        self.run_scpi_cli(
            "set", "gain_fix_split", "1.5",
            expected_commands=["CAL:GAIN:FIX:SPL 1.5", "SYST:ERR?"],
        )

        output = self.run_scpi_cli(
            "set", "gain_fix_combined", "2.0",
            expected_commands=["CAL:GAIN:FIX:COMB 2.0", "SYST:ERR?"],
        )
        self.assertIn("saved and applied", output)

        self.run_scpi_cli(
            "get", "gain_fix_split",
            expected_commands=["CAL:GAIN:FIX:SPL?"],
        )

        self.run_scpi_cli(
            "get", "gain_fix_combined",
            expected_commands=["CAL:GAIN:FIX:COMB?"],
        )

    def test_active_mode_gain_alias_is_rejected(self):
        cases = (
            (ROOT / "REST_API_Python" / "calibration.py", "--host", "127.0.0.1", "get", "gain_fix"),
            (ROOT / "SCPI_Python" / "calibration.py", "--host", "127.0.0.1", "get", "gain_fix"),
            (ROOT / "REST_API_Python" / "calibration.py", "--host", "127.0.0.1", "set", "gain_fix", "1.5"),
            (ROOT / "SCPI_Python" / "calibration.py", "--host", "127.0.0.1", "set", "gain_fix", "1.5"),
        )
        for case in cases:
            with self.subTest(case=case):
                result = subprocess.run([sys.executable, *(str(value) for value in case)], text=True, capture_output=True, check=False)
                self.assertNotEqual(result.returncode, 0)
                self.assertIn("invalid choice", result.stderr)
        sample = json.loads((ROOT / "calibration.json").read_text(encoding="utf-8"))
        self.assertEqual(set(sample), {"schema_version", "gain_fix_split", "gain_fix_combined", "adc_zero"})
        self.assertEqual(sample["schema_version"], 1)


if __name__ == "__main__":
    unittest.main()
