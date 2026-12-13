"""Reset an ESP32 on a serial port and print its log for N seconds, or until a text appears.

Usage: python -I -u serial_log.py PORT [SECONDS] [--until TEXT] [--baud BAUD]
Opening the port resets the ESP32 through the board's auto-reset circuit. Needs pyserial.
"""
import argparse
import sys
import time


def parse_args(argv):
    p = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    p.add_argument("port")
    p.add_argument("seconds", nargs="?", type=float, default=60)
    p.add_argument("--until")
    p.add_argument("--baud", type=int, default=115200)
    return p.parse_args(argv)


def main(argv=None):
    args = parse_args(sys.argv[1:] if argv is None else argv)
    import serial  # only here, so the tests run without pyserial

    s = serial.Serial(args.port, args.baud, timeout=0.2)
    s.dtr = False
    s.rts = True
    time.sleep(0.1)
    s.rts = False
    start = time.time()
    seen = ""
    while time.time() - start < args.seconds:
        chunk = s.read(4096).decode("utf-8", "replace")
        if chunk:
            print(chunk, end="", flush=True)
            seen = (seen + chunk)[-4096:]
            if args.until and args.until in seen:
                time.sleep(1)
                print(s.read(4096).decode("utf-8", "replace"), end="", flush=True)
                break
    s.close()


if __name__ == "__main__":
    main()
