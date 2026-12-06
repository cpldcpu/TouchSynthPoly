#!/usr/bin/env python3
"""Noise spectra of the backplane's two outputs (lab PC, UMC202HD): band levels per channel and the strongest lines,
from a WAV file or a new recording at a given rate (192 kHz shows ultrasonic oscillation up to 96 kHz).

    python3 bp_spectrum.py --rec 192000 [--sec 3]
    python3 bp_spectrum.py file.wav
"""
import argparse, os, sys, wave
import numpy as np
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from bp_hum import rec  # noqa: E402


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("wav", nargs="?")
    ap.add_argument("--rec", type=int, default=0, help="record at this rate first")
    ap.add_argument("--sec", type=int, default=3)
    a = ap.parse_args()
    path = a.wav
    if a.rec:
        path = f"/tmp/spec_{a.rec}.wav"
        p = rec(path, a.sec, a.rec)
        p.wait()
    w = wave.open(path)
    fs = w.getframerate()
    x = np.frombuffer(w.readframes(w.getnframes()), dtype="<i4").reshape(-1, 2) / 2.0 ** 31
    x = x[int(0.3 * fs):]
    x = x - x.mean(0)
    n = 1 << int(np.log2(min(len(x), fs)))                  # Welch, 1 s segments (1 Hz bins)
    win = np.hanning(n)
    f = np.fft.rfftfreq(n, 1 / fs)
    edges = [20, 200, 2000, 5000, 10000, 20000, 40000, fs / 2]
    print(f"{path}: {len(x) / fs:.1f} s at {fs} Hz; band rms in dBFS (input 1 / input 2), strongest lines")
    psd = []
    for ch in (0, 1):
        segs = [x[i:i + n, ch] * win for i in range(0, len(x) - n + 1, n // 2)]
        P = np.mean([np.abs(np.fft.rfft(s)) ** 2 for s in segs], 0) * 2 / (win ** 2).sum() / fs   # V^2 / Hz
        psd.append(P)
    df = f[1] - f[0]
    for lo, hi in zip(edges[:-1], edges[1:]):
        if lo >= fs / 2:
            break
        m = (f >= lo) & (f < hi)
        r = [10 * np.log10(max(P[m].sum() * df, 1e-30)) for P in psd]
        print(f"  {lo / 1000:6.2f}-{hi / 1000:6.2f} kHz: {r[0]:7.1f} / {r[1]:7.1f}")
    for ch in (0, 1):
        P = psd[ch]
        k = np.argsort(P[f > 20])[::-1][:6] + np.searchsorted(f, 20, side="right")
        print(f"  input {ch + 1} lines: " + ", ".join(f"{f[i]:.0f} Hz {10 * np.log10(P[i] * df):.0f}" for i in sorted(k)))


if __name__ == "__main__":
    main()
