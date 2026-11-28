#!/usr/bin/env python3
"""Cards on a short SYNC pulse (lab PC; bench_ctrl make BP=1, 'Y'): per width the cards' STATUS (state, HSITRIM, ppm)
and their glitch / slip / sync-gap counters over 10 s, per slot that holds a card.

    python3 bp_sync_width.py [--widths 500,2,1] [--keep] [--port <CDC>]
"""
import argparse, os, struct, sys, time
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import buslib  # noqa: E402

KEYS = ("glitches", "slips", "sync_gaps", "late_ticks", "crc", "framing", "underruns")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--port", default="/dev/serial/by-id/usb-TouchSynth_TouchSynth_Poly_7CA5ABCDE6CBBE59-if02")
    ap.add_argument("--widths", default="500,2,1")
    ap.add_argument("--seconds", type=float, default=10)
    ap.add_argument("--keep", action="store_true")
    a = ap.parse_args()
    b = buslib.Bench(a.port)
    st = b.status()
    slots = [k + 1 for k in range(8) if (int(st["cards"]) >> k) & 1]
    print("controller:", {k: st[k] for k in ("enum", "cards", "nrst")}, "slots", slots)

    def sel(k):
        b.s.write(b"W" + bytes([k]))
        b._plus()

    for w in [int(x) for x in a.widths.split(",")]:
        b.s.write(b"Y" + struct.pack("<H", w))
        b._plus()
        time.sleep(0.5)
        c0 = {}
        for k in slots:
            sel(k)
            c0[k] = b.counters()
        time.sleep(a.seconds)
        for k in slots:
            sel(k)
            c1 = b.counters()
            s = b.card_status()
            d = {n: c1[n] - c0[k][n] for n in KEYS}
            print(f"SYNC {w:3d} us, slot {k}: state {s['state']}, hsitrim {s['hsitrim']}, ppm {s['ppm']:+d}; "
                  f"in {a.seconds:.0f} s: " + ", ".join(f"{n} {v}" for n, v in d.items()))
    sel(1)
    if not a.keep:
        b.s.write(b"Y" + struct.pack("<H", 500))
        b._plus()


if __name__ == "__main__":
    main()
