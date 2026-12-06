#!/usr/bin/env python3
"""Reference render of a tracker module (.xm / .mod) from mod2events' replayed notes, for comparing an arrangement on
the cards with the original: plain sample playback (linear interpolation, forward loops), the per-tick period / volume
/ pan of each note, XM volume envelopes (point list, no sustain / loop), equal-power pan. Not a faithful FT2 mixer
(no ramps, no ping-pong loops, no fade-out), close enough for levels, spectra and rhythm.

    python3 tracker_render.py song.xm out.wav [--start S] [--end S] [--inst 8,29]   (needs numpy)

[2026-12-06] render() returns a (n, 2) float array; levels() the rms of each instrument's stem over a window.
"""
import argparse, os, sys, wave

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import mod2events as m2e  # noqa: E402
import xm2mod  # noqa: E402

FS = 48000


def load(path):
    if path.lower().endswith(".xm"):
        mod, extra, notes, ticks, stats = xm2mod.play_xm(path)
    else:
        mod = m2e.load_mod(path)
        notes, ticks, stats = m2e.play(mod)
        extra = dict(envelopes={})
    return mod, extra, notes, ticks


def _env(extra, i, ticks_since):
    e = extra.get("envelopes", {}).get(i)
    if not e:
        return 1.0
    pts = e[0]["points"]
    for (x0, y0), (x1, y1) in zip(pts, pts[1:]):
        if x0 <= ticks_since <= x1:
            return (y0 + (y1 - y0) * (ticks_since - x0) / max(1, x1 - x0)) / 64
    return pts[-1][1] / 64


def render(mod, extra, notes, t0, t1, instruments=None, tick_dt=None, stems=False):
    """Mix of the notes in [t0, t1) (stems=True: {instrument: mono array} instead)."""
    tick_dt = tick_dt or 2.5 / 125
    n_out = int((t1 - t0) * FS) + 1
    mix = np.zeros((n_out, 2))
    st = {}
    data_of = {}
    for nt in notes:
        if instruments is not None and nt.sample not in instruments:
            continue
        end = nt.t_end if nt.t_end is not None else t1
        if nt.t_on >= t1 or end <= t0 or not nt.series:
            continue
        s = mod.samples[nt.sample - 1]
        if not s.length:
            continue
        if nt.sample not in data_of:
            data_of[nt.sample] = np.array([b - 256 if b > 127 else b for b in s.data], float) / 128
        data = data_of[nt.sample]
        pts = list(nt.series) + [(end,) + tuple(nt.series[-1][1:])]
        pos = float(nt.offset)
        for (a, per, vol, pan), (b, *_ ) in zip(pts, pts[1:]):
            a = max(a, nt.t_on)
            n = int((b - a) * FS)
            if n <= 0:
                continue
            step = (m2e.PAL_CLOCK / per) / FS
            idx = pos + step * np.arange(n)
            pos = pos + step * n
            if s.loop_len > 2:
                ls, ll = s.loop_start, s.loop_len
                over = idx >= ls + ll
                idx[over] = ls + (idx[over] - ls) % ll
            else:
                idx = idx[idx < s.length - 1]
                if not len(idx):
                    break
            if b <= t0 or a >= t1:
                continue
            i0 = idx.astype(int)
            y = data[i0] + (data[np.minimum(i0 + 1, s.length - 1)] - data[i0]) * (idx - i0)
            y = y * vol / 64 * _env(extra, nt.sample, (a - nt.t_on) / tick_dt) * 0.25
            k = int(round((a - t0) * FS))
            lo = max(0, -k)
            hi = min(len(y), n_out - k)
            if hi <= lo:
                continue
            seg = y[lo:hi]
            if stems:
                st.setdefault(nt.sample, np.zeros(n_out))[k + lo:k + hi] += seg
            else:
                mix[k + lo:k + hi, 0] += seg * np.sqrt(1 - pan / 255)
                mix[k + lo:k + hi, 1] += seg * np.sqrt(pan / 255)
    return st if stems else mix


def write_wav(path, x, peak=0.89):
    m = np.abs(x).max() or 1.0
    with wave.open(path, "wb") as w:
        w.setnchannels(2)
        w.setsampwidth(2)
        w.setframerate(FS)
        w.writeframes((x / m * peak * 32767).astype("<i2").tobytes())
    return m


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("module")
    ap.add_argument("out")
    ap.add_argument("--start", type=float, default=0.0)
    ap.add_argument("--end", type=float)
    ap.add_argument("--inst")
    a = ap.parse_args()
    mod, extra, notes, ticks = load(a.module)
    t1 = a.end if a.end is not None else ticks[-1][0] + 2
    inst = {int(x) for x in a.inst.split(",")} if a.inst else None
    x = render(mod, extra, notes, a.start, t1, inst, tick_dt=2.5 / ticks[0][5])
    m = write_wav(a.out, x)
    print(f"{a.out}: {len(x) / FS:.1f} s, peak {m:.2f} (normalized)")


if __name__ == "__main__":
    main()
