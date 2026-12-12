#!/usr/bin/env python3
""""Nachtfahrt": an original piece of cinematic Berlin-school electronic music for the eight cards -> an event file
for bp_play.py. C minor, modulating up a whole step to D minor for the climax; 96 bpm (a bar = 2.5 s), 56 bars,
about 141 s.

    python3 berlin_events.py [--out berlin.json]

Parts mode (channel k -> card k+1). Cards: 1 sequencer A (arpseq_dac, 16 steps, left), 2 sequencer B (arpseq_dac,
a 13-step loop an octave higher, right: it slides three 16ths against the bar every bar, so the two patterns meet
in a new place each time), 3 deep bass ostinato (moog_bass), 4-6 string pad (strings_dac, one voice each, spread
left / centre / right), 7 wind (wind_dac) at the beginning, the breakdown and the end, a soft kick pulse and toms
(kick_dac) in between, 8 church bell tolls (bell_dac) in the intro, then the lead (moog_lead, glide, legato).
The filter sweeps of the two sequencers (CC 74 cutoff, CC 71 resonance) carry the piece: they open, dip and rise
over eight bars at a time, in counter-motion to each other.
  1-8    Emergence: wind, bell tolls, the strings fading in, dark (Cm  Abmaj7  Fm9  Gsus G). Sequencer A from bar 3
         with only a few of its 16 steps; a step is added every bar or so, the filter barely open
  9-16   Departure: the bass ostinato in 8ths, sequencer B enters (13 steps), accents in threes crossing the
         bar line; the long sweep: A's cutoff and resonance rise over eight bars (Cm  Ab  Eb  Bbsus Bb)
  17-24  Drift: the bass gallops in 16ths, a soft kick pulse; A's filter dips while B's opens; the pattern
         mutates (two steps change notes) (Fm  Dbmaj7  Ab  Gsus G)
  25-32  The lead enters (moog_lead, scooped in): the theme, eight bars (Cm  Ab  Eb  Bb G)
  33-36  Breakdown: bass and drums gone, sequencer A thinned out, its resonance swept up to the edge of
         whistling while B closes; a noise riser; Abmaj7  Bbmaj7  Asus A slides the music up a step into
  37-48  Climax in D minor: everything, the theme a whole step higher (Dm  Bb  F  C A), then four bars that reach
         the top of the melody (Gm  Bb  Asus A), toms at the turns
  49-56  Release: the lead falls back through the theme's opening, the sequencers drop their steps one by one
         while their filters close, the bass thins to long notes, the wind returns (Dm  Bbmaj7  Gm9  Dm9),
         the last chord faded out

Composed by Claude Opus 5.5 (Anthropic) from tools/compose_brief.md (2026-12-12).
"""
import argparse, json, math, random

BPM = 96
Q = 60 / BPM
BAR = 4 * Q
S16 = Q / 4
P = dict(moog_bass=17, moog_lead=18, wind_dac=25, strings_dac=26, bell_dac=31, kick_dac=32, arpseq_dac=41)
ev = []
rnd = random.Random(1979)
SEQA, SEQB, BASS, STR1, STR2, STR3, PERC, LEAD = range(8)
STRINGS = (STR1, STR2, STR3)


def t_of(bar, beat=0.0):
    return (bar - 1) * BAR + beat * Q


def prog(ch, t, name):
    ev.append((t, 0, [0xC0 | ch, P[name]]))


def cc(ch, t, num, v):
    ev.append((t, 1, [0xB0 | ch, num, int(max(0, min(127, round(v))))]))


def bend(ch, t, v):                     # -1...+1 = +-2 semitones
    b = int(max(0, min(16383, round(8192 + v * 8191))))
    ev.append((t, 1, [0xE0 | ch, b & 127, b >> 7]))


def note(ch, t, dur, n, v):
    ev.append((t, 3, [0x90 | ch, n, int(max(1, min(127, round(v))))]))
    ev.append((t + dur, 2, [0x80 | ch, n, 0]))


def ramp(ch, t0, t1, num, fn, step=0.05):
    k = max(1, int((t1 - t0) / step))
    for i in range(k + 1):
        cc(ch, t0 + i / k * (t1 - t0), num, fn(i / k))


def smooth(x):                          # 0...1 -> 0...1, eased at both ends
    return 0.5 - 0.5 * math.cos(math.pi * max(0.0, min(1.0, x)))


