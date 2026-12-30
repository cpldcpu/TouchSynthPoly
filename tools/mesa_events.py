#!/usr/bin/env python3
""""The Ride to Salt Wells" - an original desert-western film score for the eight cards -> an event file for
bp_play.py. D minor (the middle theme in F major, the end in D major), 116 bpm, 4/4, 56 bars and a tail, about 125 s.

    python3 mesa_events.py [--out mesa.json]

One tune (the "call": D D - A, a rising fifth) over one groove (the gallop: long - short short). The bass and the
kick play the same figure; the call returns on the whistle, the guitar, the trumpet's answers, the standoff and the
major-key ending.

Parts mode (channel k -> card k+1). Cards: 1 the whistle (sub_dac, filter opened: a sine voice without its own
glide or vibrato, so that the call is tongued, only chosen pairs slide (CC 68 legato) and the vibrato comes in on
held notes with CC 1), lead of the theme; 2 the trumpet (flugel_dac):
answers, the middle theme, the standoff solo, the finale's second voice; 3 twang guitar (harp_dac, filter raised):
the call low down, then steady 8th arpeggios; 4 church bell (bell_dac) in the intro and the standoff, in between
paraphonic guitar chops (xmstab_dac); 5 strings (xmstr_dac, paraphonic): drone and chords; 6 gallop bass
(moog_bass); 7 kick and toms (kick_dac), at the very end the last bell (bell_dac); 8 the desert wind (wind_dac) in
the intro and at the end, in between snare and hats (kit_dac): the gallop, a clock tick, the roll.

Form (bars):
  1-8    Dawn: wind, open-fifth drone, the bell; the guitar states the call, then the whistle (bars 5-8)
  9-12   Saddle up: guitar arpeggios, bass and kick start the gallop, hats (chops and snare from bar 11), the
         trumpet calls in bar 12
  13-20  Theme A, the whistle alone: Dm | C | Bb | A | Dm | F | Gm A | Dm
  21-28  Theme A': the whistle climbs higher and stops early, the trumpet answers in the gaps and takes over in 28
  29-36  Middle theme, the trumpet: F | C | Gm | Dm | Bb | F | Gm | A; broad backbeat, no gallop hats
  37-44  Standoff: drums stop; bell, heartbeat, clock tick, the trumpet in Dm / Eb / A7b9; snare roll (43-44)
  45-52  Ride out: whistle and trumpet in two parts, the call raised a fifth in bar 49, Eb before the last
         cadence (51), the full gallop, kick on every beat
  53-56  Coda: the call on Bb, on C, arriving in D major; one last "da-da-DUM" (bar 56)
  57-58  The bell once more, the wind dies

Composed by Claude Sonnet 5.6 from tools/compose_brief.md (2026-12-30).
"""
import argparse, json, math, random

BPM = 116
Q = 60 / BPM
BAR = 4 * Q
P = dict(wind_dac=25, harp_dac=30, bell_dac=31, kick_dac=32, kit_dac=33, sub_dac=47, xmstab_dac=48,
         xmstr_dac=49, flugel_dac=54, moog_bass=17)
WHISTLE, TRUMPET, GUITAR, CHOP, STRINGS, BASS, KICK, SNARE = range(8)
PANS = [64, 70, 30, 98, 52, 64, 64, 76]
PROGRAMS = ["sub_dac", "flugel_dac", "harp_dac", "bell_dac", "xmstr_dac", "moog_bass", "kick_dac", "wind_dac"]

ev = []                                        # (t, order, [bytes]); 0 program, 1 controller, 2 off, 3 on
rnd = random.Random(1873)


def t_of(bar, beat=0.0):
    return (bar - 1) * BAR + beat * Q


def prog(ch, t, name):
    ev.append((t, 0, [0xC0 | ch, P[name]]))


def cc(ch, t, num, v):
    ev.append((t, 1, [0xB0 | ch, num, int(max(0, min(127, round(v))))]))


def note(ch, t, dur, n, v):
    ev.append((t, 3, [0x90 | ch, n, int(max(1, min(127, round(v))))]))
    ev.append((t + dur, 2, [0x80 | ch, n, 0]))


