#!/usr/bin/env python3
"""SYNC edge speed against the 1 kHz line in the backplane's line out (lab PC; bench_ctrl make BP=1, command 'K'):
4 s of silence at PA8 output speed 50, 10 and 2 MHz, then in a SYNC gap; the lines at 1-5 kHz per channel.

    python3 bp_hum_speed.py [--port <CDC>]
"""
import argparse, os, sys, time
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import buslib  # noqa: E402
from bp_hum import rec, analyse  # noqa: E402


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--port", default="/dev/serial/by-id/usb-TouchSynth_TouchSynth_Poly_7CA5ABCDE6CBBE59-if02")
    a = ap.parse_args()
    b = buslib.Bench(a.port)
    for k, name in ((3, "50 MHz (default)"), (1, "10 MHz"), (2, "2 MHz")):
        b.s.write(b"K" + bytes([k]))
        b._plus()
        time.sleep(0.2)
        rec(f"/tmp/hum_k{k}.wav", 4).wait()
        analyse(f"SYNC edges, PA8 speed {name}", f"/tmp/hum_k{k}.wav")
    b.s.write(b"K\x03")
    b._plus()
    b.sync_gap(6000)
    time.sleep(0.3)
    rec("/tmp/hum_gap.wav", 4).wait()
    analyse("SYNC gap", "/tmp/hum_gap.wav")


if __name__ == "__main__":
    main()
