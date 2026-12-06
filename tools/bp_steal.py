#!/usr/bin/env python3
"""Voice allocation and stealing on the backplane (lab PC; bench_ctrl make BP=1, eight cards, UMC202HD on the line out).

    python3 bp_steal.py [--out /tmp/bp_steal.wav] [--prog 21]

One poly part over the eight cards (midi.md 2: the same note's voice, else the oldest released, else the oldest held
one), program cmp_dac (one DAC saw, no vibrato, sustain 1, release 0.1 s). Notes C4 ... B4: no note's harmonics fall
on another's fundamental, so which notes sound can be read from the spectrum of the line out. Steps:
  A  8 notes held                          -> all 8 sound
  B  2 released, 2 new ones                -> the new ones take the released voices, no held note lost
  C  a 9th note                            -> steals the oldest held note
  D  NOTE_OFF of the stolen note           -> nothing changes
  E  NOTE_ON of a note already held        -> its own voice, nothing lost
  F  another note                          -> steals the oldest held note (the retriggered one counts as new)
  G  all off                               -> silence (no hung note)
  H  a run of 24 overlapping notes, then a cluster of all 12 held -> the last 8 sound; all off -> silence
Each check: the level at each note's fundamental (+-1.5 %) in a 1 s window against its level in step A. Clicks:
the 5-20 kHz energy in 20 ms around each stealing NOTE_ON against the steady state before it.
"""
import argparse, os, subprocess, sys, time, wave
import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import buslib  # noqa: E402

PORT = "/dev/serial/by-id/usb-TouchSynth_TouchSynth_Poly_7CA5ABCDE6CBBE59-if02"
N = list(range(60, 72))                                    # C4 ... B4


def hz(n):
    return 440.0 * 2 ** ((n - 69) / 12)


