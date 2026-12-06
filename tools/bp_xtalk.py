#!/usr/bin/env python3
"""Crosstalk into one card's output (lab PC; scope CH2 on the card's L output, bench_ctrl BP build, eight cards).

    python3 bp_xtalk.py [--victim 2] [--prog 23] [--sec 1.0]

1. reference: the victim card plays its note alone (scope 0.2 V/div);
2. floor: nothing plays (5 mV/div);
3. crosstalk: the seven other cards play notes of distinct, non-harmonic pitch, the victim is silent (5 mV/div).
Each capture is one single shot of the scope (50 Mpts, boxcar-decimated to 100 kSa/s, Hann window). Prints the
level at each played fundamental and the crosstalk relative to the victim's own note (same preset and velocity).
Saves /tmp/bp_xtalk_<name>.npz.
"""
import argparse, os, sys, time
import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import buslib  # noqa: E402
from scope import Scope  # noqa: E402

PORT = "/dev/serial/by-id/usb-TouchSynth_TouchSynth_Poly_7CA5ABCDE6CBBE59-if02"
NOTES = [45, 52, 47, 50, 53, 56, 58, 61]                   # per slot 1..8; slot 2 = E3; no note a harmonic of another


def hz(n):
    return 440.0 * 2 ** ((n - 69) / 12)


def bench():
    for i in range(3):
        try:
            return buslib.Bench(PORT)
        except IOError:
            time.sleep(0.5)
    raise IOError("no sync")


def scope():
    s = Scope()
    chk = s.check

    def check(cmd):                                        # BWL 20M answers -200 on this firmware although it is set
        if "BWL" in cmd:
            s.write(cmd); s.query(":SYST:ERR?")
        else:
            chk(cmd)
    s.check = check
    return s


def line(f, amp, f0, bw=3.0):
    m = (f > f0 - bw) & (f < f0 + bw)
    return np.sqrt(np.sum(amp[m] ** 2) / 1.5)              # rms of the line, Hann ENBW 1.5 bins


def capture(s, name, scale, sec):
    rate, v, pre = s.record(sec, ch="CHAN2", scale=scale, target_rate=100e3)
    v = v.astype(np.float64) - v.mean()
    np.savez_compressed(f"/tmp/bp_xtalk_{name}.npz", rate=rate, v=v.astype(np.float32))
    w = np.hanning(len(v))
    X = np.fft.rfft(v * w) / (w.sum() / 2)
    return np.fft.rfftfreq(len(v), 1 / rate), np.abs(X) / np.sqrt(2), v


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--victim", type=int, default=2)
    ap.add_argument("--prog", type=int, default=23)
    ap.add_argument("--sec", type=float, default=1.0)
    a = ap.parse_args()
    vk = a.victim - 1
    b = bench()
    b.voices(8, 1)
    for k in range(8):
        b.events(0xC0 | k, a.prog)
        b.events(0xB0 | k, 10, 64)                         # pan centre
    time.sleep(0.5)
    s = scope()

    b.events(0x90 | vk, NOTES[vk], 100)                    # 1. reference
    time.sleep(1.0)
    f, amp, v = capture(s, "ref", 0.2, a.sec)
    b.events(0x80 | vk, NOTES[vk], 0)
    ref = line(f, amp, hz(NOTES[vk]))
    print(f"reference: slot {a.victim} plays {hz(NOTES[vk]):.1f} Hz: {ref * 1e3:.1f} mV rms "
          f"(total {v.std() * 1e3:.1f} mV rms)")
    time.sleep(3.5)                                        # release

    f, amp, v = capture(s, "floor", 0.005, a.sec)          # 2. floor
    fl = {k: line(f, amp, hz(NOTES[k])) for k in range(8) if k != vk}
    aud = (f > 20) & (f < 20e3)
    print(f"floor: total {v.std() * 1e6:.0f} uV rms, 20 Hz-20 kHz {np.sqrt(np.sum(amp[aud] ** 2) / 1.5) * 1e6:.0f} uV")

    for k in range(8):                                     # 3. the others play
        if k != vk:
            b.events(0x90 | k, NOTES[k], 100)
    time.sleep(1.0)
    f, amp, v = capture(s, "xtalk", 0.005, a.sec)
    for k in range(8):
        if k != vk:
            b.events(0x80 | k, NOTES[k], 0)
    print(f"seven cards play, slot {a.victim} silent: total {v.std() * 1e6:.0f} uV rms, 20 Hz-20 kHz "
          f"{np.sqrt(np.sum(amp[aud] ** 2) / 1.5) * 1e6:.0f} uV")
    for k in range(8):
        if k == vk:
            continue
        x = line(f, amp, hz(NOTES[k]))
        print(f"  slot {k + 1} {hz(NOTES[k]):6.1f} Hz: {x * 1e6:7.1f} uV (floor {fl[k] * 1e6:5.1f}) "
              f"-> {20 * np.log10(max(x, 1e-12) / ref):6.1f} dB re slot {a.victim}'s own note")
    st = b.status()
    print("bus: cards", st["cards"], "rx_crc", st.get("rx_crc"), "rx_framing", st.get("rx_framing"))


if __name__ == "__main__":
    main()