def ramp(ch, t0, t1, num, a, b, step=0.08):
    k = max(1, int((t1 - t0) / step))
    for i in range(k + 1):
        cc(ch, t0 + i / k * (t1 - t0), num, a + (b - a) * i / k)


# ------------------------------------------------------------------ harmony
# name: (chop voicing, guitar arpeggio low -> high, bass root, strings (root note, offsets))
CH = {
    "Dm": ((57, 62, 65), (50, 57, 62, 65), 38, (50, 0, 7, 15)),
    "C":  ((55, 60, 64), (48, 55, 60, 64), 36, (48, 0, 7, 16)),
    "Bb": ((58, 62, 65), (46, 53, 58, 62), 34, (46, 0, 7, 16)),
    "A":  ((57, 61, 64), (45, 52, 57, 61), 33, (45, 0, 7, 16)),
    "F":  ((57, 60, 65), (53, 57, 60, 65), 41, (53, 0, 7, 16)),
    "Gm": ((58, 62, 67), (43, 50, 55, 58), 43, (43, 0, 7, 15)),
    "Eb": ((55, 58, 63), (51, 55, 58, 63), 39, (51, 0, 7, 16)),
    "D":  ((57, 62, 66), (50, 57, 62, 66), 38, (50, 0, 7, 16)),
}
A8 = [["Dm"], ["C"], ["Bb"], ["A"], ["Dm"], ["F"], ["Gm", "A"], ["Dm"]]
FORM = {}


def section_chords(first, rows):
    for i, r in enumerate(rows):
        FORM[first + i] = r


section_chords(9, [["Dm"], ["Dm"], ["Bb"], ["A"]])
section_chords(13, A8)
section_chords(21, A8[:7] + [["Dm", "C"]])
section_chords(29, [["F"], ["C"], ["Gm"], ["Dm"], ["Bb"], ["F"], ["Gm"], ["A"]])
section_chords(37, [["Dm"], ["Eb"], ["Dm"], ["Eb"], ["Gm"], ["Bb"], ["A"], ["A"]])
section_chords(45, A8[:6] + [["Eb", "A"], ["Dm"]])
section_chords(53, [["Bb"], ["C"], ["D"]])


def segs(bar):
    """(start beat, length in beats, chord name)"""
    r = FORM[bar]
    L = 4 / len(r)
    return [(i * L, L, c) for i, c in enumerate(r)]


def chord_at(bar, beat):
    r = FORM[bar]
    return r[min(len(r) - 1, int(beat / (4 / len(r))))]


def tune(ch, t, name, voicing_from):
    base = voicing_from[0]
    for k, n in enumerate(voicing_from):
        cc(ch, t + 0.001 * k, 102 + k, 64 + n - base)
    return base


# ------------------------------------------------------------------ setup
for k in range(8):
    cc(k, 0.002 * k, 10, PANS[k])
for k, v in enumerate([76, 116, 90, 112, 0, 112, 122, 0]):
    cc(k, 0.020 + 0.002 * k, 11, v)
cc(WHISTLE, 0.040, 68, 127)
cc(TRUMPET, 0.042, 68, 127)
cc(TRUMPET, 0.044, 74, 80)
cc(GUITAR, 0.046, 74, 60)
cc(GUITAR, 0.048, 71, 52)
cc(WHISTLE, 0.050, 74, 90)                      # sub_dac is a bass patch: open its filter (about 2.5 kHz)
# The expression values below allow for about 3 dB less level than ether_dac (estimated, not measured):
# the whistle should come out about 5 dB under the first take in theme A, 7 dB in the dawn, 3 dB in the ride-out.
cc(WHISTLE, 0.052, 1, 0)


# ------------------------------------------------------------------ melody
# phrases: {bar offset: [(beat, note, length in beats), ...]}
def line(ch, bar0, phrase, vel, slur=True):
    flat = sorted((bar0 + b, beat, n, d) for b, notes in phrase.items() for beat, n, d in notes)
    for j, (bar, beat, n, d) in enumerate(flat):
        joined = False
        if slur and j + 1 < len(flat) and d <= 1.0:
            nb, nbeat, nn, _ = flat[j + 1]
            joined = abs((nb - bar) * 4 + nbeat - beat - d) < 1e-6 and nn != n
        dur = d * Q + 0.03 if joined else max(0.07, d * Q - 0.05)
        accent = 6 if beat == 0 else 0
        note(ch, t_of(bar, beat) + 0.004, dur, n, vel + accent + rnd.uniform(-3, 3))


