#!/usr/bin/env python3
"""SYNC pulse width against the SYNC line in the backplane's line out (lab PC; bench_ctrl make BP=1, command 'Y'):
4 s of silence per SYNC high time, the lines at 1-5 kHz and the rms per channel; then the width back to 500 us
unless --keep.

    python3 bp_hum_width.py [--widths 500,100,20,5,1] [--keep] [--port <CDC>]
"""
import argparse, os, struct, sys, time
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import buslib  # noqa: E402
from bp_hum import rec, analyse  # noqa: E402


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--port", default="/dev/serial/by-id/usb-TouchSynth_TouchSynth_Poly_7CA5ABCDE6CBBE59-if02")
    ap.add_argument("--widths", default="500,100,20,5,1")
    ap.add_argument("--keep", action="store_true", help="leave the last width set")
    a = ap.parse_args()
    b = buslib.Bench(a.port)
    for w in [int(x) for x in a.widths.split(",")]:
        b.s.write(b"Y" + struct.pack("<H", w))
        b._plus()
        time.sleep(0.2)
        for attempt in range(3):                            # the UMC202HD sometimes fails a read (EIO)
            p = rec(f"/tmp/hum_w{w}.wav", 4)
            if p.wait() == 0:
                break
            time.sleep(1)
        analyse(f"SYNC high {w} us", f"/tmp/hum_w{w}.wav")
    if not a.keep:
        b.s.write(b"Y" + struct.pack("<H", 500))
        b._plus()


if __name__ == "__main__":
    main()