# ------------------------------------------------------------------ harmony
# sequencer interval sets (index 0..5 of a pattern step -> semitones above the root)
MIN, MAJ, MAJ7 = [0, 7, 12, 15, 19, 24], [0, 7, 12, 16, 19, 24], [0, 7, 11, 12, 16, 19]
MIN9, SUS4 = [0, 7, 12, 15, 19, 26], [0, 7, 12, 17, 19, 24]
CH = {  # name: (pitch class of the root, sequencer intervals, string voicing)
    "Cm": (0, MIN, (55, 60, 63)), "Ab": (8, MAJ, (56, 60, 63)), "Abmaj7": (8, MAJ7, (56, 60, 67)),
    "Fm9": (5, MIN9, (56, 63, 67)), "Fm": (5, MIN, (56, 60, 65)), "Gsus": (7, SUS4, (55, 60, 67)),
    "G": (7, MAJ, (55, 59, 67)), "Eb": (3, MAJ, (55, 58, 63)), "Bbsus": (10, SUS4, (53, 58, 63)),
    "Bb": (10, MAJ, (53, 58, 62)), "Dbmaj7": (1, MAJ7, (56, 60, 65)), "Bbmaj7": (10, MAJ7, (57, 62, 65)),
    "Asus": (9, SUS4, (57, 62, 64)), "A": (9, MAJ, (57, 61, 64)), "Dm": (2, MIN, (57, 62, 65)),
    "Bb_hi": (10, MAJ, (58, 62, 65)), "F": (5, MAJ, (57, 60, 65)), "C": (0, MAJ, (55, 60, 64)),
    "Gm": (7, MIN, (58, 62, 67)), "Gm9": (7, MIN9, (58, 62, 69)), "Dm9": (2, MIN9, (53, 57, 64)),
}
TL = [(1, 3, "Cm"), (3, 5, "Abmaj7"), (5, 7, "Fm9"), (7, 8, "Gsus"), (8, 9, "G"),
      (9, 11, "Cm"), (11, 13, "Ab"), (13, 15, "Eb"), (15, 16, "Bbsus"), (16, 17, "Bb"),
      (17, 19, "Fm"), (19, 21, "Dbmaj7"), (21, 23, "Ab"), (23, 24, "Gsus"), (24, 25, "G"),
      (25, 27, "Cm"), (27, 29, "Ab"), (29, 31, "Eb"), (31, 32, "Bb"), (32, 33, "G"),
      (33, 35, "Abmaj7"), (35, 36, "Bbmaj7"), (36, 36.5, "Asus"), (36.5, 37, "A"),
      (37, 39, "Dm"), (39, 41, "Bb_hi"), (41, 43, "F"), (43, 44, "C"), (44, 45, "A"),
      (45, 46, "Gm"), (46, 47, "Bb_hi"), (47, 48, "Asus"), (48, 49, "A"),
      (49, 51, "Dm"), (51, 53, "Bbmaj7"), (53, 55, "Gm9"), (55, 57, "Dm9")]
END_BAR = 57


def chord_at(bar_pos):
    for b0, b1, name in TL:
        if b0 <= bar_pos + 1e-6 < b1:
            return name
    return TL[-1][2]


def bass_root(name):                    # A1 (33) ... G#2 (44)
    return 33 + (CH[name][0] - 9) % 12


# ------------------------------------------------------------------ sequencers
PAT_A = [0, 2, 1, 3, 2, 1, 4, 2, 0, 2, 1, 3, 5, 4, 2, 1]
PAT_A2 = [0, 2, 1, 3, 2, 1, 5, 2, 0, 2, 1, 4, 5, 3, 2, 1]          # the mutation from bar 17 on
ORDER_A = [0, 8, 6, 12, 3, 10, 14, 4, 2, 11, 7, 15, 9, 5, 13, 1]   # steps switched on in this order (off: reversed)
PAT_B = [2, None, 4, 3, None, 2, 4, None, 3, 1, None, 4, 3]       # 13 steps
PAT_B2 = [2, 4, 4, 3, 1, 2, 4, 3, 3, 1, 2, 4, 3]                  # climax: the rests filled
ORDER_B = [0, 2, 3, 5, 6, 8, 9, 11, 12, 1, 4, 7, 10]