def whistle(bar0, phrase, vel, slides=(), vib=58):
    """every note tongued, except the (bar offset, beat) in `slides`, which glide into the next one"""
    flat = sorted((b, beat, n, d) for b, notes in phrase.items() for beat, n, d in notes)
    for j, (b, beat, n, d) in enumerate(flat):
        same = j + 1 < len(flat) and flat[j + 1][2] == n
        dur = d * Q + 0.03 if (b, beat) in slides else d * Q - (0.09 if same and d > 0.5 else 0.045)
        t = t_of(bar0 + b, beat) + 0.004
        v = vel + (6 if beat == 0 else 0) - (10 if n >= 84 else 0)        # the top register is held back
        cc(WHISTLE, t - 0.003, 1, 0)
        note(WHISTLE, t, dur, n, v + rnd.uniform(-3, 3))
        if d >= 1.5:                                                      # vibrato only on held notes, late
            ramp(WHISTLE, t + 0.22, t + min(dur - 0.08, 0.75), 1, 0, vib)


def level(ch, bar, v, beat=0.0):
    cc(ch, t_of(bar, beat) - 0.025, 11, v)


CALL = [(0, 74, .75), (.75, 74, .25)]                    # "D D -" (the leap follows)

THEME = {0: CALL + [(1, 81, 2), (3, 79, .5), (3.5, 77, .5)],
         1: [(0, 79, 1.5), (1.5, 76, .5), (2, 72, 1.5)],
         2: CALL + [(1, 77, 1), (2, 82, 1.5), (3.5, 81, .5)],
         3: [(0, 81, 1), (1, 79, .5), (1.5, 77, .5), (2, 76, 1.5)],
         4: CALL + [(1, 81, 2), (3, 82, .5), (3.5, 84, .5)],
         5: [(0, 84, 1.5), (1.5, 81, .5), (2, 77, 1), (3, 81, 1)],
         6: [(0, 82, .75), (.75, 81, .25), (1, 79, 1), (2, 76, 1), (3, 73, 1)],
         7: [(0, 74, 2.8)]}
# A': the held notes stop early and leave beat 4 to the trumpet
A_PRIME = {0: THEME[0],
           1: [(0, 79, 1.5), (1.5, 76, .5), (2, 72, 1)],
           2: THEME[2],
           3: [(0, 81, 1), (1, 79, .5), (1.5, 77, .5), (2, 76, 1)],
           4: CALL + [(1, 81, 2), (3, 84, 1)],
           5: [(0, 84, 1), (1, 86, .5), (1.5, 84, .5), (2, 81, 1)],
           6: [(0, 82, 1), (1, 86, 1), (2, 85, 2)],
           7: [(0, 86, 2.5)]}
# the ride-out: the call comes a fifth higher in its fifth bar
FINALE = {0: THEME[0],
          1: [(0, 79, 1.5), (1.5, 76, .5), (2, 72, 2)],
          2: THEME[2],
          3: [(0, 81, 1), (1, 79, .5), (1.5, 77, .5), (2, 76, 2)],
          4: [(0, 81, .75), (.75, 81, .25), (1, 86, 2), (3, 84, 1)],
          5: [(0, 84, 1.5), (1.5, 81, .5), (2, 77, 1), (3, 81, 1)],
          6: [(0, 82, 1), (1, 86, 1), (2, 85, 2)],
          7: [(0, 86, 3.6)]}
ANSWERS = {1: [(3, 76, .5), (3.5, 79, .45)],
           3: [(3, 73, .5), (3.5, 76, .45)],
           5: [(3, 72, .5), (3.5, 77, .45)],
           7: [(1, 69, .5), (1.5, 74, .5), (2, 76, 1.8)]}
