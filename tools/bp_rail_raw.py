#!/usr/bin/env python3
"""+5V ripple at a card from the scope's raw samples (lab PC; scope CH1 on the card's 5V, AC, 20 MHz limit).

    python3 bp_rail_raw.py TAG [--sec 0.02] [--scale 0.005] [--hold SEC --prog P]

One single-shot capture (50 Mpts) over --sec, read as the scope's 8-bit samples. Prints DC-free rms and peak-to-peak
(full bandwidth and below 20 kHz), the largest spectral lines, and saves /tmp/bp_rail_TAG.npz (rate, volts).
With --hold the eight cards hold a chord (bp_hold.py) during the capture.
"""
import argparse, os, subprocess, sys, time
import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from scope import Scope  # noqa: E402

ap = argparse.ArgumentParser()
ap.add_argument("tag")
ap.add_argument("--sec", type=float, default=0.02)
ap.add_argument("--scale", type=float, default=0.005)
ap.add_argument("--hold", type=float, default=0)
ap.add_argument("--prog", type=int, default=24)
a = ap.parse_args()

hold = None
if a.hold:
    hold = subprocess.Popen([sys.executable, os.path.join(HERE, "bp_hold.py"), str(a.hold), str(a.prog)])
    time.sleep(3)

s = Scope()
_check = s.check
def check(cmd):                                            # this firmware answers BWL 20M with -200 although it sets it
    if "BWL" in cmd:
        s.write(cmd); s.query(":SYST:ERR?")
        assert s.query(cmd.split()[0] + "?") == cmd.split()[1], cmd
    else:
        _check(cmd)
s.check = check
for c in (":CHAN1:COUP AC", f":CHAN1:SCAL {a.scale}", ":CHAN1:OFFS 0", ":RUN"):
    s.write(c)
time.sleep(8)                                              # AC coupling settles after a DC measurement
rate, raw, pre = s.record(a.sec, ch="CHAN1", scale=a.scale, raw=True)
yinc, yorg, yref = float(pre[7]), float(pre[8]), float(pre[9])
v = (raw.astype(np.float64) - yorg - yref) * yinc
clip = np.mean((raw == 0) | (raw == 255))
v -= v.mean()
print(f"[{a.tag}] rate {rate / 1e6:.0f} MSa/s, {len(v)} pts, lsb {yinc * 1e3:.3f} mV, clipped {clip * 100:.3f} %")
print(f"[{a.tag}] full: rms {v.std() * 1e3:.3f} mV, pp {np.ptp(v) * 1e3:.2f} mV")

# spectrum: decimate to 10 MSa/s by block means (anti-alias enough for lines), Hann window
dec = max(1, int(round(rate / 10e6)))
n = len(v) - len(v) % dec
d = v[:n].reshape(-1, dec).mean(1)
fs = rate / dec
w = np.hanning(len(d))
X = np.fft.rfft(d * w) / (w.sum() / 2)
f = np.fft.rfftfreq(len(d), 1 / fs)
amp = np.abs(X) / np.sqrt(2)                               # rms per line
aud = (f > 10) & (f < 20e3)
print(f"[{a.tag}] 10 Hz-20 kHz: rms {np.sqrt(np.sum(amp[aud] ** 2) / 1.5) * 1e3:.3f} mV")   # /1.5: Hann ENBW
for lo, hi in ((10, 20e3), (20e3, 5e6)):
    m = (f > lo) & (f < hi)
    idx = np.argsort(amp[m])[::-1]
    peaks, used = [], []
    for i in idx:
        fi = f[m][i]
        if all(abs(fi - u) > 3 * fs / len(d) for u in used):
            used.append(fi)
            peaks.append(f"{fi / 1e3:.2f} kHz {amp[m][i] * 1e6:.0f} uV")
        if len(peaks) == 6:
            break
    print(f"[{a.tag}] lines {lo / 1e3:g}-{hi / 1e3:g} kHz:", "; ".join(peaks))
np.savez_compressed(f"/tmp/bp_rail_{a.tag}.npz", rate=fs, v=d.astype(np.float32))
if hold:
    hold.wait()
