#!/usr/bin/env python3
"""An original piece in the manner of late-70s / early-80s electronic music (the French space-synth records and the
German robot-pop ones: string machine, sequencer sweeps, theremin lead, rhythm machine, octave bass), for the eight
cards -> an event file for bp_play.py. A minor, 110 bpm, about 100 s.

    python3 synthpop_events.py [--out synthpop.json]

Parts mode (channel k -> card k+1). Cards: 1 sequencer (arpseq_dac), 2 wind (wind_dac) then kick and electronic toms
(kick_dac: the modal membrane higher up is a tom), 3 snare / hats (kit_dac; wind in the breakdown), 4-6 string
machine (solina_dac), 7 square bass (sqbass_dac), 8 lead: theremin-like (ether_dac), in the middle part a pulse lead
(pulse_dac).
  1-8    wind sweeping across, the string machine swelling in (Am F C G), its filters drifting (a slow phaser-like
         movement, each card at its own phase); the theremin enters at bar 5, gliding
  9-16   the sequencer: 16ths, root / octave / fifth, the filter opening and the resonance rising over eight bars;
         the octave bass from bar 13
  17-24  the rhythm machine (kick, snare, 16th hats), the bass in 16ths, the theremin theme
  25-32  robot section: Dm Am F E, the pulse lead in clipped 8ths, tom fills
  33-36  breakdown: the sequencer alone with the strings, its filter dipping and rising, the sea (noise) on card 3
  37-44  finale: everything, the theremin theme an octave up
  45-47  the last A minor, the sequencer's filter closing, faded out
"""
import argparse, json, math, random

BPM = 110
Q = 60 / BPM
BAR = 4 * Q
S16 = Q / 4
P = dict(wind_dac=25, kick_dac=32, kit_dac=33, solina_dac=39, ether_dac=40, arpseq_dac=41, sqbass_dac=42,
         pulse_dac=43)
ev = []
rnd = random.Random(11)


def t_of(bar, beat=0.0):
    return (bar - 1) * BAR + beat * Q


def prog(ch, t, name):
    ev.append((t, 0, [0xC0 | ch, P[name]]))


def cc(ch, t, num, v):
    ev.append((t, 1, [0xB0 | ch, num, int(max(0, min(127, round(v))))]))


def note(ch, t, dur, n, v):
    ev.append((t, 3, [0x90 | ch, n, int(max(1, min(127, round(v))))]))
    ev.append((t + dur, 2, [0x80 | ch, n, 0]))


def ramp(ch, t0, t1, num, fn, step=0.04):
    k = max(1, int((t1 - t0) / step))
    for i in range(k + 1):
        cc(ch, t0 + i / k * (t1 - t0), num, fn(i / k))


# chords: (root for the sequencer / bass, third in semitones, string voicing)
C = {"Am": (45, 3, (57, 60, 64)), "F": (41, 4, (57, 60, 65)), "C": (48, 4, (55, 60, 64)), "G": (43, 4, (55, 59, 62)),
     "Dm": (38, 3, (57, 62, 65)), "E": (40, 4, (56, 59, 64))}
A_LOOP = ["Am", "F", "C", "G"]
B_LOOP = ["Dm", "Am", "F", "E"]


def strings(bar, chord, bars=1, vel=70):
    for k, n in zip((3, 4, 5), C[chord][2]):
        note(k, t_of(bar), bars * BAR - 0.08, n, vel)


def drift(t0, t1, centre=88, depth=7):            # the string machine's slow filter movement, per card its phase
    for i, k in enumerate((3, 4, 5)):
        ramp(k, t0, t1, 74, lambda x, i=i: centre + depth * math.sin(2 * math.pi * ((t1 - t0) * x / 7.0 + i / 3)),
             step=0.12)


def seq_bar(bar, chord, vel=1.0, octave=12):
    r, third, _ = C[chord]
    pat = [0, 12, 7, 12, third, 12, 7, 12, 0, 12, 7, 12, third + 12, 12, 7, 19]
    for s, o in enumerate(pat):
        v = (96 if s % 4 == 0 else 70) + rnd.uniform(-4, 4)
        note(0, t_of(bar) + s * S16, S16 * 0.8, r + octave + o, v * vel)


def bass_bar(bar, chord, sixteenths):
    r = 28 + (C[chord][0] - 28) % 12                          # roots E1...D#2
    if sixteenths:
        for s in range(16):
            n = r + (12 if s % 4 == 2 else 0)
            note(6, t_of(bar) + s * S16, S16 * 0.7, n, 100 if s % 4 == 0 else 78)
    else:
        for s in range(8):
            note(6, t_of(bar, s / 2), Q / 2 * 0.8, r + 12 * (s % 2), 92 if s % 2 == 0 else 74)


