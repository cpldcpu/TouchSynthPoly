#!/usr/bin/env python3
"""A showcase piece for the eight cards (original, D minor, 100 bpm, about 105 s) -> an event file for bp_play.py.

    python3 showcase_events.py [--out showcase.json]

Parts mode: channel k -> card k+1, each with its own program, pan and controllers; program changes between sections
(each when its card is silent). What it shows, by section (bars of 4/4, 2.4 s):
  1-8    Intro: a modal church bell (card 1) and an FM bell (card 2) answer each other, their pans sweeping in opposite
         directions; filtered DAC noise (card 3) as wind: the cutoff (CC 74) sweeps the resonant filter, the pan
         circles, the level swells (CC 11); an FM gong (card 7); from bar 5 a three-saw string stack (cards 4-6)
         swells in (CC 11) as its filter opens (CC 74).
  9-16   Groove: a modal kick (card 2), noise snare / hi-hat on one card (card 8: the cutoff follows the note), the
         acid bass on the analog filter (card 7: the cutoff and resonance rising over eight bars, accents by
         velocity), an FM electric piano arpeggio (card 3) ping-ponging left / right note by note, the stack (4-6).
  17-24  Lead: a three-oscillator lead (card 5) with glide, a scoop into the first note (pitch bend), vibrato
         deepening on the long notes (mod wheel), a dive at the end (bend); the stack on cards 4 and 6.
  25-28  Filter break: the analog filter alone (see below): wobble bass at four rates, the resonance up to
         self-oscillation and the filter whistling, a pad opening from closed with the resonance up.
  29-32  Breakdown: a timpani roll on the modal bank (card 2) growing from pp to ff, the acid's resonance swept up
         towards self-oscillation, a noise riser (card 8: cutoff, level and pan sweeping), the lead held with full
         vibrato and a bend up into
  33-40  Finale: everything, 16th hats, the lead an octave up from bar 37.
  41-43  The last chord, D major 9: FM bass, FM gong, the stack on four cards with the filters opening, FM and modal
         bells on top, spread across the stereo field, then faded out (CC 11).
Velocities matter throughout (vel_sens presets: level and filter-envelope depth, FM: the modulation index).
"""
import argparse, json, math, random

BPM = 100
Q = 60 / BPM                    # quarter, s
BAR = 4 * Q
S16 = Q / 4
# programs (firmware/voice/tables.h PRESET_NAMES order)
P = dict(kettle=10, moog_lead=18, acid_dac=22, wind_dac=25, bell_dac=31, kick_dac=32, kit_dac=33, stack_dac=34,
         fm_ep=35, fm_bell=36, fm_bass=37, fm_gong=38)

ev = []                         # (t, order, [bytes]); order: 0 program, 1 controller, 2 note off, 3 note on
rnd = random.Random(7)


def t_of(bar, beat=0.0):        # bar from 1, beat in quarters from 0
    return (bar - 1) * BAR + beat * Q


def prog(ch, t, name):
    ev.append((t, 0, [0xC0 | ch, P[name]]))


def cc(ch, t, num, v):
    ev.append((t, 1, [0xB0 | ch, num, int(max(0, min(127, round(v))))]))


def bend(ch, t, v):             # -1...+1 = +-2 semitones
    b = int(max(0, min(16383, round(8192 + v * 8191))))
    ev.append((t, 1, [0xE0 | ch, b & 127, b >> 7]))


def note(ch, t, dur, n, v):
    v = int(max(1, min(127, round(v))))
    ev.append((t, 3, [0x90 | ch, n, v]))
    ev.append((t + dur, 2, [0x80 | ch, n, 0]))


def ramp(ch, t0, t1, fn, step=0.04):
    """fn(x) for x in 0...1 -> (kind, value): sent every step (controllers, bends)."""
    k = max(1, int((t1 - t0) / step))
    for i in range(k + 1):
        x = i / k
        kind, v = fn(x)
        t = t0 + x * (t1 - t0)
        if kind == "bend":
            bend(ch, t, v)
        else:
            cc(ch, t, kind, v)


def lin(a, b):
    return lambda x: a + (b - a) * x