MIDDLE = {0: [(0, 69, 1), (1, 72, 1), (2, 77, 2)],
          1: [(0, 76, 1.5), (1.5, 74, .5), (2, 72, 2)],
          2: [(0, 70, 1), (1, 74, 1), (2, 79, 2)],
          3: [(0, 77, 1.5), (1.5, 76, .5), (2, 74, 2)],
          4: [(0, 74, 1), (1, 77, 1), (2, 82, 2)],
          5: [(0, 81, 1.5), (1.5, 79, .5), (2, 77, 1), (3, 72, 1)],
          6: [(0, 79, 1), (1, 77, 1), (2, 74, 1), (3, 70, 1)],
          7: [(0, 73, 1), (1, 76, 1), (2, 81, 1.8)]}
STANDOFF = {0: [(0, 62, 1), (1, 69, 2.8)],
            1: [(0, 70, 1.5), (1.5, 67, .5), (2, 63, 1.8)],
            2: [(0, 62, 1), (1, 69, 1), (2, 74, 1.8)],
            3: [(0, 75, 1.5), (1.5, 74, .5), (2, 70, 1.8)],
            4: [(0, 74, 1), (1, 79, 2), (3, 77, 1)],
            5: [(0, 77, 1.5), (1.5, 74, .5), (2, 70, 1), (3, 74, 1)],
            6: [(0, 73, .5), (.5, 74, .5), (1, 76, 1), (2, 77, .5), (2.5, 76, .5), (3, 73, 1)],
            7: [(0, 76, 1), (1, 81, 2.9)]}
SECOND = {0: [(0, 69, .75), (.75, 69, .25), (1, 77, 2), (3, 76, .5), (3.5, 74, .5)],
          1: [(0, 76, 1.5), (1.5, 72, .5), (2, 67, 2)],
          2: [(0, 70, .75), (.75, 70, .25), (1, 74, 1), (2, 77, 1.5), (3.5, 77, .5)],
          3: [(0, 76, 2), (2, 73, 1.8)],
          4: [(0, 77, .75), (.75, 77, .25), (1, 81, 2.9)],
          5: [(0, 77, 2), (2, 72, .75), (2.75, 72, .25), (3, 77, .9)],
          6: [(0, 79, 1), (1, 82, 1), (2, 81, 2)],
          7: [(0, 81, 3.6)]}

# dawn: the whistle previews the call over the drone
whistle(5, {0: CALL + [(1, 81, 2.8)], 1: [(1, 79, 1), (2, 77, 1.8)],
            2: CALL + [(1, 82, 1), (2, 81, 1.8)], 3: [(0, 74, 2.5)]}, 86, slides={(1, 1), (2, 1)})
level(WHISTLE, 13, 94)
whistle(13, THEME, 100, slides={(0, 3), (3, 1), (6, 0)})
level(WHISTLE, 21, 106)
whistle(21, A_PRIME, 102, slides={(0, 3), (3, 1), (6, 1)})
ramp(WHISTLE, t_of(28, 0.5), t_of(28, 2.5), 11, 106, 64)          # the high D dies away into the trumpet
line(TRUMPET, 12, {0: [(0, 69, .5), (.5, 69, .25), (.75, 69, .25), (1, 76, 2.6)]}, 88)
level(TRUMPET, 21, 127)
line(TRUMPET, 21, ANSWERS, 98)
cc(TRUMPET, t_of(28, 3.9), 74, 90)                               # the middle theme: the trumpet in front
line(TRUMPET, 29, MIDDLE, 112)
cc(TRUMPET, t_of(36, 3.9), 74, 80)
level(TRUMPET, 37, 116)
line(TRUMPET, 37, STANDOFF, 96)
level(WHISTLE, 44, 94, 1.5)
whistle(44, {0: [(2, 81, 1), (3, 85, .95)]}, 90, slides={(0, 2)})
ramp(WHISTLE, t_of(44, 2.2), t_of(45) - 0.06, 11, 94, 112)
level(TRUMPET, 45, 104)
whistle(45, FINALE, 104, slides={(0, 3), (3, 1), (6, 1)})
ramp(WHISTLE, t_of(49), t_of(52), 11, 112, 124, 0.12)
line(TRUMPET, 45, SECOND, 90)
# coda: the call a third time, rising: on Bb, on C, home in D major
level(WHISTLE, 53, 118)
whistle(53, {0: CALL + [(1, 82, 3)], 1: [(0, 76, .75), (.75, 76, .25), (1, 84, 3)],
             2: [(0, 86, 4.0), (4.0, 86, 1.3)]}, 106)
