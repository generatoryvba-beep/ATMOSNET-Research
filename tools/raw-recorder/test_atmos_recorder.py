"""Offline tests for the v1.7 recorder."""
import contextlib
import io
import json
from pathlib import Path
import socket
import subprocess
import sys
import tempfile
import threading
import types
import unittest
from unittest.mock import patch

import atmos_recorder as recorder

PAYLOAD = bytes.fromhex("EE BB 00 01 00 FF")


def read_capture(folder):
    session, = Path(folder).iterdir()
    events = [json.loads(line) for line in (session / "events.jsonl").read_text(
        encoding="utf-8").splitlines()]
    return (session / "rs485.bin").read_bytes(), events


class RecorderTests(unittest.TestCase):
    def test_raw_tcp_only_receives(self):
        with tempfile.TemporaryDirectory() as output, socket.socket() as server:
            server.bind(("localhost", 0))
            server.listen()
            server.settimeout(8)
            port = server.getsockname()[1]
            with subprocess.Popen(
                [sys.executable, str(Path(recorder.__file__)), "--port",
                 f"socket://localhost:{port}", "--out", output],
                stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
            ) as child:
                try:
                    peer, _ = server.accept()
                    with peer:
                        peer.settimeout(8)
                        peer.sendall(PAYLOAD)
                        peer.shutdown(socket.SHUT_WR)
                        data = peer.recv(64)
                    _, stderr = child.communicate(timeout=8)
                finally:
                    if child.poll() is None:
                        child.kill()
                self.assertEqual(data, b"")
                self.assertEqual(child.returncode, 1, stderr)
            raw, events = read_capture(output)
            self.assertEqual(raw, PAYLOAD)
            self.assertEqual(events[0]["transport"], "raw_tcp")
            self.assertEqual(events[-1]["total_bytes"], len(PAYLOAD))
            position = 0
            for event in (entry for entry in events if entry["type"] == "rx"):
                self.assertEqual(event["offset"], position)
                self.assertEqual(bytes.fromhex(event["hex"]),
                                 raw[position:position + event["length"]])
                position += event["length"]
            self.assertEqual(position, len(PAYLOAD))

    def test_serial_only_reads_with_8e1(self):
        class ReadOnlySerial:
            in_waiting = len(PAYLOAD)

            def __init__(self, **settings):
                self.settings = settings
                self.closed = False
                self.read_count = 0

            def open(self):
                self.lines_at_open = (self.dtr, self.rts)

            def read(self, size):
                self.read_count += 1
                if self.read_count == 1:
                    return PAYLOAD[:size]
                raise KeyboardInterrupt

            def close(self):
                self.closed = True

        created = []

        def serial_factory(**settings):
            adapter = ReadOnlySerial(**settings)
            created.append(adapter)
            return adapter

        serial = types.ModuleType("serial")
        serial.Serial = serial_factory
        serial.SerialException = OSError
        serial.EIGHTBITS, serial.PARITY_EVEN, serial.STOPBITS_ONE = 8, "E", 1
        serial_tools = types.ModuleType("serial.tools")
        serial_tools.list_ports = types.SimpleNamespace(comports=lambda: [])
        with tempfile.TemporaryDirectory() as output:
            with patch.dict(sys.modules, {"serial": serial, "serial.tools": serial_tools}), \
                 patch.object(sys, "argv", ["recorder", "--port", "COM3", "--out", output]), \
                 patch.object(threading.Thread, "start"), contextlib.redirect_stdout(io.StringIO()):
                self.assertEqual(recorder.main(), 0)
            raw, events = read_capture(output)
        adapter, = created
        self.assertEqual(adapter.settings, dict(port=None, baudrate=57600, bytesize=8,
                                                parity="E", stopbits=1, timeout=0.1,
                                                xonxoff=False, rtscts=False, dsrdtr=False))
        self.assertEqual(adapter.lines_at_open, (False, False))
        self.assertTrue(adapter.closed)
        self.assertEqual(raw, PAYLOAD)
        self.assertEqual(events[-1]["reason"], "ctrl_c")

    def test_operation_order_custom_entry_and_restore(self):
        stop = threading.Event()
        events = []
        capture = types.SimpleNamespace(event=lambda kind, **fields: events.append((kind, fields)))
        self.assertEqual(list(recorder.OPERATIONS), list(range(1, 46)))
        commands = ["/add custom", *["/skip"] * 4, "", "/skip", "", "",
                    *["/skip"] * 40, "", "", "/stop"]
        with patch.object(recorder, "read_operation_line", side_effect=commands), contextlib.redirect_stdout(io.StringIO()):
            recorder.keyboard(capture, stop)
        self.assertTrue(stop.is_set())
        self.assertEqual(events[0], ("operation_added", {"operation_id": 46, "operation": "custom"}))
        markers = [fields for kind, fields in events if kind == "marker"]
        self.assertEqual([x["operation_id"] for x in markers],
                         [1, 2, 3, 4, 5, 5, 5, *range(6, 46), 46, 46])
        self.assertEqual([x["phase"] for x in markers if x["operation_id"] == 5],
                         ["PRZED_ZMIANA", "PRZED_PRZYWROCENIEM", "KONIEC"])
        self.assertEqual([x["phase"] for x in markers if x["operation_id"] == 46],
                         ["START", "KONIEC"])