# ------------------------------------------------------------------ harmony
CH = {  # name: (bass root, stack 3 voices, stack 2 voices, arpeggio 8)
    "Dm9": (38, (53, 57, 64), (57, 64), (62, 65, 69, 72, 76, 72, 69, 65)),
    "Bbmaj9": (34, (53, 57, 62), (57, 62), (58, 62, 65, 69, 72, 69, 65, 62)),
    "Gm9": (31, (53, 58, 62), (58, 62), (55, 58, 62, 65, 69, 65, 62, 58)),
    "A7sus": (33, (52, 57, 62), (57, 62), (57, 62, 64, 67, 69, 67, 64, 62)),
    "A7b9": (33, (52, 55, 61), (55, 61), (57, 61, 64, 67, 70, 67, 64, 61)),
}
LOOP = ["Dm9", "Bbmaj9", "Gm9", "A7b9"]

# ------------------------------------------------------------------ 1-8 intro
BELL = [(1, 0, 81, 90), (1, 2, 86, 80), (2, 0, 84, 85), (2, 2.5, 81, 70), (2, 3, 79, 65), (3, 0, 77, 85),
        (3, 3, 76, 70), (4, 0, 74, 95),
        (5, 0, 81, 90), (5, 2, 86, 85), (6, 0, 88, 95), (6, 2.5, 86, 75), (6, 3, 84, 70), (7, 0, 81, 85),
        (7, 2, 79, 75), (8, 0, 81, 100)]
for bar, beat, n, v in BELL:
    t = t_of(bar, beat)
    note(0, t, 1.6, n, v)                                    # modal bell, card 1
    if bar < 8:
        note(1, t + 3 * S16, 1.4, n - 12, v - 25)            # FM bell answers, an octave down, 3/16 later
ramp(0, 0, t_of(9), lambda x: (10, 16 + 96 * x), step=0.1)  # card 1 pans left -> right
ramp(1, 0, t_of(8, 2), lambda x: (10, 112 - 96 * x), step=0.1)   # card 2 right -> left
cc(1, t_of(8, 3), 10, 64)
# wind: one long note, the resonant filter swept, the pan circling, the level swelling in and out
note(2, 0.0, t_of(8, 2), 62, 100)
ramp(2, 0, t_of(8, 2), lambda x: (74, 48 + 30 * math.sin(math.pi * x) + 6 * math.sin(6 * math.pi * x)))
ramp(2, 0, t_of(8, 2), lambda x: (10, 64 + 50 * math.sin(2 * math.pi * x * 3)))
ramp(2, 0, t_of(8, 2), lambda x: (11, 127 * min(1.0, 3 * x, 3 * (1 - x)) ** 0.7))
# FM gong (card 7)
note(6, t_of(1), 3.5, 50, 70)
note(6, t_of(5), 3.5, 50, 95)
# the stack from bar 5: Dm9 swelling in, the filter opening
for k, n in zip((3, 4, 5), CH["Dm9"][1]):
    cc(k, 0, 11, 0)
    note(k, t_of(5), 4 * BAR - 0.3, n, 80)
    ramp(k, t_of(5), t_of(8, 2), lambda x: (11, 20 + 100 * x))
    ramp(k, t_of(5), t_of(9), lambda x: (74, 40 + 30 * math.sin(math.pi * x) + 15 * x))   # ends at 55 (400 Hz)
cc(3, t_of(5) - 0.01, 10, 30)
cc(4, t_of(5) - 0.01, 10, 64)
cc(5, t_of(5) - 0.01, 10, 98)

# program changes for the groove (cards silent by then)
prog(1, t_of(8, 3.6), "kick_dac")
prog(2, t_of(8, 3.6), "fm_ep")
prog(6, t_of(8, 3.6), "acid_dac")
cc(2, t_of(8, 3.7), 11, 127)
for k in (3, 4, 5):
    cc(k, t_of(9) - 0.02, 11, 85)

# ------------------------------------------------------------------ the parts of the groove
ACID = [(0, 1), None, (12, 0), (0, 0), (0, 0), None, (12, 1), (10, 0), (0, 0), (0, 0), (15, 1), (0, 0), (12, 0),
        None, (7, 0), (10, 1)]