line(TRUMPET, 53, {0: [(1, 77, 2.9)], 1: [(1, 79, 2.9)], 2: [(0, 74, .75), (.75, 74, .25), (1, 78, 4.3)]}, 92)
cc(WHISTLE, t_of(56, 2) - 0.003, 1, 0)
note(WHISTLE, t_of(56, 2), 0.42, 86, 104)
note(TRUMPET, t_of(56, 2), 0.42, 78, 104)

# ------------------------------------------------------------------ strings (card 5)
# dawn drone: D - A - D
for k, off in enumerate((0, 7, 12)):
    cc(STRINGS, 0.060 + 0.002 * k, 102 + k, 64 + off)
note(STRINGS, 0.080, t_of(9) - 0.25, 50, 62)
ramp(STRINGS, 0.1, t_of(4), 11, 0, 72)
ramp(STRINGS, t_of(4) + 0.1, t_of(9) - 0.1, 11, 72, 52)
for bar in range(9, 55):
    for beat, L, name in segs(bar):
        root, *offs = CH[name][3]
        t = t_of(bar, beat)
        for k, off in enumerate(offs):
            cc(STRINGS, t - 0.006 + 0.001 * k, 102 + k, 64 + off)
        vel = 66 if bar < 29 else 74 if bar < 37 else 60 if bar < 45 else 80
        note(STRINGS, t, L * Q - 0.06, root, vel)
ramp(STRINGS, t_of(9), t_of(13), 11, 52, 60)
level(STRINGS, 21, 66)
ramp(STRINGS, t_of(28), t_of(29), 11, 66, 92)                     # the swell starts a bar before the middle theme
ramp(STRINGS, t_of(36), t_of(37), 11, 92, 56)
ramp(STRINGS, t_of(43), t_of(45), 11, 56, 76, 0.1)
ramp(STRINGS, t_of(53), t_of(55), 11, 76, 94, 0.1)
cc(STRINGS, t_of(37) - 0.03, 74, 54)
ramp(STRINGS, t_of(41), t_of(45) - 0.05, 74, 54, 82, 0.12)
for bar, beat, dur in ((55, 0, 5.4 * Q), (56, 1.5, 0.09), (56, 1.75, 0.09), (56, 2, 0.45)):   # the D major arrival
    note(STRINGS, t_of(bar, beat), dur, 50, 92)


# ------------------------------------------------------------------ guitar (card 3)
# dawn: the call, low; rolled chords under the whistle
line(GUITAR, 3, {0: [(0, 50, .75), (.75, 50, .25), (1, 57, 2.9)], 1: [(0, 58, 1), (1, 57, 1), (2, 53, 1.9)]},
     88, slur=False)
for bar in (6, 8):
    for i, n in enumerate((50, 57, 62, 65)):
        note(GUITAR, t_of(bar, i * 0.25), 0.25 * Q - 0.01 if i < 3 else 2.0 * Q, n, 58 + 6 * i)


def arpeggio(bar, order, vel):
    for i, k in enumerate(order):
        beat = i * 0.5
        n = CH[chord_at(bar, beat)][1][k]
        v = vel + (14 if beat == 0 else 8 if beat == 2 else 0) + rnd.uniform(-4, 4)
        note(GUITAR, t_of(bar, beat) + 0.002, 0.5 * Q * 0.8, n, v)


for bar in list(range(9, 29)) + list(range(45, 55)):
    arpeggio(bar, (0, 2, 1, 2, 0, 3, 1, 2), 70 if bar < 45 else 76)
for bar in range(29, 37):
    arpeggio(bar, (0, 1, 2, 3, 2, 1, 2, 1), 60)
for bar in range(37, 43):                               # standoff: one slow rolled chord per bar
    for i, n in enumerate(CH[chord_at(bar, 0)][1]):
        note(GUITAR, t_of(bar, 0.5 + i * 0.5), 0.45 * Q if i < 3 else 1.6 * Q, n, 46 + 4 * i)
