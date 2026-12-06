#!/usr/bin/env python3
"""Tuning of the eight cards (lab PC; bench_ctrl make BP=1, UMC202HD on the line out).

    python3 bp_tune.py [--prog 21] [--notes 33,45,57,69,81,93] [--out /tmp/bp_tune.wav]

Parts mode (channel k -> card k+1): each card plays each note alone for 1.2 s. The pitch is the strongest spectral
peak near the note's fundamental (a 0.8 s window from 0.3 s into the note, Hann, zero-padded x8, parabolic
interpolation), printed in cents against equal temperament (A4 = 440 Hz).
"""
import argparse, os, subprocess, sys, time, wave
import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import buslib  # noqa: E402

PORT = "/dev/serial/by-id/usb-TouchSynth_TouchSynth_Poly_7CA5ABCDE6CBBE59-if02"
NAMES = ["C", "C#", "D", "D#", "E", "F", "F#", "G", "G#", "A", "A#", "B"]


def hz(n):
    return 440.0 * 2 ** ((n - 69) / 12)


def pitch(seg, fs, f0):
    w = np.hanning(len(seg))
    nfft = 8 * len(seg)
    sp = np.abs(np.fft.rfft((seg - seg.mean()) * w, nfft))
    f = np.fft.rfftfreq(nfft, 1 / fs)
    m = np.where((f > f0 * 0.94) & (f < f0 * 1.06))[0]
    i = m[np.argmax(sp[m])]
    a, b, c = np.log(sp[i - 1:i + 2] + 1e-20)
    d = 0.5 * (a - c) / (a - 2 * b + c)
    return f[i] + d * (f[1] - f[0]), 20 * np.log10(sp[i] / (w.sum() / 2) + 1e-20)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--prog", type=int, default=21)
    ap.add_argument("--notes", default="33,45,57,69,81,93")
    ap.add_argument("--out", default="/tmp/bp_tune.wav")
    a = ap.parse_args()
    notes = [int(x) for x in a.notes.split(",")]
    b = buslib.Bench(PORT)
    b.voices(8, 1)
    for k in range(8):
        b.events(0xC0 | k, a.prog)
        b.events(0xB0 | k, 10, 64)
    time.sleep(0.5)
    dt = 1.2
    sec = int(1 + 8 * len(notes) * dt + 2)
    if os.path.exists(a.out):
        os.remove(a.out)
    rec = subprocess.Popen(["arecord", "-q", "-D", "hw:U192k", "-f", "S32_LE", "-c", "2", "-r", "48000", "-d",
                            str(sec), a.out])
    while not os.path.exists(a.out) or os.path.getsize(a.out) < 44 + 8 * 4800:
        time.sleep(0.002)
    t0 = time.time() - 0.1
    plan = []
    for k in range(8):
        for j, n in enumerate(notes):
            t = 0.5 + (k * len(notes) + j) * dt
            while time.time() - t0 < t:
                time.sleep(0.001)
            b.events(0x90 | k, n, 100)
            while time.time() - t0 < t + dt - 0.15:
                time.sleep(0.001)
            b.events(0x80 | k, n, 0)
            plan.append((k, n, t))
    rec.wait()
    w = wave.open(a.out)
    fs = w.getframerate()
    x = np.frombuffer(w.readframes(w.getnframes()), dtype="<i4").reshape(-1, 2) / 2.0 ** 31
    m = x.sum(1)
    res = {}
    for k, n, t in plan:
        seg = m[int((t + 0.3) * fs):int((t + 1.0) * fs)]
        f, lv = pitch(seg, fs, hz(n))
        res[(k, n)] = (1200 * np.log2(f / hz(n)), lv)
    print(f"program {a.prog}: cents against equal temperament (A4 = 440 Hz)")
    print("slot " + "".join(f"{NAMES[n % 12] + str(n // 12 - 1):>9}" for n in notes))
    for k in range(8):
        print(f"{k + 1:>4} " + "".join(f"{res[(k, n)][0]:+9.1f}" for n in notes))
    allc = np.array([res[(k, n)][0] for k in range(8) for n in notes])
    for n in notes:
        c = np.array([res[(k, n)][0] for k in range(8)])
        print(f"  {NAMES[n % 12]}{n // 12 - 1}: spread {c.max() - c.min():.1f} cents across the cards")
    print(f"all: mean {allc.mean():+.1f}, min {allc.min():+.1f}, max {allc.max():+.1f} cents")
    print("bus:", {k: b.status().get(k) for k in ("cards", "rx_crc", "rx_framing")})


if __name__ == "__main__":
    main()