def acid_bar(bar, root, vel=1.0):
    for s, st in enumerate(ACID):
        if st:
            off, acc = st
            note(6, t_of(bar) + s * S16, S16 * 0.8, root + off, (112 if acc else 78) * vel)


def kick_bar(bar, fill=False):
    for b in range(4):
        note(1, t_of(bar, b), 0.1, 31, 120)
    if fill:
        note(1, t_of(bar) + 14 * S16, 0.1, 31, 95)


def kit_bar(bar, sixteenths=False):
    for s in range(16):
        t = t_of(bar) + s * S16
        if s in (4, 12):
            note(7, t, 0.15, 60, 112 + rnd.uniform(-4, 4))                    # snare: cutoff 2 kHz
        elif s % 2 == 0:
            note(7, t, 0.03 if s % 4 == 0 else 0.07, 100, (45 if s % 4 == 0 else 72) + rnd.uniform(-5, 5))   # hat
        elif sixteenths:
            note(7, t, 0.02, 103, 30 + rnd.uniform(-5, 5))


def arp_bar(bar, chord, vel=1.0):
    a = CH[chord][3]
    for s in range(16):
        t = t_of(bar) + s * S16
        cc(2, t - 0.005, 10, 22 if s % 2 == 0 else 106)                      # ping-pong, note by note
        v = (92 if s % 4 == 0 else 62) + rnd.uniform(-6, 6)
        note(2, t, S16 * 0.9, a[s % 8], v * vel)


def stack_bar(bar, chord, cards=(3, 4, 5), split=False):
    voices = CH[chord][1] if len(cards) == 3 else CH[chord][2]
    if split:                                                                 # sus4 -> 7b9 in the bar
        v2 = CH["A7b9"][1] if len(cards) == 3 else CH["A7b9"][2]
        for k, n, n2 in zip(cards, voices, v2):
            note(k, t_of(bar), 2 * Q - 0.05, n, 70)
            note(k, t_of(bar, 2), 2 * Q - 0.05, n2, 75)
    else:
        for k, n in zip(cards, voices):
            note(k, t_of(bar), BAR - 0.05, n, 70)


# ------------------------------------------------------------------ 9-16 groove
for i, bar in enumerate(range(9, 17)):
    ch = LOOP[i % 4]
    kick_bar(bar, fill=(i % 4 == 3))
    kit_bar(bar)
    acid_bar(bar, CH[ch][0])
    arp_bar(bar, ch, 0.85)
    if bar < 16:
        stack_bar(bar, ch)
    else:
        stack_bar(bar, ch, cards=(3, 5))
        note(4, t_of(bar), 2 * Q, CH[ch][1][1], 70)                             # card 5 stops early (the lead next)
ramp(6, t_of(9), t_of(17), lambda x: (74, 28 + 40 * x))                      # acid: the cutoff opens ...
ramp(6, t_of(9), t_of(17), lambda x: (71, 70 + 18 * x), step=0.2)            # ... and the resonance rises
cc(6, t_of(9), 10, 64)
note(0, t_of(9), 2.0, 74, 100)                                                # bell accents
note(0, t_of(13), 2.0, 77, 95)
prog(4, t_of(16, 3.7), "moog_lead")
cc(4, t_of(16, 3.75), 10, 64)
cc(4, t_of(16, 3.75), 11, 110)

# ------------------------------------------------------------------ 17-24 lead
LEAD = [(17, 0, 3, 69), (17, 3, 1, 72), (18, 0, 2, 74), (18, 2, 1, 76), (18, 3, 1, 77), (19, 0, 3, 76),
        (19, 3, 1, 74), (20, 0, 2, 72), (20, 2, 2, 69), (21, 0, 1, 69), (21, 1, 1, 74), (21, 2, 1, 77),
        (21, 3, 1, 81), (22, 0, 2, 79), (22, 2, 1, 77), (22, 3, 1, 76), (23, 0, 2, 77), (23, 2, 1, 76),
        (23, 3, 1, 74), (24, 0, 4, 76)]


