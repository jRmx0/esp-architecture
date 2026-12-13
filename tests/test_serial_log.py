"""Run: python -m unittest discover -s tests"""
import contextlib
import io
import pathlib
import sys
import unittest

ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "plugin" / "tools"))
import serial_log  # noqa: E402


class SerialLogArgsTest(unittest.TestCase):
    def test_defaults(self):
        a = serial_log.parse_args(["COM3"])
        self.assertEqual((a.port, a.seconds, a.until, a.baud), ("COM3", 60, None, 115200))

    def test_all_options(self):
        a = serial_log.parse_args(["/dev/ttyUSB0", "15", "--until", "boot done", "--baud", "921600"])
        self.assertEqual((a.port, a.seconds, a.until, a.baud), ("/dev/ttyUSB0", 15.0, "boot done", 921600))

    def test_port_is_required(self):
        with self.assertRaises(SystemExit), contextlib.redirect_stderr(io.StringIO()):
            serial_log.parse_args([])


if __name__ == "__main__":
    unittest.main()
