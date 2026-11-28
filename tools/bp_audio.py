#!/usr/bin/env python3
"""Backplane audio (lab PC): two cards through the mixer to the line out, recorded with the UMC202HD (line out
L -> input 1, R -> input 2). The bench controller (make BP=1) on the CDC port: MIDI channel 1 -> voice 0 (slot 1),
channel 2 -> voice 1 (slot 2) ('V' 2, V_PARTS).

    python3 bp_audio.py [--port <CDC>] [--out /tmp/bp_audio.wav] [--program 23]

Timeline (s): 0-2 silence, 2-4.5 slot 1 A3, 4.5-6 silence, 6-8.5 slot 2 E4, 8.5-10 silence, 10-13 both, 13-15
silence. Prints per section: rms L / R in dBFS, peak, the strongest spectral line.
"""
import argparse, os, subprocess, sys, time, wave
import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import buslib  # noqa: E402

SECTIONS = [("silence", 0.3, 1.9), ("slot 1 A3 (220 Hz)", 2.5, 4.3), ("silence", 4.8, 5.9),
            ("slot 2 E4 (329.6 Hz)", 6.5, 8.3), ("silence", 8.8, 9.9), ("both", 10.5, 12.8), ("silence", 13.3, 14.8)]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--port", default="/dev/serial/by-id/usb-TouchSynth_TouchSynth_Poly_7CA5ABCDE6CBBE59-if02")
    ap.add_argument("--out", default="/tmp/bp_audio.wav")
    ap.add_argument("--program", type=int, default=23)
    ap.add_argument("--rate", type=int, default=48000)
    a = ap.parse_args()
    b = buslib.Bench(a.port)
    print("status:", {k: v for k, v in b.status().items() if k in ("enum", "cards", "nrst", "card")})
    b.voices(2, 1)                                          # V_PARTS: channel k -> voice k
    b.events(0xC0, a.program)
    b.events(0xC1, a.program)
    time.sleep(0.5)
    rec = subprocess.Popen(["arecord", "-q", "-D", "hw:U192k", "-f", "S32_LE", "-c", "2", "-r", str(a.rate), "-d",
                            "15", a.out])
    while not os.path.exists(a.out) or os.path.getsize(a.out) < 44 + 8 * 4800:   # the device starts late (~2 s):
        time.sleep(0.002)                                   # the timeline begins with the first 0.1 s of audio
    t0 = time.time() - 0.1

    def at(t):
        while time.time() - t0 < t:
            time.sleep(0.005)

    at(2.0); b.events(0x90, 57, 100)
    at(4.5); b.events(0x80, 57, 0)
    at(6.0); b.events(0x91, 64, 100)
    at(8.5); b.events(0x81, 64, 0)
    at(10.0); b.events(0x90, 57, 100); b.events(0x91, 64, 100)
    at(13.0); b.events(0x80, 57, 0); b.events(0x81, 64, 0)
    rec.wait()
    b.voices(1, 0)
    w = wave.open(a.out)
    fs = w.getframerate()
    x = np.frombuffer(w.readframes(w.getnframes()), dtype="<i4").reshape(-1, 2) / 2.0 ** 31
    print(f"{a.out}: {len(x) / fs:.1f} s at {fs} Hz")
    for name, t1, t2 in SECTIONS:
        seg = x[int(t1 * fs):int(t2 * fs)]
        r = np.sqrt(np.mean((seg - seg.mean(0)) ** 2, 0))
        pk = np.max(np.abs(seg), 0)
        m = seg[:, 0] + seg[:, 1]
        sp = np.abs(np.fft.rfft((m - m.mean()) * np.hanning(len(m))))
        f = np.fft.rfftfreq(len(m), 1 / fs)
        k = np.argmax(sp[f > 40]) + np.searchsorted(f, 40, side="right")
        db = lambda v: 20 * np.log10(max(v, 1e-9))
        print(f"{name:<22} L {db(r[0]):6.1f} dBFS  R {db(r[1]):6.1f} dBFS  peak {db(pk.max()):6.1f} dBFS  "
              f"L-R {db(r[0]) - db(r[1]):+5.1f} dB  line {f[k]:7.1f} Hz")


if __name__ == "__main__":
    main()