def bench():
    for i in range(3):
        try:
            return buslib.Bench(PORT)
        except IOError:
            time.sleep(0.5)
    raise IOError("no sync")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default="/tmp/bp_steal.wav")
    ap.add_argument("--prog", type=int, default=21)
    a = ap.parse_args()
    b = bench()
    b.voices(8, 0)                                         # one poly part over the eight cards
    b.events(0xC0, a.prog)
    b.events(0xB0, 10, 64)
    time.sleep(0.5)
    sec = 22
    if os.path.exists(a.out):
        os.remove(a.out)
    rec = subprocess.Popen(["arecord", "-q", "-D", "hw:U192k", "-f", "S32_LE", "-c", "2", "-r", "48000", "-d",
                            str(sec), a.out])
    while not os.path.exists(a.out) or os.path.getsize(a.out) < 44 + 8 * 4800:
        time.sleep(0.002)
    t0 = time.time() - 0.1

    def at(t):
        while time.time() - t0 < t:
            time.sleep(0.001)

    on = lambda n: b.events(0x90, n, 100)
    off = lambda n: b.events(0x80, n, 0)
    checks, steals = [], []
    for i in range(8):                                     # A
        at(0.5 + 0.15 * i); on(N[i])
    checks.append(("A 8 held", 1.8, 2.4, set(N[0:8])))
    at(2.5); off(N[2]); at(2.6); off(N[5])                 # B
    at(3.0); on(N[8]); at(3.1); on(N[9])
    held = {N[0], N[1], N[3], N[4], N[6], N[7], N[8], N[9]}
    checks.append(("B 2 off, 2 new", 3.4, 4.4, set(held)))
    at(4.5); on(N[10]); steals.append(4.5)                 # C: steals N0 (the oldest held)
    held = (held - {N[0]}) | {N[10]}
    checks.append(("C 9th note steals the oldest", 4.8, 5.8, set(held)))
    at(6.0); off(N[0])                                     # D
    checks.append(("D NOTE_OFF of the stolen note", 6.3, 7.3, set(held)))
    at(7.5); on(N[3])                                      # E: N3 again, its own voice
    checks.append(("E same note again", 7.8, 8.8, set(held)))
    at(9.0); on(N[11]); steals.append(9.0)                 # F: steals N1 (N3 now the newest)
    held = (held - {N[1]}) | {N[11]}
    checks.append(("F steals the next oldest", 9.3, 10.3, set(held)))
    at(10.5)
    for n in N:                                            # G
        off(n)
    checks.append(("G all off", 11.0, 12.0, set()))
    rng = np.random.default_rng(1)                         # H: a run, every 0.1 s, each held 0.35 s
    run = [int(x) for x in rng.choice(N, 24)]
    evs = []
    for i, n in enumerate(run):
        evs.append((12.5 + 0.1 * i, 0x90, n))
        evs.append((12.5 + 0.1 * i + 0.35, 0x80, n))
    sounding = {}
    for t, st, n in sorted(evs):
        at(t)
        if st == 0x80 and sounding.get(n, 0) > 1:          # a note struck twice inside its hold: keep it on
            sounding[n] -= 1
            continue
        b.events(st, n, 100 if st == 0x90 else 0)
        sounding[n] = sounding.get(n, 0) + (1 if st == 0x90 else -1)
    for i, n in enumerate(N):                              # the cluster: all 12, 0.12 s apart
        at(15.5 + 0.12 * i); on(n)
        if i >= 8:
            steals.append(15.5 + 0.12 * i)
    checks.append(("H cluster of 12: the last 8 sound", 17.2, 18.2, set(N[4:])))
    at(18.4)
    for n in N:
        off(n)
    checks.append(("H all off", 18.8, 19.8, set()))
    rec.wait()
    st = b.status()
    b.voices(1, 0)

    w = wave.open(a.out)
    fs = w.getframerate()
    x = np.frombuffer(w.readframes(w.getnframes()), dtype="<i4").reshape(-1, 2) / 2.0 ** 31
    m = x.sum(1) - x.sum(1).mean()
    db = lambda v: 20 * np.log10(max(v, 1e-12))

    def levels(t1, t2):
        seg = m[int(t1 * fs):int(t2 * fs)]
        wv = np.hanning(len(seg))
        sp = np.abs(np.fft.rfft(seg * wv)) / (wv.sum() / 2)
        f = np.fft.rfftfreq(len(seg), 1 / fs)
        lv = {n: db(np.sqrt(np.sum(sp[(f > hz(n) * 0.985) & (f < hz(n) * 1.015)] ** 2) / 1.5)) for n in N}
        aud = (f > 20) & (f < 20000)                       # the gates closing leave a DC step that settles over
        return lv, db(np.sqrt(np.sum(sp[aud] ** 2) / 2 / 1.5))   # about 1.5 s below 2 Hz: rms in the audio band

    ref, _ = levels(*checks[0][1:3])
    ref.update({n: ref[N[0]] for n in N[8:]})              # notes not in step A: card levels are within 1 dB
    _, floor = levels(20.5, 21.5)
    ok_all = True
    print(f"{a.out}: {len(x) / fs:.1f} s, peak {db(np.abs(x).max()):.1f} dBFS; silence {floor:.1f} dBFS rms (20 Hz-20 kHz)")
    for name, t1, t2, want in checks:
        lv, rms = levels(t1, t2)
        got = {n for n in N if lv[n] > ref[n] - 10}
        unclear = {n for n in N if ref[n] - 30 < lv[n] <= ref[n] - 10}
        ok = got == want and not unclear
        if not want:
            ok = ok and rms < floor + 6
        ok_all &= ok
        name_n = lambda s: " ".join(["C", "C#", "D", "D#", "E", "F", "F#", "G", "G#", "A", "A#", "B"][n - 60]
                                    for n in sorted(s))
        print(f"  {'PASS' if ok else 'FAIL'} {name:<36} sounding: {name_n(got) or '-':<26} expected: "
              f"{name_n(want) or '-':<26} rms {rms:6.1f} dBFS" + (f"  unclear: {name_n(unclear)}" if unclear else ""))
    from numpy.fft import rfft, irfft                      # clicks: 5-20 kHz band around each steal
    X = rfft(m)
    f = np.fft.rfftfreq(len(m), 1 / fs)
    X[(f < 5000) | (f > 20000)] = 0
    hp = irfft(X, len(m))
    for t, kind in [(3.0, "free voice"), (3.1, "free voice")] + [(t, "steal") for t in steals]:
        i = int(t * fs)
        before = np.sqrt(np.mean(hp[i - int(0.3 * fs):i - int(0.05 * fs)] ** 2))
        burst = np.max([np.sqrt(np.mean(hp[j:j + int(0.005 * fs)] ** 2))
                        for j in range(i - int(0.02 * fs), i + int(0.08 * fs), int(0.0025 * fs))])
        print(f"  {kind:<10} at {t:5.2f} s: 5-20 kHz, highest 5 ms window around it {db(burst) - db(before):+5.1f} dB "
              f"over the 250 ms before")
    print("controller:", {k: st.get(k) for k in ("cards", "tx_over", "fifo_late", "rx_crc", "rx_framing")})
    print("RESULT", "PASS" if ok_all else "FAIL")


if __name__ == "__main__":
    main()
