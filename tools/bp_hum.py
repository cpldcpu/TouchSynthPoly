#!/usr/bin/env python3
"""1 kHz in the backplane's line out (lab PC, UMC202HD on the line out, bench_ctrl make BP=1 on the CDC port):
records 4 s of silence as is, then 4 s inside a SYNC gap ('g': the SYNC edges left out, FRAME packets continue, the
cards tick on SysTick), and prints the lines at 1-5 kHz per channel and the rms of the rest.

    python3 bp_hum.py [--port <CDC>]
"""
import argparse, os, subprocess, sys, time, wave
import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import buslib  # noqa: E402


def rec(path, sec, fs=48000):
    p = subprocess.Popen(["arecord", "-q", "-D", "hw:U192k", "-f", "S32_LE", "-c", "2", "-r", str(fs), "-d",
                          str(sec), path])
    while not os.path.exists(path) or os.path.getsize(path) < 44 + 8 * 4800:
        time.sleep(0.002)
    return p


def analyse(name, path, skip=0.5):
    w = wave.open(path)
    fs = w.getframerate()
    x = np.frombuffer(w.readframes(w.getnframes()), dtype="<i4").reshape(-1, 2) / 2.0 ** 31
    x = x[int(skip * fs):]
    x = x - x.mean(0)
    win = np.hanning(len(x))
    f = np.fft.rfftfreq(len(x), 1 / fs)
    out = []
    for ch in (0, 1):
        sp = np.abs(np.fft.rfft(x[:, ch] * win)) * 2 / win.sum()          # peak amplitude of a sine
        lines = []
        for h in range(1, 6):
            k = np.argmin(np.abs(f - 1000 * h))
            a = sp[k - 3:k + 4].max() / np.sqrt(2)                          # rms
            lines.append(f"{h}k {20 * np.log10(max(a, 1e-12)):6.1f}")
        rms = np.sqrt(np.mean(x[:, ch] ** 2))
        out.append(f"{'LR'[ch]}: rms {20 * np.log10(rms):6.1f} dBFS, " + ", ".join(lines))
    print(f"{name}:\n  " + "\n  ".join(out))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--port", default="/dev/serial/by-id/usb-TouchSynth_TouchSynth_Poly_7CA5ABCDE6CBBE59-if02")
    a = ap.parse_args()
    b = buslib.Bench(a.port)
    rec("/tmp/hum_a.wav", 4).wait()
    b.sync_gap(10000)                                       # 10 s without SYNC edges
    time.sleep(0.3)
    rec("/tmp/hum_b.wav", 4).wait()
    time.sleep(6)
    print("status after the gap:", {k: v for k, v in b.status().items() if k in ("enum", "cards")})
    analyse("silence, SYNC running", "/tmp/hum_a.wav")
    analyse("silence, SYNC gap (FRAME packets continue, cards on SysTick)", "/tmp/hum_b.wav")


if __name__ == "__main__":
    main()