def lead(offset_bars=0, octave=0, vel=1.0):
    for bar, beat, dur, n in LEAD:
        b = bar + offset_bars
        t = t_of(b, beat)
        d = dur * Q
        note(4, t, d - 0.02, n + 12 * octave, (100 if beat == 0 else 85) * vel)
        cc(4, t - 0.003, 1, 0)
        if dur >= 2:                                                          # long notes: the vibrato deepens
            ramp(4, t + 0.35, t + d - 0.05, lambda x: (1, 100 * x ** 1.5), step=0.05)
    t0 = t_of(17 + offset_bars)                                               # scoop into the first note
    bend(4, t0 - 0.01, -0.5)
    ramp(4, t0, t0 + 0.3, lambda x: ("bend", -0.5 * (1 - x)), step=0.02)


lead()
t_end = t_of(25)
ramp(4, t_end - 0.7, t_end - 0.05, lambda x: ("bend", -x ** 2), step=0.02)    # dive at the end of bar 24
bend(4, t_end, 0)
for i, bar in enumerate(range(17, 25)):
    ch = LOOP[i % 4]
    kick_bar(bar, fill=(i % 4 == 3))
    kit_bar(bar)
    acid_bar(bar, CH[ch][0])
    arp_bar(bar, ch, 0.8)
    stack_bar(bar, ch, cards=(3, 5))
ramp(6, t_of(17), t_of(25), lambda x: (74, 68 - 25 * x))                     # acid closes again
note(0, t_of(17), 2.0, 81, 95)
note(0, t_of(21), 2.0, 86, 95)

# ------------------------------------------------------------------ 25-28 breakdown
prog(1, t_of(24, 3.8), "kettle")
cc(1, t_of(24, 3.85), 10, 40)
for s in range(16):                                                           # 8ths on D2, pp -> mf
    note(1, t_of(25) + s * 2 * S16, 0.06, 38, 35 + 2 * s)
for s in range(32):                                                           # 16ths A1 / D2, mf -> ff
    note(1, t_of(27) + s * S16, 0.05, 33 if s % 2 else 38, 70 + 50 * s / 31)
for i, bar in enumerate(range(25, 29)):                                       # acid: 8ths, resonance up
    for s in range(0, 16, 2):
        note(6, t_of(bar) + s * S16, S16 * 1.5, 38 if s % 8 else 50, 90 if s % 8 == 0 else 70)
ramp(6, t_of(25), t_of(29), lambda x: (74, 40 + 50 * x ** 1.5))
ramp(6, t_of(25), t_of(29), lambda x: (71, 88 + 10 * x), step=0.2)
ramp(6, t_of(25), t_of(29), lambda x: (10, 64 + 40 * math.sin(2 * math.pi * 2 * x)), step=0.06)
note(4, t_of(25), 2 * BAR - 0.05, 81, 95)                                     # lead: A5 held ...
ramp(4, t_of(25), t_of(27), lambda x: (1, 127 * min(1, 1.5 * x)), step=0.05)
note(4, t_of(27), 2 * BAR - 0.05, 86, 100)                                    # ... D6, swelling, bending up
cc(4, t_of(27) - 0.003, 1, 40)
ramp(4, t_of(27), t_of(29) - 0.6, lambda x: (11, 70 + 57 * x), step=0.05)
ramp(4, t_of(29) - 0.6, t_of(29) - 0.05, lambda x: ("bend", x), step=0.02)
bend(4, t_of(29), 0)
cc(4, t_of(29), 1, 0)
for bar, ch, split in ((25, "Bbmaj9", False), (26, "Bbmaj9", False), (27, "A7sus", False), (28, "A7sus", True)):
    stack_bar(bar, ch, cards=(3, 5), split=split)
    note(0, t_of(bar), 2.0, 74 if bar < 27 else 69, 70 + 10 * (bar - 25))    # bell tolls
for i, bar in enumerate(range(25, 29)):                                       # FM piano: quarters, crescendo
    a = CH["Bbmaj9" if bar < 27 else "A7b9"][3]
    for b in range(4):
        cc(2, t_of(bar, b) - 0.005, 10, 30 + 68 * (b % 2))
        note(2, t_of(bar, b), Q * 0.9, a[(2 * b + i) % 8] + 12, 40 + 18 * i + 4 * b)
