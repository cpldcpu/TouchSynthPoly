#!/usr/bin/env python3
"""SYNC-synchronous spikes on an audio node of the backplane (lab PC, Rigol): CH1 on SYNC (trigger), CH2 on the
node (AC, high sensitivity), both 10x probes; averaged captures at several timebases around the rising and falling
edge. Prints CH2's peak-to-peak and the spike's peak / time; saves the waveforms as CSV and screenshots (BMP).

    python3 bp_spike.py <label> [--avg 256] [--ch2 0.005]
"""
import argparse, time
from scope import Scope


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("label")
    ap.add_argument("--avg", type=int, default=256)
    ap.add_argument("--ch2", type=float, default=0.005, help="the node's V/div")
    ap.add_argument("--sync", type=int, default=1, help="the channel on SYNC (the node is on the other one)")
    ap.add_argument("--tb", default="2e-7,2e-6,1e-4", help="timebases (s/div)")
    a = ap.parse_args()
    s = Scope()
    s.write(":RUN")
    for ch in (1, 2):
        s.write(f":CHAN{ch}:DISP ON"); s.write(f":CHAN{ch}:PROB 10")
    S, N = a.sync, 3 - a.sync
    s.write(f":CHAN{S}:COUP DC"); s.write(f":CHAN{S}:SCAL 1"); s.write(f":CHAN{S}:OFFS -1.6")
    s.write(f":CHAN{N}:COUP AC"); s.write(f":CHAN{N}:SCAL {a.ch2}"); s.write(f":CHAN{N}:OFFS 0")
    s.write(":TRIG:MODE EDGE"); s.write(f":TRIG:EDGE:SOUR CHAN{S}"); s.write(":TRIG:EDGE:LEV 1.6")
    s.write(":TRIG:SWE NORM")
    s.write(":ACQ:TYPE AVER"); s.write(f":ACQ:AVER {a.avg}")
    tag = "".join(c if c.isalnum() else "_" for c in a.label)
    for slope in ("POS", "NEG"):
        s.write(f":TRIG:EDGE:SLOP {slope}")
        for tb in [float(x) for x in a.tb.split(",")]:
            s.write(f":TIM:MAIN:SCAL {tb}"); s.write(":TIM:MAIN:OFFS 0")
            time.sleep(1.0 + a.avg * 0.004 + 14 * tb * a.avg)
            w = s.wave(f"CHAN{N}")
            v = [y for _, y in w]
            k = max(range(len(v)), key=lambda i: abs(v[i]))
            print(f"{a.label}  {slope} edge  {tb * 1e6:7.1f} us/div: node pp {1e3 * (max(v) - min(v)):7.2f} mV, "
                  f"peak {1e3 * v[k]:+7.2f} mV at {1e6 * w[k][0]:+8.3f} us")
            name = f"/tmp/spike_{tag}_{slope.lower()}_{int(tb * 1e9)}ns"
            with open(name + ".csv", "w") as f:
                f.write("t_s,ch2_v\n" + "".join(f"{t:.4e},{y:.5e}\n" for t, y in w))
            if tb == 2e-6:
                open(name + ".bmp", "wb").write(s.block(":DISP:DATA? PNG"))
    s.write(":STOP"); s.write(":ACQ:TYPE NORM"); s.write(":TRIG:SWE AUTO"); s.write(":TRIG:EDGE:SLOP POS")
    s.write(":RUN")


if __name__ == "__main__":
    main()
