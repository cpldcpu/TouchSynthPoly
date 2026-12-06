#!/usr/bin/env python3
"""Hold an eight-note chord on all eight cards for SEC seconds (lab PC; load for supply measurements).
    python3 bp_hold.py SEC [PROGRAM]   (default program 24 moog_open)"""
import os, sys, time
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import buslib  # noqa: E402

PORT = "/dev/serial/by-id/usb-TouchSynth_TouchSynth_Poly_7CA5ABCDE6CBBE59-if02"
CHORD = [36, 43, 48, 52, 55, 59, 62, 64]                   # Cmaj9, one note per card
sec = float(sys.argv[1]) if len(sys.argv) > 1 else 30
prog = int(sys.argv[2]) if len(sys.argv) > 2 else 24
for i in range(3):                                         # the '?' handshake misses now and then
    try:
        b = buslib.Bench(PORT)
        break
    except IOError:
        time.sleep(0.5)
b.voices(8, 1)
for k in range(8):
    b.events(0xC0 | k, prog)
time.sleep(0.5)
for k, n in enumerate(CHORD):
    b.events(0x90 | k, n, 110)
print("chord on", flush=True)
time.sleep(sec)
for k, n in enumerate(CHORD):
    b.events(0x80 | k, n, 0)
st = b.status()
print("chord off; cards", st["cards"], "rx_crc", st.get("rx_crc"), "rx_framing", st.get("rx_framing"))