for bar in (25, 26):
    kit_bar(bar)
prog(7, t_of(26, 3.8), "wind_dac")                                            # noise riser
note(7, t_of(27), 2 * BAR - 0.1, 62, 110)
ramp(7, t_of(27), t_of(29) - 0.1, lambda x: (74, 45 + 70 * x ** 1.3))
ramp(7, t_of(27), t_of(29) - 0.1, lambda x: (11, 30 + 97 * x))
ramp(7, t_of(27), t_of(29) - 0.1, lambda x: (10, 64 + 60 * math.sin(2 * math.pi * (1 + 3 * x) * x)), step=0.03)

# ------------------------------------------------------------------ 29-36 finale
prog(1, t_of(28, 3.95), "kick_dac")
prog(7, t_of(28, 3.97), "kit_dac")
cc(1, t_of(28, 3.98), 10, 64)
cc(7, t_of(28, 3.98), 10, 64)
cc(7, t_of(28, 3.98), 11, 127)
lead(offset_bars=12, octave=0)
for i, bar in enumerate(range(29, 37)):
    ch = LOOP[i % 4]
    kick_bar(bar, fill=(i % 4 == 3))
    kit_bar(bar, sixteenths=True)
    acid_bar(bar, CH[ch][0], 1.05)
    arp_bar(bar, ch, 1.0)
    stack_bar(bar, ch, cards=(3, 5), split=(ch == "A7b9" and bar == 36))
cc(6, t_of(29), 10, 64)
ramp(6, t_of(29), t_of(37), lambda x: (74, 55 + 25 * math.sin(math.pi * x)))
cc(6, t_of(29), 71, 90)
for bar in (29, 33):
    note(0, t_of(bar), 2.0, 86, 105)
# the lead an octave up in the second half of the repeat (bars 33-36 here, 37-40 after the filter break)
ev[:] = [(t, o, m) if not (o in (2, 3) and m[0] & 15 == 4 and t >= t_of(33) - 0.01 and t < t_of(37))
         else (t, o, [m[0], m[1] + 12, m[2]]) for t, o, m in ev]
t_end = t_of(37)
ramp(4, t_end - 0.7, t_end - 0.05, lambda x: ("bend", -x ** 2 * 0.5), step=0.02)
bend(4, t_end + 0.02, 0)
cc(4, t_end + 0.02, 1, 0)

# ------------------------------------------------------------------ 37-39 the last chord, D major 9
tc = t_of(37)
prog(6, tc - 0.012, "fm_bass")
prog(4, tc - 0.012, "stack_dac")
prog(7, tc - 0.012, "stack_dac")
prog(1, tc - 0.012, "fm_gong")
prog(2, tc - 0.012, "fm_bell")
LAST = [(6, 26, 64, 120), (1, 50, 64, 110), (3, 57, 30, 85), (4, 66, 98, 85), (5, 61, 44, 85), (7, 64, 84, 85),
        (2, 81, 16, 90), (0, 86, 112, 100)]                                   # (card, note, pan, velocity)
for k, n, pan, v in LAST:
    cc(k, tc - 0.008, 10, pan)
    cc(k, tc - 0.008, 11, 127)
    note(k, tc, 3 * BAR - 0.3, n, v)
for k in (3, 4, 5, 7):
    ramp(k, tc, tc + 1.6 * BAR, lambda x: (74, 45 + 50 * x ** 0.8))           # the stack's filters open
for k in range(8):
    ramp(k, tc + 1.4 * BAR, tc + 3 * BAR - 0.3, lambda x: (11, 127 * (1 - x) ** 1.5), step=0.06)
t_fin = tc + 3 * BAR + 0.3
for k in range(8):                                                            # leave the cards as found
    cc(k, t_fin, 11, 127)
    cc(k, t_fin, 1, 0)
    bend(k, t_fin, 0)