def drums_bar(bar, fill=False):
    for s in (0, 8, 10):
        if not (fill and s >= 12):
            note(1, t_of(bar) + s * S16, 0.08, 33, 118 if s != 10 else 95)
    if fill:                                       # electronic toms on the modal membrane, high -> low
        for s, n in ((12, 52), (13, 50), (14, 45), (15, 40)):
            note(1, t_of(bar) + s * S16, 0.08, n, 105)
    for s in range(16):
        t = t_of(bar) + s * S16
        if s in (4, 12):
            note(2, t, 0.14, 62, 112 + rnd.uniform(-3, 3))
        else:
            note(2, t, 0.025, 101, (62 if s % 2 == 0 else 34) + rnd.uniform(-4, 4))


THEME = [(1, 0, 2, 76), (1, 2, 2, 81), (2, 0, 1, 79), (2, 1, 1, 77), (2, 2, 2, 76), (3, 0, 3, 72), (3, 3, 1, 74),
         (4, 0, 2, 76), (4, 2, 1, 74), (4, 3, 1, 71), (5, 0, 2, 69), (5, 2, 2, 72), (6, 0, 3, 77), (6, 3, 1, 76),
         (7, 0, 2, 79), (7, 2, 1, 76), (7, 3, 1, 72), (8, 0, 4, 74)]


def theme(bar0, octave=0, vel=1.0):
    for j, (b, beat, dur, n) in enumerate(THEME):          # legato (overlapping by 60 ms): the lead glides
        d = dur * Q + (0.06 if j < len(THEME) - 1 else -0.15)
        note(7, t_of(bar0 + b - 1, beat), d, n + 12 * octave, (95 if beat == 0 else 82) * vel)


ROBOT = {"Dm": [74, None, 77, 81, None, 77, 74, None], "Am": [72, None, 76, 81, None, 76, 72, None],
         "F": [77, None, 81, 84, None, 81, 77, None], "E": [76, None, 80, 83, None, 80, 76, 74]}

# ------------------------------------------------------------------ 1-8
note(1, 0.0, t_of(9) - 0.3, 60, 100)                                         # wind across the field
ramp(1, 0, t_of(9) - 0.3, 74, lambda x: 50 + 25 * math.sin(math.pi * x) + 8 * math.sin(5 * math.pi * x))
ramp(1, 0, t_of(9) - 0.3, 10, lambda x: 64 - 56 * math.cos(2 * math.pi * x * 2), step=0.06)
ramp(1, 0, t_of(9) - 0.3, 11, lambda x: 127 * min(1.0, 4 * x, 2.5 * (1 - x)) ** 0.6)
for k, pan in zip((3, 4, 5), (28, 64, 100)):
    cc(k, 0, 10, pan)
    cc(k, 0, 11, 0)
    ramp(k, 0, t_of(4), 11, lambda x: 115 * x ** 0.7, step=0.08)
for i, ch in enumerate(A_LOOP):
    strings(1 + 2 * i, ch, bars=2)
drift(0, t_of(17))
cc(7, 0, 10, 64)
for b, n, d in ((5, 69, 2), (7, 72, 1), (8, 71, 1)):                         # the theremin enters, gliding
    note(7, t_of(b), d * BAR + 0.06, n, 85)
cc(0, 0, 10, 64)

# ------------------------------------------------------------------ 9-16
for i, bar in enumerate(range(9, 17)):
    ch = A_LOOP[i % 4]
    seq_bar(bar, ch, 0.9)
    strings(bar, ch, vel=62)
    if bar >= 13:
        bass_bar(bar, ch, False)
cc(0, t_of(9) - 0.02, 74, 20)
ramp(0, t_of(9), t_of(17), 74, lambda x: 20 + 55 * x ** 1.3)                # the sequencer sweep opens ...
ramp(0, t_of(9), t_of(17), 71, lambda x: 55 + 30 * x, step=0.2)              # ... and sings
ramp(0, t_of(9), t_of(17), 10, lambda x: 64 + 30 * math.sin(2 * math.pi * x * 2), step=0.1)
cc(6, t_of(13) - 0.02, 10, 64)
for b, n, d in ((9, 76, 2), (11, 74, 1), (12, 72, 1), (13, 69, 2), (15, 71, 1), (16, 74, 1)):
    note(7, t_of(b), d * BAR + 0.06, n, 80)
prog(1, t_of(16, 3.8), "kick_dac")
cc(1, t_of(16, 3.85), 10, 64)
cc(1, t_of(16, 3.85), 11, 127)
cc(2, t_of(16, 3.85), 10, 64)

# ------------------------------------------------------------------ 17-24
theme(17)
for i, bar in enumerate(range(17, 25)):
    ch = A_LOOP[i % 4]
    seq_bar(bar, ch, 0.8)
    strings(bar, ch, vel=60)
    bass_bar(bar, ch, True)
    drums_bar(bar, fill=(bar == 24))
ramp(0, t_of(17), t_of(25), 74, lambda x: 75 - 20 * math.sin(math.pi * x))
drift(t_of(17), t_of(25), 85, 6)
prog(7, t_of(24, 3.9), "pulse_dac")

