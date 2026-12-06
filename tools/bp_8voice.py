#!/usr/bin/env python3
"""Eight voices on the backplane (lab PC; bench_ctrl make BP=1, eight cards in slots 1-8, UMC202HD on the line out).

    python3 bp_8voice.py [--out /tmp/bp_8voice.wav] [--port <CDC>]

1. roll call: card k (MIDI channel k, 'V' 8 with V_PARTS) plays one note of the C major scale (lead_dac), one after
   the other, so that every card is heard alone;
2. chords: Cmaj9 - Am9 - Fmaj9 - G13 with eight notes each, the controller's poly allocation over all eight cards
   (moog_open);
3. an arpeggio of eight notes building up to a held chord.
Records 24 s at 48 kHz and prints the level per section (rms, peak; clipping) and the bus counters afterwards.
"""
import argparse, os, subprocess, sys, time, wave
import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import buslib  # noqa: E402

V_PARTS = 1
LEAD_DAC, MOOG_OPEN = 23, 24
SCALE = [48, 50, 52, 53, 55, 57, 59, 60]                   # C3 ... C4, one per card
CHORDS = [[36, 43, 48, 52, 55, 59, 62, 64],                # Cmaj9
          [33, 40, 45, 48, 52, 55, 59, 60],                # Am9
          [29, 36, 41, 45, 48, 52, 55, 57],                # Fmaj9
          [31, 38, 43, 47, 50, 53, 57, 64]]                # G13
ARP = [36, 43, 48, 52, 55, 59, 62, 67]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--port", default="/dev/serial/by-id/usb-TouchSynth_TouchSynth_Poly_7CA5ABCDE6CBBE59-if02")
    ap.add_argument("--out", default="/tmp/bp_8voice.wav")
    ap.add_argument("--sec", type=int, default=24)
    a = ap.parse_args()
    b = buslib.Bench(a.port)
    st = b.status()
    print("cards", st["cards"], "enum", st["enum"])
    b.voices(8, V_PARTS)
    for k in range(8):
        b.events(0xC0 | k, LEAD_DAC)
    time.sleep(0.5)
    rec = subprocess.Popen(["arecord", "-q", "-D", "hw:U192k", "-f", "S32_LE", "-c", "2", "-r", "48000", "-d",
                            str(a.sec), a.out])
    while not os.path.exists(a.out) or os.path.getsize(a.out) < 44 + 8 * 4800:
        time.sleep(0.002)
    t0 = time.time() - 0.1

    def at(t):
        while time.time() - t0 < t:
            time.sleep(0.002)

    marks = []
    for k, n in enumerate(SCALE):                          # 1. roll call
        at(0.5 + 0.6 * k)
        b.events(0x90 | k, n, 100)
        at(1.0 + 0.6 * k)
        b.events(0x80 | k, n, 0)
    marks.append(("roll call (each card alone)", 0.5, 5.3))
    at(5.8)
    b.voices(8, 0)                                         # 2. one poly part over the eight cards
    b.events(0xC0, MOOG_OPEN)
    for i, ch in enumerate(CHORDS):
        t = 6.5 + 2.3 * i
        at(t)
        for n in ch:
            b.events(0x90, n, 100)
        at(t + 2.0)
        for n in ch:
            b.events(0x80, n, 0)
        marks.append((f"chord {i + 1} (8 voices)", t + 0.3, t + 1.9))
    for i, n in enumerate(ARP):                             # 3. arpeggio
        at(16.0 + 0.25 * i)
        b.events(0x90, n, 100)
    at(21.0)
    for n in ARP:
        b.events(0x80, n, 0)
    marks.append(("arpeggio, full chord held", 18.0, 20.9))
    rec.wait()
    c = b.load(False) if hasattr(b, "load") else None
    st = b.status()
    b.voices(1, 0)
    print("controller after:", {k: st[k] for k in ("cards", "tx_over", "fifo_late", "rx_crc", "rx_framing")})
    w = wave.open(a.out)
    fs = w.getframerate()
    x = np.frombuffer(w.readframes(w.getnframes()), dtype="<i4").reshape(-1, 2) / 2.0 ** 31
    db = lambda v: 20 * np.log10(max(v, 1e-9))
    print(f"{a.out}: {len(x) / fs:.1f} s; whole take peak {db(np.abs(x).max()):.1f} dBFS, "
          f"{int((np.abs(x) > 0.999).sum())} clipped samples")
    for name, t1, t2 in marks:
        seg = x[int(t1 * fs):int(t2 * fs)]
        r = np.sqrt(np.mean((seg - seg.mean(0)) ** 2, 0))
        print(f"  {name:<30} rms {db(r[0]):6.1f} / {db(r[1]):6.1f} dBFS, peak {db(np.abs(seg).max()):6.1f} dBFS")
    for k in range(8):                                     # each card's note in the roll call
        seg = x[int((0.6 + 0.6 * k) * fs):int((0.95 + 0.6 * k) * fs)]
        m = seg.sum(1) - seg.sum(1).mean()
        sp = np.abs(np.fft.rfft(m * np.hanning(len(m))))
        f = np.fft.rfftfreq(len(m), 1 / fs)
        lo = np.searchsorted(f, 60)
        print(f"  slot {k + 1}: rms {db(np.sqrt(np.mean(m ** 2)) / 2):6.1f} dBFS, strongest line "
              f"{f[lo + np.argmax(sp[lo:])]:.1f} Hz (note {SCALE[k]}: {440 * 2 ** ((SCALE[k] - 69) / 12):.1f} Hz)")


if __name__ == "__main__":
    main()