for bar, beat, dur, v in ((55, 0, 2.0 * Q, 108), (56, 1.5, 0.09, 90), (56, 1.75, 0.09, 96), (56, 2, 0.5, 112)):
    note(GUITAR, t_of(bar, beat), dur, 50, v)


# ------------------------------------------------------------------ bell / chops (card 4)
def toll(ch, bar, n, v, beats=3.6):
    note(ch, t_of(bar), beats * Q, n, v)


def chop(bar, beat, v, dur=0.11):
    voicing = CH[chord_at(bar, beat)][0]
    t = t_of(bar, beat)
    tune(CHOP, t - 0.006, "", voicing)
    note(CHOP, t, dur, voicing[0], v + rnd.uniform(-3, 3))


cc(CHOP, 0.070, 10, 64)
for bar, v in ((2, 70), (4, 62), (6, 54)):
    toll(CHOP, bar, 62, v)
ramp(CHOP, t_of(7, 1), t_of(8, 1), 11, 112, 0)
prog(CHOP, t_of(8, 2), "xmstab_dac")
cc(CHOP, t_of(8, 2.2), 11, 78)
cc(CHOP, t_of(8, 2.3), 10, PANS[CHOP])
for bar in range(11, 13):
    for b in (1.5, 3.5):
        chop(bar, b, 60)
level(CHOP, 21, 86)
for bar in range(13, 29):
    for b in (1.5, 3.5) if bar < 21 else (0.5, 1.5, 2.5, 3.5):
        chop(bar, b, 66 if b in (1.5, 3.5) else 54)
level(CHOP, 29, 92)
for bar in range(29, 37):
    for b in (1.0, 3.0):
        if not (bar == 36 and b == 3.0):
            chop(bar, b, 62, 0.16)
prog(CHOP, t_of(36, 3.3), "bell_dac")
cc(CHOP, t_of(36, 3.5), 11, 78)
cc(CHOP, t_of(36, 3.6), 10, 80)
for bar, n, v in ((37, 62, 66), (39, 62, 60), (41, 67, 56)):
    toll(CHOP, bar, n, v)
ramp(CHOP, t_of(43), t_of(44), 11, 78, 0)
prog(CHOP, t_of(44, 1), "xmstab_dac")
cc(CHOP, t_of(44, 1.2), 11, 90)
cc(CHOP, t_of(44, 1.3), 10, PANS[CHOP])
for bar in range(45, 55):
    for b in (0.5, 1.5, 2.5, 3.5):
        chop(bar, b, 72 if b in (1.5, 3.5) else 60)
chop_end = CH["D"][0]
for beat, bar, dur, v in ((0, 55, 1.6 * Q, 100), (1.5, 56, 0.09, 84), (1.75, 56, 0.09, 90), (2, 56, 0.45, 110)):
    tune(CHOP, t_of(bar, beat) - 0.006, "", chop_end)
    note(CHOP, t_of(bar, beat), dur, chop_end[0], v)


# ------------------------------------------------------------------ bass (card 6) and kick (card 7)
def bass(bar, beat, dur, n, v=100):
    note(BASS, t_of(bar, beat), dur * Q, n, v)


def kick(bar, beat, v, n=36):
    note(KICK, t_of(bar, beat), 0.09, n, v)


def fifth(r):
    return r + 7


CALL_BARS = (13, 15, 17, 21, 23, 25)


def groove(bar):                                        # DUM . . da-da DUM . . da-da, bass = kick
    r0, r1 = CH[chord_at(bar, 0)][2], CH[chord_at(bar, 2)][2]
    split = len(FORM[bar]) > 1
    nxt = CH[FORM[bar + 1][0]][2] if bar + 1 in FORM else r1
    if bar in CALL_BARS:                                # long - short - land, with the call
        bass(bar, 0, .7, r0)
        bass(bar, .75, .2, r0, 92)
        bass(bar, 1, .45, fifth(r0))
        kick(bar, .75, 75)
    else:
        bass(bar, 0, 1.1, r0)
    bass(bar, 1.5, .2, r0, 90)
    bass(bar, 1.75, .2, r0, 90)
    bass(bar, 2, 1.1, r1 if split else fifth(r0))
    bass(bar, 3.5, .2, r1, 90)
    bass(bar, 3.75, .2, nxt if nxt != r1 else r1, 92)
    for b, v in ((0, 118), (1.5, 76), (1.75, 82), (2, 108), (3.5, 72), (3.75, 80)):
        kick(bar, b, v)