def density_a(bar):
    if bar < 13:
        return min(16, 3 + int((bar - 3) * 1.4))
    if 33 <= bar <= 36:
        return [12, 10, 9, 11][bar - 33]
    if bar >= 49:
        return max(2, 16 - int((bar - 48) * 1.8))
    return 16


def density_b(bar):
    if bar >= 49:
        return max(2, 13 - int((bar - 48) * 1.5))
    return 13


def accent_a(g, bar):                   # g: global 16th step; accents move against the bar
    if bar < 9:
        return g % 8 == 0
    if bar < 17 or 37 <= bar < 49:
        return g % 3 == 0               # threes across the fours: the accent shifts by one step every bar
    if bar < 33:
        return (g + (bar - 17) // 2) % 4 == 0      # fours, displaced by a 16th every two bars
    return g % 5 == 0


def seq_a(bar, vel=1.0):
    pat = PAT_A2 if 17 <= bar < 33 or bar >= 37 else PAT_A
    on = set(ORDER_A[:density_a(bar)])
    for s in range(16):
        if s not in on:
            continue
        g = (bar - 1) * 16 + s
        name = chord_at(bar + s / 16)
        n = bass_root(name) + 12 + CH[name][1][pat[s]]
        v = (104 if accent_a(g, bar) else 70) + rnd.uniform(-5, 5)
        note(SEQA, t_of(bar) + s * S16, S16 * 0.6, n, v * vel)


def seq_b(bar, vel=1.0):
    pat = PAT_B2 if 37 <= bar < 49 else PAT_B
    on = set(ORDER_B[:density_b(bar)])
    for s in range(16):
        g = (bar - 9) * 16 + s          # the 13-step loop runs from bar 9, independent of the bar line
        i = g % 13
        if pat[i] is None or i not in on:
            continue
        name = chord_at(bar + s / 16)
        n = bass_root(name) + 24 + CH[name][1][pat[i]]
        v = (92 if i == 0 else 64) + rnd.uniform(-5, 5)
        note(SEQB, t_of(bar) + s * S16, S16 * 0.55, n, v * vel)


# ------------------------------------------------------------------ bass
def bass_bar(bar, style, vel=1.0):
    t0 = t_of(bar)
    if style == "eighths":
        for s in range(8):
            r = bass_root(chord_at(bar + s / 8))
            note(BASS, t0 + s * Q / 2, Q / 2 * 0.7, r + (12 if s in (3, 7) else 0), (100 if s % 4 == 0 else 80) * vel)
    elif style == "gallop":             # per beat: 8th + two 16ths, the octave on beats 2 and 4
        for b in range(4):
            r = bass_root(chord_at(bar + b / 4))
            for s, v in ((0, 104), (2, 78), (3, 84)):
                n = r + (12 if (b % 2 == 1 and s == 0) else 0)
                note(BASS, t0 + (b * 4 + s) * S16, S16 * (1.4 if s == 0 else 0.7), n, v * vel)
    elif style == "halves":
        for b in (0, 2):
            r = bass_root(chord_at(bar + b / 4))
            note(BASS, t_of(bar, b), 2 * Q - 0.1, r, 92 * vel)


# ------------------------------------------------------------------ strings (merged: one held note per card)
def strings(b0, b1, vel=70):
    cur = [None, None, None]            # (note, start)
    marks = []
    for c0, c1, name in TL:
        if c1 <= b0 or c0 >= b1:
            continue
        marks.append((max(c0, b0), CH[name][2]))
    for start, voicing in marks:
        for k in range(3):
            n = voicing[k]
            if cur[k] and cur[k][0] == n:
                continue
            if cur[k]:
                note(STRINGS[k], t_of(cur[k][1]), t_of(start) - t_of(cur[k][1]) - 0.05, cur[k][0], vel)
            cur[k] = (n, start)
    for k in range(3):
        note(STRINGS[k], t_of(cur[k][1]), t_of(b1) - t_of(cur[k][1]) - 0.08, cur[k][0], vel)


# ------------------------------------------------------------------ lead
THEME = [(1, 0, 2, 67), (1, 2, 1, 70), (1, 3, 1, 72), (2, 0, 3, 75), (2, 3, 1, 74),
         (3, 0, 1.5, 72), (3, 1.5, 0.5, 70), (3, 2, 2, 68), (4, 0, 2, 72), (4, 2, 1, 70), (4, 3, 1, 67),
         (5, 0, 3, 70), (5, 3, 1, 74), (6, 0, 2, 75), (6, 2, 2, 79),
         (7, 0, 1.5, 77), (7, 1.5, 0.5, 75), (7, 2, 2, 74), (8, 0, 3.6, 71)]
PEAK = [(45, 0, 2, 82), (45, 2, 1, 81), (45, 3, 1, 79), (46, 0, 3, 77), (46, 3, 1, 81),
        (47, 0, 4, 86), (48, 0, 2, 85), (48, 2, 1, 81), (48, 3, 1, 85)]
FAREWELL = [(49, 0, 3, 86), (49, 3, 1, 81), (50, 0, 4, 77), (52, 0, 2, 76), (52, 2, 2, 74),
            (53, 0, 2, 69), (53, 2, 1, 72), (53, 3, 1, 74), (54, 0, 4, 77), (55, 0, 7.6, 74)]


def lead(phrase, bar0=1, transpose=0, vel=1.0):
    for j, (b, beat, dur, n) in enumerate(phrase):
        t = t_of(bar0 + b - 1, beat)
        nxt = phrase[j + 1] if j + 1 < len(phrase) else None
        joined = nxt and abs(t_of(bar0 + nxt[0] - 1, nxt[1]) - (t + dur * Q)) < 1e-6
        d = dur * Q + (0.05 if joined else -0.08)          # legato: overlap -> the lead glides into the next note
        note(LEAD, t, d, n + transpose, (96 if beat == 0 else 84) * vel + rnd.uniform(-3, 3))
        if dur >= 2:                                        # vibrato blooms on the long notes
            ramp(LEAD, t + 0.3, t + dur * Q - 0.1, 1, lambda x: 10 + 45 * x ** 1.5, step=0.1)
            cc(LEAD, t + dur * Q + 0.02, 1, 0)


# ================================================================== the piece
# initial controllers
for ch, pan in ((SEQA, 38), (SEQB, 90), (BASS, 64), (STR1, 20), (STR2, 64), (STR3, 108), (PERC, 64), (LEAD, 80)):
    cc(ch, 0, 10, pan)
for k in STRINGS:
    cc(k, 0, 11, 0)

# ------------------------------------------------------------------ 1-8 emergence
note(PERC, 0.0, t_of(8, 3), 57, 100)                                          # wind
ramp(PERC, 0, t_of(8, 3), 74, lambda x: 46 + 26 * math.sin(math.pi * x) + 7 * math.sin(7 * math.pi * x), step=0.06)
ramp(PERC, 0, t_of(8, 3), 71, lambda x: 60 + 30 * math.sin(math.pi * x), step=0.2)
ramp(PERC, 0, t_of(8, 3), 10, lambda x: 64 + 50 * math.sin(2 * math.pi * 1.5 * x), step=0.1)
ramp(PERC, 0, t_of(8, 3), 11, lambda x: 120 * min(1.0, 3 * x, 2.2 * (1 - x)) ** 0.6, step=0.08)
for bar, n, v in ((1, 48, 92), (3, 51, 78), (5, 48, 88), (7, 43, 82)):        # the distant bell
    note(LEAD, t_of(bar), 3.0, n, v)
strings(1, 9, vel=72)
for k in STRINGS:
    ramp(k, 0, t_of(5), 11, lambda x: 118 * x ** 0.7, step=0.1)
for i, k in enumerate(STRINGS):                                                # the pad's slow drift, per card
    ramp(k, 0, t_of(17), 74, lambda x, i=i: 56 + 26 * smooth(x * 1.6)
         + 5 * math.sin(2 * math.pi * (x * 6 + i / 3)), step=0.15)
for bar in range(3, 9):
    seq_a(bar, 0.85)
cc(SEQA, t_of(3) - 0.05, 74, 24)
ramp(SEQA, t_of(3), t_of(9), 74, lambda x: 24 + 22 * smooth(x))
ramp(SEQA, t_of(3), t_of(9), 71, lambda x: 35 + 25 * x, step=0.15)

# ------------------------------------------------------------------ 9-16 departure
for bar in range(9, 17):
    seq_a(bar, 0.9)
    seq_b(bar, 0.85)
    bass_bar(bar, "eighths", 0.9 + 0.1 * (bar - 9) / 7)
strings(9, 17, vel=68)
ramp(SEQA, t_of(9), t_of(17), 74, lambda x: 46 + 36 * x ** 1.4)                # the long sweep ...
ramp(SEQA, t_of(9), t_of(17), 71, lambda x: 60 + 34 * x, step=0.15)            # ... the resonance rising
cc(SEQB, t_of(9) - 0.05, 74, 30)
ramp(SEQB, t_of(9), t_of(17), 74, lambda x: 30 + 28 * smooth(x))
ramp(SEQB, t_of(9), t_of(17), 71, lambda x: 50 + 20 * x, step=0.2)
prog(PERC, t_of(16, 3.4), "kick_dac")
cc(PERC, t_of(16, 3.5), 10, 64)
cc(PERC, t_of(16, 3.5), 11, 127)


# ------------------------------------------------------------------ 17-32 drift, then the lead
def kick_bar(bar, vel, fill=False, beats=(0, 1, 2, 3)):
    for b in beats:
        if fill and b == 3:
            break
        note(PERC, t_of(bar, b), 0.09, 36, vel + (6 if b == 0 else 0))
    if fill:                                                                   # toms, high -> low
        for s, n in ((12, 55), (13, 52), (14, 48), (15, 45)):
            note(PERC, t_of(bar) + s * S16, 0.09, n, vel + 4)


for bar in range(17, 33):
    seq_a(bar, 0.9 if bar < 25 else 0.82)
    seq_b(bar, 0.85 if bar < 25 else 0.75)
    bass_bar(bar, "gallop", 0.95)
    if bar == 32:
        kick_bar(bar, 92, beats=(0, 1))
    else:
        kick_bar(bar, 72 if bar < 25 else 88, fill=(bar == 24))
strings(17, 33, vel=66)
ramp(SEQA, t_of(17), t_of(25), 74, lambda x: 82 - 32 * math.sin(math.pi * x) ** 1.5 - 6 * x)   # A dips ...
ramp(SEQA, t_of(17), t_of(25), 71, lambda x: 94 - 14 * x, step=0.15)
ramp(SEQB, t_of(17), t_of(25), 74, lambda x: 58 + 30 * smooth(x))                               # ... B opens
ramp(SEQB, t_of(17), t_of(25), 71, lambda x: 70 + 22 * smooth(x), step=0.15)
for i, k in enumerate(STRINGS):
    ramp(k, t_of(17), t_of(33), 74, lambda x, i=i: 80 + 6 * math.sin(2 * math.pi * (x * 4 + i / 3)), step=0.15)
# under the lead the sequencers breathe more slowly, in opposite phase
ramp(SEQA, t_of(25), t_of(33), 74, lambda x: 66 + 9 * math.sin(2 * math.pi * x * 1.5), step=0.06)
ramp(SEQA, t_of(25), t_of(33), 71, lambda x: 80, step=0.5)
ramp(SEQB, t_of(25), t_of(33), 74, lambda x: 70 - 10 * math.sin(2 * math.pi * x * 1.5), step=0.06)
ramp(SEQB, t_of(25), t_of(33), 71, lambda x: 88 - 10 * x, step=0.2)
ramp(SEQB, t_of(25), t_of(33), 10, lambda x: 90 - 14 * math.sin(math.pi * x), step=0.12)

prog(LEAD, t_of(20), "moog_lead")
cc(LEAD, t_of(20) + 0.01, 10, 60)
cc(LEAD, t_of(20) + 0.01, 68, 127)                                             # legato: overlapping notes glide
cc(LEAD, t_of(20) + 0.01, 1, 0)
bend(LEAD, t_of(25) - 0.01, -0.5)                                              # a scoop into the first note
for i in range(1, 6):
    bend(LEAD, t_of(25) + i * 0.04, -0.5 + 0.1 * i)
lead(THEME, 25)

# ------------------------------------------------------------------ 33-36 breakdown
prog(PERC, t_of(32, 3.3), "wind_dac")
cc(PERC, t_of(32, 3.4), 11, 0)
for bar in range(33, 37):
    seq_a(bar, 0.95)
    seq_b(bar, 0.8)
strings(33, 37, vel=74)
for i, k in enumerate(STRINGS):
    ramp(k, t_of(33), t_of(37), 74, lambda x, i=i: 78 + 10 * smooth(x) + 4 * math.sin(2 * math.pi * (x * 2 + i / 3)),
         step=0.15)
ramp(SEQA, t_of(33), t_of(37), 74, lambda x: 40 + 56 * smooth(x) ** 1.3, step=0.04)     # closed -> wide open
ramp(SEQA, t_of(33), t_of(37), 71, lambda x: 80 + 24 * math.sin(math.pi * min(1.0, x * 1.15)) ** 2, step=0.1)
ramp(SEQB, t_of(33), t_of(37), 74, lambda x: 72 - 34 * smooth(x * 1.3), step=0.06)      # B closes meanwhile
ramp(SEQB, t_of(33), t_of(37), 71, lambda x: 96, step=0.5)
ramp(SEQB, t_of(33), t_of(37), 10, lambda x: 76 + 40 * math.sin(2 * math.pi * x), step=0.1)
note(PERC, t_of(33), t_of(36, 3) - t_of(33), 60, 100)                         # the riser
ramp(PERC, t_of(33), t_of(36, 3), 74, lambda x: 38 + 62 * x ** 1.6, step=0.06)
ramp(PERC, t_of(33), t_of(36, 3), 71, lambda x: 50 + 50 * x, step=0.15)
ramp(PERC, t_of(33), t_of(36, 3), 11, lambda x: 30 + 97 * x ** 1.2, step=0.08)
ramp(PERC, t_of(33), t_of(36, 3), 10, lambda x: 64 + 50 * math.sin(2 * math.pi * x * 2) * (1 - x), step=0.1)
prog(PERC, t_of(37) - 0.08, "kick_dac")
cc(PERC, t_of(37) - 0.07, 10, 64)
cc(PERC, t_of(37) - 0.07, 11, 127)

# ------------------------------------------------------------------ 37-48 climax, D minor
for bar in range(37, 49):
    seq_a(bar, 1.0)
    seq_b(bar, 0.9)
    bass_bar(bar, "gallop", 1.0)
    if bar == 48:
        kick_bar(bar, 108, beats=(0, 1, 2))
    else:
        kick_bar(bar, 104, fill=(bar in (40, 44, 47)))
strings(37, 49, vel=78)
for i, k in enumerate(STRINGS):
    ramp(k, t_of(37), t_of(49), 74, lambda x, i=i: 92 + 5 * math.sin(2 * math.pi * (x * 3 + i / 3)), step=0.15)
ramp(SEQA, t_of(37), t_of(45), 74, lambda x: 88 - 8 * math.sin(2 * math.pi * x), step=0.05)
ramp(SEQA, t_of(37), t_of(45), 71, lambda x: 84, step=0.5)
ramp(SEQA, t_of(45), t_of(49), 74, lambda x: 88 + 12 * math.sin(math.pi * x * 0.75), step=0.05)  # to the peak
ramp(SEQA, t_of(45), t_of(49), 71, lambda x: 84 + 14 * x, step=0.15)
ramp(SEQB, t_of(37), t_of(49), 74, lambda x: 62 + 22 * smooth(x * 1.2) + 6 * math.sin(2 * math.pi * x * 3), step=0.05)
ramp(SEQB, t_of(37), t_of(49), 71, lambda x: 82 + 8 * x, step=0.2)
ramp(SEQB, t_of(37), t_of(49), 10, lambda x: 90, step=1.0)
lead(THEME, 37, transpose=2, vel=1.08)
lead(PEAK, 1, vel=1.1)

# ------------------------------------------------------------------ 49-56 release
prog(PERC, t_of(48, 3.6), "wind_dac")
cc(PERC, t_of(48, 3.7), 11, 0)
for bar in range(49, 57):
    seq_a(bar, 0.9 - 0.04 * (bar - 49))
    seq_b(bar, 0.8 - 0.04 * (bar - 49))
    if bar < 53:
        bass_bar(bar, "eighths", 0.9 - 0.05 * (bar - 49))
    elif bar < 55:
        bass_bar(bar, "halves", 0.8)
note(BASS, t_of(55), 2 * BAR - 0.4, bass_root("Dm9"), 85)
strings(49, END_BAR, vel=72)
for i, k in enumerate(STRINGS):
    ramp(k, t_of(49), t_of(END_BAR), 74, lambda x, i=i: 90 - 22 * smooth(x) + 4 * math.sin(2 * math.pi * (x * 2 + i / 3)),
         step=0.15)
ramp(SEQA, t_of(49), t_of(END_BAR), 74, lambda x: 94 - 72 * smooth(x), step=0.05)
ramp(SEQA, t_of(49), t_of(END_BAR), 71, lambda x: 96 - 50 * x, step=0.2)
ramp(SEQB, t_of(49), t_of(END_BAR), 74, lambda x: 80 - 50 * smooth(x) ** 0.8, step=0.05)
ramp(SEQB, t_of(49), t_of(END_BAR), 71, lambda x: 90 - 40 * x, step=0.2)
note(PERC, t_of(49), t_of(END_BAR) - 0.3 - t_of(49), 57, 90)                   # the wind returns
ramp(PERC, t_of(49), t_of(END_BAR) - 0.3, 74, lambda x: 60 - 18 * x + 10 * math.sin(3 * math.pi * x), step=0.06)
ramp(PERC, t_of(49), t_of(END_BAR) - 0.3, 71, lambda x: 70, step=1.0)
ramp(PERC, t_of(49), t_of(END_BAR) - 0.3, 10, lambda x: 64 - 54 * math.sin(2 * math.pi * x), step=0.1)
ramp(PERC, t_of(49), t_of(END_BAR) - 0.3, 11, lambda x: 100 * math.sin(math.pi * min(1.0, x * 1.1)) ** 0.7, step=0.08)
lead(FAREWELL, 1, vel=0.95)
for k in range(8):                                                             # the fade (the wind fades itself)
    if k == PERC:
        continue
    ramp(k, t_of(55), t_of(END_BAR) - 0.3, 11, lambda x: (127 if k not in STRINGS else 118) * (1 - x) ** 1.6, step=0.08)
t_fin = t_of(END_BAR) + 0.3
PANS = [38, 90, 64, 20, 64, 108, 64, 60]
for k in range(8):
    cc(k, t_fin, 11, 127)
    cc(k, t_fin, 10, PANS[k])
    cc(k, t_fin, 123, 0)                                                       # all notes off


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default="berlin.json")
    a = ap.parse_args()
    programs = ["arpseq_dac", "arpseq_dac", "moog_bass", "strings_dac", "strings_dac", "strings_dac", "wind_dac",
                "bell_dac"]
    pans = [38, 90, 64, 20, 64, 108, 64, 80]
    latest = {}                         # one value per channel, controller and millisecond: the one written last
    for j, (t, o, m) in enumerate(ev):
        if m[0] & 0xF0 == 0xB0:
            latest[(int(round(max(0.0, t) * 1000)), m[0], m[1])] = j
    keep = [e for j, e in enumerate(ev) if e[2][0] & 0xF0 != 0xB0
            or latest[(int(round(max(0.0, e[0]) * 1000)), e[2][0], e[2][1])] == j]
    by_ms = {}
    for t, o, m in sorted(keep, key=lambda e: (e[0], e[1])):
        by_ms.setdefault(int(round(max(0.0, t) * 1000)), []).append((o, m))
    # bus budget: at most 12 messages per millisecond, the rest moved on by a millisecond (order kept)
    events, carry, last = [], [], -1
    for ms in sorted(by_ms):
        while carry and last + 1 < ms:
            last += 1
            events.append([last, sum(carry[:12], [])])
            carry = carry[12:]
        cur = carry + [m for _, m in by_ms[ms]]
        last = max(ms, last + 1)
        events.append([last, sum(cur[:12], [])])
        carry = cur[12:]
    while carry:
        last += 1
        events.append([last, sum(carry[:12], [])])
        carry = carry[12:]
    d = dict(title="Nachtfahrt (Berlin school) for eight cards", poly=False, programs=[P[p] for p in programs],
             pans=pans, events=events, length_ms=events[-1][0])
    json.dump(d, open(a.out, "w"))
    n_msg = sum(1 for _, m in events for b in m if b & 0x80)
    print(f"{a.out}: {len(events)} event times, {n_msg} messages, {d['length_ms'] / 1000:.1f} s")


if __name__ == "__main__":
    main()