# ------------------------------------------------------------------ the filter break (inserted as bars 25-28)
# Everything from the end of bar 24 on moves four bars later; the break fills the gap. The card's analog filter
# (cutoff CC 74, resonance CC 71; 200 = self-oscillation, CC 71 x 2) on its own: the acid bass on one note while the
# cutoff wobbles at 1/4, 1/8, triplet 1/8 and 1/16 notes and the resonance climbs, then a held note with the
# resonance at self-oscillation, the cutoff swept down: the filter whistles by itself. Under it the stack pad (cards
# 4 and 6) opens from closed with the resonance up. Kick and hats keep time.
SHIFT, T_BRK = 4 * BAR, t_of(25) - 0.001
ev[:] = [(t + SHIFT, o, m) if t >= T_BRK or (m[0] & 15 == 1 and o < 2 and t >= t_of(24, 3.5)) else (t, o, m)
         for t, o, m in ev]                               # (and card 2's switch to the timpani, late in bar 24)
bend(4, t_of(25), 0)
for bar in range(25, 29):
    kick_bar(bar)
    for s in range(0, 16, 2):
        note(7, t_of(bar) + s * S16, 0.03 if s % 4 == 0 else 0.07, 100, 40 if s % 4 == 0 else 66)
cc(6, t_of(25) - 0.01, 71, 40)
for i, (bar, per) in enumerate(((25, Q), (26, Q / 2), (27, Q / 3), (28, Q / 4))):
    t0 = t_of(bar)
    n16 = 16 if bar < 28 else 8                                               # bar 28: notes for half the bar
    for s in range(n16):
        note(6, t0 + s * S16, S16 * 0.85, 38, 88)
    end = t0 + (BAR if bar < 28 else 2 * Q)
    ramp(6, t0, end, lambda x, t0=t0, end=end, per=per:
         (74, 38 + 42 * (0.5 - 0.5 * math.cos(2 * math.pi * x * (end - t0) / per))), step=0.015)
    ramp(6, t0, end, lambda x, i=i: (71, 40 + 15 * i + 15 * x), step=0.1)
t0 = t_of(28, 2)                                                              # self-oscillation: the filter whistles
cc(6, t0 - 0.01, 71, 100)
note(6, t0, 2 * Q - 0.05, 38, 60)
ramp(6, t0, t0 + 2 * Q - 0.1, lambda x: (74, 100 - 55 * x ** 0.7), step=0.015)
for k, n in zip((3, 5), CH["Dm9"][2]):                                        # the pad opens
    cc(k, t_of(25) - 0.01, 74, 15)
    cc(k, t_of(25) - 0.01, 71, 75)
    note(k, t_of(25), 4 * BAR - 0.2, n, 75)
    ramp(k, t_of(25), t_of(29) - 0.3, lambda x: (74, 15 + 80 * x ** 1.4), step=0.04)
    cc(k, t_of(29) - 0.05, 74, 55)
    cc(k, t_of(29) - 0.05, 71, 25)
note(0, t_of(25), 2.0, 74, 85)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default="showcase.json")
    a = ap.parse_args()
    first = {}
    for t, o, m in ev:                                     # the programs each card starts with
        if o == 0:
            first.setdefault(m[0] & 15, None)
    programs = ["bell_dac", "fm_bell", "wind_dac", "stack_dac", "stack_dac", "stack_dac", "fm_gong", "kit_dac"]
    pans = [16, 112, 64, 30, 64, 98, 64, 64]
    by_ms = {}
    for t, o, m in sorted(ev, key=lambda e: (e[0], e[1])):
        by_ms.setdefault(int(round(max(0.0, t) * 1000)), []).append((o, m))
    events = []
    for ms in sorted(by_ms):
        msgs = []
        for o, m in sorted(by_ms[ms], key=lambda e: e[0]):
            msgs += m
        events.append([ms, msgs])
    d = dict(title="TouchSynth Poly showcase", poly=False, programs=[P[p] for p in programs], pans=pans,
             events=events, length_ms=events[-1][0])
    json.dump(d, open(a.out, "w"))
    n_msg = sum(1 for _, m in events for b in m if b & 0x80)
    print(f"{a.out}: {len(events)} event times, {n_msg} messages, {d['length_ms'] / 1000:.1f} s; "
          f"peak rate {max(sum(1 for b in m if b & 0x80) for _, m in events)} messages at one time")


if __name__ == "__main__":
    main()