# ------------------------------------------------------------------ 25-32 robot section
for i, bar in enumerate(range(25, 33)):
    ch = B_LOOP[i % 4]
    seq_bar(bar, ch, 0.7)
    for k, n in zip((3, 4, 5), C[ch][2]):                                     # strings: offbeat stabs
        for b in (0.5, 1.5, 2.5, 3.5):
            note(k, t_of(bar, b), Q / 2 * 0.5, n, 66)
    bass_bar(bar, ch, True)
    drums_bar(bar, fill=(bar in (28, 32)))
    for s, n in enumerate(ROBOT[ch]):
        if n:
            note(7, t_of(bar, s / 2), Q / 2 * 0.55, n + (12 if bar >= 29 else 0), 100 if s % 2 == 0 else 85)
for k in (3, 4, 5):
    cc(k, t_of(25) - 0.02, 74, 80)
ramp(0, t_of(25), t_of(33), 74, lambda x: 50 + 15 * math.sin(2 * math.pi * x * 4), step=0.05)
prog(7, t_of(32, 3.9), "ether_dac")

# ------------------------------------------------------------------ 33-36 breakdown
prog(2, t_of(32, 3.9), "wind_dac")
note(2, t_of(33), 4 * BAR - 0.2, 60, 100)
ramp(2, t_of(33), t_of(37) - 0.2, 74, lambda x: 48 + 22 * math.sin(math.pi * x * 2) ** 2)
ramp(2, t_of(33), t_of(37) - 0.2, 10, lambda x: 64 + 50 * math.sin(2 * math.pi * x * 1.5), step=0.06)
ramp(2, t_of(33), t_of(37) - 0.2, 11, lambda x: 110 * math.sin(math.pi * x) ** 0.5)
for i, bar in enumerate(range(33, 37)):
    ch = B_LOOP[i]
    seq_bar(bar, ch, 0.9)
    strings(bar, ch, vel=70)
ramp(0, t_of(33), t_of(37), 74, lambda x: 60 - 40 * math.sin(math.pi * x) ** 0.8 + 15 * x)
ramp(0, t_of(33), t_of(37), 71, lambda x: 85 + 10 * math.sin(math.pi * x), step=0.2)
drift(t_of(33), t_of(37), 88, 8)
note(7, t_of(35), 2 * BAR - 0.1, 76, 80)                                     # the theremin, alone, high
prog(2, t_of(36, 3.85), "kit_dac")
cc(2, t_of(36, 3.9), 10, 64)
cc(2, t_of(36, 3.9), 11, 127)

# ------------------------------------------------------------------ 37-44 finale
theme(37, octave=1, vel=1.05)
for i, bar in enumerate(range(37, 45)):
    ch = A_LOOP[i % 4]
    seq_bar(bar, ch, 0.9)
    strings(bar, ch, vel=68)
    bass_bar(bar, ch, True)
    drums_bar(bar, fill=(bar in (40, 44)))
ramp(0, t_of(37), t_of(45), 74, lambda x: 72 + 8 * math.sin(2 * math.pi * x * 2), step=0.08)
drift(t_of(37), t_of(45), 88, 7)

# ------------------------------------------------------------------ 45-47 the end
strings(45, "Am", bars=3, vel=75)
note(6, t_of(45), 3 * BAR - 0.3, 33, 95)
note(7, t_of(45), 3 * BAR - 0.3, 81, 85)
for s in range(48):
    note(0, t_of(45) + s * S16, S16 * 0.8, 57 + [0, 12, 7, 12][s % 4], 80)
ramp(0, t_of(45), t_of(48), 74, lambda x: 72 - 50 * x)
for k in range(8):
    ramp(k, t_of(46), t_of(48) - 0.3, 11, lambda x: 127 * (1 - x) ** 1.5, step=0.06)
t_fin = t_of(48) + 0.3
for k in range(8):
    cc(k, t_fin, 11, 127)
    cc(k, t_fin, 10, 64)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default="synthpop.json")
    a = ap.parse_args()
    programs = ["arpseq_dac", "wind_dac", "kit_dac", "solina_dac", "solina_dac", "solina_dac", "sqbass_dac",
                "ether_dac"]
    pans = [64, 64, 64, 28, 64, 100, 64, 64]
    by_ms = {}
    for t, o, m in sorted(ev, key=lambda e: (e[0], e[1])):
        by_ms.setdefault(int(round(max(0.0, t) * 1000)), []).append((o, m))
    events = [[ms, sum((m for _, m in sorted(by_ms[ms], key=lambda e: e[0])), [])] for ms in sorted(by_ms)]
    d = dict(title="Synth-pop for eight cards", poly=False, programs=[P[p] for p in programs], pans=pans,
             events=events, length_ms=events[-1][0])
    json.dump(d, open(a.out, "w"))
    n_msg = sum(1 for _, m in events for b in m if b & 0x80)
    print(f"{a.out}: {len(events)} event times, {n_msg} messages, {d['length_ms'] / 1000:.1f} s")


if __name__ == "__main__":
    main()
