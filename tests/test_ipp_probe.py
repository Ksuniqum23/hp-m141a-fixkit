import threading
import unittest
from http.server import BaseHTTPRequestHandler, HTTPServer

from hp_m141a_fixkit.diagnostics import SystemReader


def attribute(tag, name, value):
    return (bytes([tag]) + len(name).to_bytes(2, "big") + name
            + len(value).to_bytes(2, "big") + value)


class FakePrinter(BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.1"

    def do_POST(self):
        request = self.rfile.read(int(self.headers["Content-Length"]))
        self.server.operations.append((self.path, int.from_bytes(request[2:4], "big")))
        if not self.server.model:
            self.send_error(503)
            return
        body = (request[:2] + b"\x00\x00" + request[4:8] + b"\x01"
                + attribute(0x47, b"attributes-charset", b"utf-8")
                + attribute(0x48, b"attributes-natural-language", b"en") + b"\x04"
                + attribute(0x41, b"printer-make-and-model", self.server.model) + b"\x03")
        self.send_response(200)
        self.send_header("Content-Type", "application/ipp")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def log_message(self, *args):
        pass


class IPPProbeTests(unittest.TestCase):
    def test_only_matching_ipp_response_counts(self):
        with HTTPServer(("127.0.0.1", 0), FakePrinter) as server:
            server.operations = []
            worker = threading.Thread(target=server.serve_forever, daemon=True)
            worker.start()
            try:
                for model, expected in [(b"HP LaserJet MFP M139-M142", True),
                                        (b"Other printer", False), (None, False)]:
                    with self.subTest(model=model):
                        server.model = model
                        self.assertEqual(SystemReader()._probe_port(server.server_port), expected)
                self.assertEqual(set(server.operations), {("/ipp/print", 0x000B)})
            finally:
                server.shutdown()
                worker.join()