def full_gallop(bar):
    for b in range(4):
        r = CH[chord_at(bar, b)][2]
        n = fifth(r) if b % 2 else r
        bass(bar, b, .42, n, 104)
        bass(bar, b + .5, .2, n, 86)
        bass(bar, b + .75, .2, n, 90)
        kick(bar, b, 118 if b == 0 else 104 if b == 2 else 92)
        if b in (1, 3):
            kick(bar, b + .75, 70)


for bar in range(9, 29):
    groove(bar)
ramp(BASS, t_of(9), t_of(13), 11, 80, 112)
level(BASS, 21, 118)
level(KICK, 21, 127)
for bar in range(29, 37):                               # the middle theme: broader
    r = CH[chord_at(bar, 0)][2]
    bass(bar, 0, 1.4, r)
    bass(bar, 1.75, .2, r, 88)
    bass(bar, 2, 1.4, fifth(r))
    if bar < 36:
        bass(bar, 3.5, .4, r, 90)
    for b, v in ((0, 112), (1.75, 72), (2, 100)):
        kick(bar, b, v)
for bar in range(37, 43):                               # standoff: a heartbeat
    for b, v in ((0, 66), (0.5, 46)):
        kick(bar, b, v, 41)
for i in range(16):                                     # the dominant pedal under the roll
    bass(43 + i // 8, (i % 8) * 0.5, .36, 33, 100)
    if i % 2 == 0:
        kick(43 + i // 8, (i % 8) * 0.5, 60 + 3 * i)
ramp(BASS, t_of(43), t_of(45) - 0.05, 11, 72, 124)
for bar in range(45, 55):
    full_gallop(bar)
for beat, bar, v, dur in ((0, 55, 126, 5.3), (1.5, 56, 92, .2), (1.75, 56, 100, .2), (2, 56, 127, .7)):
    kick(bar, beat, v)
    bass(bar, beat, dur, 38, 110)                      # the low D is held under the whole arrival
for bar, beat, n, v in ((55, 2, 43, 92), (55, 3, 38, 100), (55, 3.5, 43, 90), (55, 3.75, 38, 104), (56, 0, 36, 112)):
    kick(bar, beat, v, n)


def tom_fill(bar, notes=((3, 55), (3.25, 52), (3.5, 48), (3.75, 43))):
    for b, n in notes:
        kick(bar, b, 90, n)


# the fills take the kick card for one beat (they replace the groove's pick-up there)
def clear_kick(bar, from_beat):
    lo, hi = t_of(bar, from_beat) - 0.001, t_of(bar + 1) - 0.001
    ev[:] = [e for e in ev if not (lo <= e[0] < hi and e[2][0] in (0x90 | KICK, 0x80 | KICK))]


for bar in (20, 28, 52):
    clear_kick(bar, 3)
    tom_fill(bar)
clear_kick(44, 2.5)
tom_fill(44, ((2.5, 55), (2.75, 55), (3, 50), (3.25, 50), (3.5, 45), (3.75, 43)))


# ------------------------------------------------------------------ snare / hats (card 8), wind first
def snare(bar, beat, v, n=45, dur=0.09):
    note(SNARE, t_of(bar, beat), dur, n, v + rnd.uniform(-3, 3))


def hat(bar, beat, v, n=96):
    note(SNARE, t_of(bar, beat), 0.02, n, v + rnd.uniform(-4, 4))


def wind(t0, t1, level, sweep):
    note(SNARE, t0, t1 - t0, 60, 90)
    mid = (t0 + t1) / 2
    ramp(SNARE, t0 + 0.01, mid, 74, sweep[0], sweep[1], 0.1)
    ramp(SNARE, mid + 0.1, t1, 74, sweep[1], sweep[0], 0.1)
    ramp(SNARE, t0 + 0.02, mid, 11, 0, level, 0.1)
    ramp(SNARE, mid + 0.1, t1, 11, level, 0, 0.1)


wind(0.1, t_of(8), 92, (48, 76))
ramp(SNARE, 0.12, t_of(4), 10, 24, 104, 0.12)
ramp(SNARE, t_of(4) + 0.12, t_of(8), 10, 104, 30, 0.12)
prog(SNARE, t_of(8, 1), "kit_dac")
cc(SNARE, t_of(8, 1.2), 11, 92)
cc(SNARE, t_of(8, 1.3), 10, PANS[SNARE])
for b, v in ((3, 58), (3.5, 68), (3.75, 80)):           # pick-up into the ride
    snare(8, b, v)


def gallop_drums(bar, loud=1.0, backbeat=True):
    for b in range(4):
        if backbeat and b in (1, 3):
            snare(bar, b, 100 * loud)
        else:
            hat(bar, b, 58 * loud)
        hat(bar, b + .5, 34 * loud)
        hat(bar, b + .75, 42 * loud)


for bar in (9, 10):
    gallop_drums(bar, 0.85, backbeat=False)
for bar in range(11, 29):
    gallop_drums(bar, 0.9 if bar < 21 else 1.0)
for bar in range(29, 37):
    for i in range(8):
        b = i * 0.5
        if b in (1, 3):
            snare(bar, b, 90, 43, 0.11)
        elif not (bar == 36 and b > 3):
            hat(bar, b, 40 if i % 2 == 0 else 28)
for bar in range(37, 43):                               # the clock
    for b in range(4):
        hat(bar, b, 42 if b % 2 == 0 else 32, 101 if b % 2 == 0 else 93)
for i in range(32):                                     # the roll
    snare(43 + i // 16, (i % 16) * 0.25, 30 + 2.6 * i, 48, 0.05)
for bar in range(45, 55):
    gallop_drums(bar, 1.06)
for bar, beat, v, dur in ((55, 0, 118, .2), (56, 1.5, 84, .07), (56, 1.75, 96, .07), (56, 2, 122, .22)):
    snare(bar, beat, v, 45, dur)

# ------------------------------------------------------------------ the end: the bell and the wind
prog(KICK, t_of(56, 3.6), "bell_dac")
cc(KICK, t_of(56, 3.7), 11, 100)
toll(KICK, 57, 62, 88, 5.0)
prog(SNARE, t_of(56, 3.5), "wind_dac")
wind(t_of(56, 3.7), t_of(59), 70, (68, 46))
ramp(KICK, t_of(58, 2), t_of(59), 11, 100, 0)
# wind and bell release over several seconds: give both cards a short patch while they are closed (CC 11 = 0),
# and open the expression again only 4.5 s after the last note-off
prog(SNARE, t_of(59) + 0.8, "kit_dac")
prog(KICK, t_of(59) + 0.8, "kick_dac")

t_fin = t_of(59) + 4.5                                  # leave the cards as found
for k in range(8):
    t = t_fin + 0.003 * k
    cc(k, t, 11, 127)
    cc(k, t + 0.001, 10, PANS[k])
cc(WHISTLE, t_fin + 0.028, 1, 0)
for k in (WHISTLE, TRUMPET):
    cc(k, t_fin + 0.030 + 0.002 * k, 68, 0)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default="mesa.json")
    a = ap.parse_args()
    by_ms = {}
    for t, o, m in sorted(ev, key=lambda e: (e[0], e[1])):
        by_ms.setdefault(int(round(max(0.0, t) * 1000)), []).append((o, m))
    events = [[ms, sum((m for _, m in sorted(by_ms[ms], key=lambda e: e[0])), [])] for ms in sorted(by_ms)]
    d = dict(title="The Ride to Salt Wells", poly=False, programs=[P[p] for p in PROGRAMS], pans=PANS,
             events=events, length_ms=events[-1][0])
    json.dump(d, open(a.out, "w"))
    n_msg = sum(1 for _, m in events for b in m if b & 0x80)
    print(f"{a.out}: {len(events)} event times, {n_msg} messages, {d['length_ms'] / 1000:.1f} s; "
          f"peak {max(sum(1 for b in m if b & 0x80) for _, m in events)} messages in one ms")


if __name__ == "__main__":
    main()
