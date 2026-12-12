#!/usr/bin/env python3
"""Vetro Blu, an original Italo-disco single for TouchSynth Poly -> timed MIDI for bp_play.py.
C# minor, up to D minor at bar 49. 4/4, 126 bpm, about 126 s.

    python tools/italo_events.py --out temp/compose/italo.json

Parts mode (channel k -> card k+1). Cards 1 kick and toms, 2 clap and snare roll, 3 Chrome Hat
and a noise sweep, 4 square/saw octave bass, 5 resonant sequencer, 6 three-saw
paraphonic pad, 7 FM piano / chord stabs / FM piano / Rhodes / string machine, 8 saw
melody with pitch scoops and delayed vibrato, briefly a clipped pulse solo.

   1-8   Filtered eighths turning to sixteenths over a C# pedal. Piano hints at the refrain.
         The bass starts running in octaves at 5.
   9-16  Verse, a low vocal line over a descending bass, piano answering it.
  17-24  Climb from F#m7 to B, bright stabs, a suspended dominant and a stop.
  25-32  Chorus. The second call jumps to G# instead of E, then two falling
         phrases in 3+3+6 over Amaj7 and F#m9 take us home.
  33-40  Instrumental exchange between narrow pulse and FM tines.
  41-48  Breakdown. The Rhodes stretches the hook to half speed. Amaj7 turns
         to A7 under a snare roll, pulling the whole band up a semitone.
  49-56  Chorus in D minor with a new string countermelody.
  57-64  Chorus repeat, new last four bars, a held A7 and the pickup alone.
  65-66  D minor add9, the arpeggio folding down into the last chord.

Composed by GPT 6.3 Astra (OpenAI, in Codex) from tools/compose_brief.md (2026-12-12).
"""
import argparse
import json


BPM = 126
STEP = 60 / BPM / 4                 # one sixteenth in seconds
KICK, BACKBEAT, HAT, BASS, ARP, PAD, KEYS, LEAD = range(8)
P = dict(kick_dac=32, kit_dac=33, wind_dac=25, sqbass_dac=42, arpseq_dac=41,
         xmpad_dac=46, fm_ep=35, xmstab_dac=48, solina_dac=39, xmlead_dac=45, pulse_dac=43,
         rhodes_dac=53, clap_dac=55, chromehat_dac=56)
PROGRAMS = ["kick_dac", "clap_dac", "chromehat_dac", "sqbass_dac", "arpseq_dac", "xmpad_dac", "fm_ep", "xmlead_dac"]
PANS = [64, 59, 83, 64, 31, 81, 99, 62]
ev = []


def t_of(bar, s=0):
    return (16 * (bar - 1) + s) * STEP


def prog(ch, t, name):
    ev.append((t, 0, [0xC0 | ch, P[name]]))


def cc(ch, t, num, v):
    ev.append((t, 1, [0xB0 | ch, num, round(v)]))


def note(ch, t, dur, n, v):
    ev.append((t, 3, [0x90 | ch, n, v]))
    ev.append((t + dur, 2, [0x80 | ch, n, 0]))


def ramp(ch, t0, t1, num, start, end):
    # Send only the steps that change the controller's integer value.
    count = max(1, int((t1 - t0) / .045))
    last = None
    for i in range(count + 1):
        x = i / count
        value = round(start + (end - start) * x)
        if value != last:
            cc(ch, t0 + x * (t1 - t0), num, value)
            last = value


def scoop(bar, s, depth):
    # A short portamento into a sung accent. Bend range is two semitones.
    for i in range(7):
        b = 8192 - round(4096 * depth * (1 - i / 6) ** 2)
        ev.append((t_of(bar, s) - .003 + i * .025, 1, [0xE0 | LEAD, b & 127, b >> 7]))


# Bass, close pad voicing, four notes for the sequencer. The bass supplies the
# missing root on the seventh chords. Keep the inner voices moving by small steps.
CH = {
    "C#m":  (37, (56, 61, 64), (56, 61, 64, 68)),
    "C#m7": (37, (56, 59, 64), (56, 59, 61, 64)),
    "C#m9": (37, (52, 59, 63), (56, 61, 63, 64)),
    "B/C#": (37, (54, 59, 63), (59, 63, 66, 71)),
    "Bsus/C#": (37, (49, 59, 64), (59, 64, 66, 71)),
    "B(no5)/C#": (37, (49, 59, 63), (59, 63, 66, 71)),
    "A/C#": (37, (52, 57, 61), (57, 61, 64, 69)),
    "G#m/B":(35, (54, 56, 63), (56, 59, 63, 66)),
    "Amaj7":(33, (56, 61, 64), (57, 61, 64, 68)),
    "E/G#": (32, (56, 59, 64), (56, 59, 64, 68)),
    "F#m7": (42, (52, 57, 61), (57, 61, 64, 66)),
    "F#m9": (42, (52, 57, 61), (56, 57, 61, 64)),
    "C#m/E":(40, (56, 61, 64), (56, 61, 64, 68)),
    "D#m7b5": (39, (54, 57, 61), (57, 61, 63, 66)),
    "G#sus":(32, (54, 61, 63), (56, 61, 63, 66)),
    "G#7":  (32, (54, 60, 63), (56, 60, 63, 66)),
    "G#m7": (32, (54, 59, 63), (56, 59, 63, 66)),
    "Bsus": (35, (54, 59, 64), (59, 64, 66, 71)),
    "B":    (35, (54, 59, 63), (59, 63, 66, 71)),
    "B6":   (35, (54, 56, 63), (59, 63, 66, 68)),
    "B7":   (35, (54, 57, 63), (59, 63, 66, 69)),
    "Emaj7":(40, (56, 59, 63), (56, 59, 63, 64)),
    "A7sus":(33, (55, 62, 64), (57, 62, 64, 67)),
    "A7":   (33, (55, 61, 64), (57, 61, 64, 67)),
}

# Two symbols in one bar divide it in half. From 49 on read everything
# (including the melody and its string part) a semitone higher.
CHORUS = ["Amaj7", "B6", "C#m", "G#m7", "Amaj7", "F#m9", "G#sus G#7", "C#m"]
CHART = [
    "C#m9", "B/C#", "A/C#", "G#sus G#7", "C#m", "B6", "Amaj7", "G#sus G#7",
    "C#m9", "G#m/B", "Amaj7", "E/G#", "F#m7", "C#m/E", "D#m7b5", "G#sus G#7",
    "F#m7", "G#m7", "Amaj7", "Bsus B", "Emaj7", "C#m7", "F#m7 D#m7b5", "G#sus G#7",
    *CHORUS,
    "Amaj7", "E/G#", "F#m7", "B7", "Emaj7", "Amaj7", "D#m7b5 G#7", "C#m",
    "C#m", "Bsus/C#", "B(no5)/C#", "E/G#", "F#m9", "G#m7", "Amaj7", "A7sus A7",
    *CHORUS,
    "Amaj7", "B6", "C#m", "E/G#", "F#m7", "C#m/E", "D#m7b5 G#7", "G#sus G#7",
]


def chord(ch, t, dur, pitches, v, shift):
    for osc, pitch in enumerate(pitches):
        cc(ch, max(0, t - .006), 102 + osc, 64 + pitch - pitches[0])
    note(ch, t, dur, pitches[0] + shift, v)


# Cut the backing short for tom fills, vocal pickups and the break.
STOP = {8: 14, 16: 14, 24: 12, 32: 14, 40: 12, 48: 12, 56: 14, 64: 12}


def rhythm(bar):
    end = STOP.get(bar, 16)
    tom_fill = bar in (8, 16, 32, 56)
    if 41 <= bar <= 45:
        return
    if bar in (46, 47, 48):
        for s in range(0, end, {46: 4, 47: 2, 48: 1}[bar]):
            note(BACKBEAT, t_of(bar, s), .077, 48 + bar - 46,
                 44 + 21 * (bar - 46) + 2 * s + (7 if s % 4 == 0 else 0))
        if bar == 46:
            return
    for s in range(0, end, 4):
        gate = .103 if tom_fill and s == 12 else .124
        note(KICK, t_of(bar, s), gate, 36, (124, 115, 120, 116)[s // 4])
        if bar in (47, 48):
            continue
        if s in (4, 12) and bar >= 4:
            # Flam the single-burst clap on selected fourth beats.
            if s == 12 and bar % 4 == 0:
                note(BACKBEAT, t_of(bar, s) - .039, .026, 53, 70)
            note(BACKBEAT, t_of(bar, s) + .007, .149, 60, 109 if s == 4 else 118)
        if bar >= 3 and s + 2 < end:
            # Let the FM tail ring across the clap. On the other offbeats,
            # leave room for the 40 ms release before the next closed tick.
            open_gate = .280 if s in (0, 8) and s + 4 < end else .192
            note(HAT, t_of(bar, s + 2), open_gate, 90, (75, 85, 72, 89)[s // 4])
        if bar >= 5 and s in (0, 8):
            note(HAT, t_of(bar, s), .027, 96, 47)
        if (25 <= bar <= 39 or bar >= 49) and s + 3 < end:
            note(HAT, t_of(bar, s + 1) + .006, .023, 93, 38 + s)
    if tom_fill:
        for s, pitch in ((13, 53), (14, 48), (15, 43)):
            note(KICK, t_of(bar, s), .087, pitch, 91 + (s - 13) * 9)
    if bar in (24, 40, 64):
        for s in (8, 9, 10, 11):
            note(BACKBEAT, t_of(bar, s), .074, 48 + s - 8, 81 + 12 * (s - 8))


def bass(bar, start, end, root, target):
    if 41 <= bar <= 44:
        return
    if bar <= 4 or bar in (45, 46):
        note(BASS, t_of(bar, start), STEP * 3.5, root, 104)
        return
    for s in range(start, end, 2):
        high = s % 4 == 2
        pitch = root + 12 * high
        gate = 1.31 if high else 1.67
        vel = (111, 84, 99, 91)[s % 8 // 2]
        # Double the low note before a high accent. At the end of a phrase
        # walk into the next bass note by two semitones.
        walk = s == 14 and bar % 4 == 3 and root != target
        double = (s == 4 and bar >= 17) or (s == 12 and (25 <= bar <= 39 or bar >= 49))
        if walk:
            pitch = target + (2 if root > target else -2)
        note(BASS, t_of(bar, s), STEP * (.78 if double or walk else gate), pitch, vel)
        if double or walk:
            extra = (pitch + target) // 2 if walk else root
            note(BASS, t_of(bar, s + 1), STEP * .68, extra, 78 if walk else 67)


def backing(bar, symbols):
    shift = int(bar >= 49)
    width = 16 // len(symbols)
    for i, symbol in enumerate(symbols):
        root, voices, a = CH[symbol]
        start = i * width
        end = min(start + width, STOP.get(bar, 16))
        next_symbol = symbols[i + 1] if i + 1 < len(symbols) else CHART[bar % len(CHART)].split()[0]
        bass(bar, start, end, root + shift, CH[next_symbol][0] + shift)
        chord(PAD, t_of(bar, start), STEP * (end - start) - .068, voices, 79 if 41 <= bar <= 48 else 68, shift)
        if 17 <= bar <= 32:
            # Short brass punches on the weak sixteenths, then a longer reply.
            hits = (2, 8) if bar == 32 else (3, 6, 12) if bar % 2 else (2, 10, 13)
            for s in hits:
                if start <= s < end:
                    chord(KEYS, t_of(bar, s), STEP * (1.7 if s == 10 else 1.1),
                          voices, 88 if s in (6, 10) else 69, shift)
        if 41 <= bar <= 44:
            continue
        # The sequencer accents groups of 3+3+2 against the straight bass.
        # Thin it to little replies under the words of the verse.
        shape = (0, 1, 2, 3, 1, 2, 0, 2) if bar % 2 else (3, 2, 1, 2, 0, 1, 3, 1)
        for s in range(start, end):
            if 9 <= bar <= 16 and s not in (2, 3, 6, 10, 11, 14):
                continue
            if (bar <= 2 or bar in (45, 46)) and s % 2:
                continue
            if (25 <= bar <= 32 or bar >= 49) and s % 8 in (0, 4):
                continue
            pitch = a[shape[s % 8]] + shift
            if s in (6, 14) and (bar <= 8 or 33 <= bar <= 40 or bar >= 57):
                pitch += 12
            vel = (84, 57, 64, 80, 52, 62, 89, 58)[s % 8]
            note(ARP, t_of(bar, s), STEP * .72, pitch, vel)


# Each row is a bar of (sixteenth, MIDI note, length in sixteenths).
# Give long notes a straight start and let the vibrato bloom towards the end.
def line(ch, bar, rows, vel):
    for b, row in enumerate(rows, bar):
        for s, n, length in row:
            t = t_of(b, s)
            dur = STEP * (length - (.33 if length <= 2 else .19))
            accent = 8 if s == 0 else -8 if length <= 2 else 1
            note(ch, t, dur, n + int(b >= 49), vel + accent)
            if ch == LEAD and length >= 6 and not 33 <= b <= 40:
                ramp(ch, t + .26, t + dur - .08, 1, 0, 40 if length < 9 else 57)
                cc(ch, t + dur, 1, 0)


VERSE = [
    [(2, 64, 3), (6, 63, 2), (8, 61, 3), (12, 64, 2), (14, 68, 2)],
    [(0, 66, 6), (6, 63, 2), (8, 59, 5)],
    [(2, 64, 3), (6, 63, 2), (8, 61, 3), (12, 64, 2), (14, 69, 2)],
    [(0, 68, 9), (12, 64, 2), (14, 63, 2)],
    [(0, 61, 3), (3, 61, 2), (6, 66, 6), (12, 64, 4)],
    [(0, 63, 2), (2, 64, 4), (6, 68, 7)],
    [(0, 69, 4), (4, 68, 2), (6, 66, 4), (10, 63, 4)],
    [(0, 61, 8), (8, 60, 5)],
]
CLIMB = [
    [(0, 61, 3), (4, 64, 2), (6, 66, 6), (14, 64, 2)],
    [(0, 63, 3), (4, 66, 2), (6, 68, 6), (14, 66, 2)],
    [(0, 64, 3), (4, 68, 2), (6, 69, 6), (12, 68, 2), (14, 69, 2)],
    [(0, 71, 6), (6, 76, 2), (8, 75, 6)],
    [(0, 76, 7), (8, 71, 3), (12, 68, 4)],
    [(0, 68, 2), (3, 71, 2), (6, 73, 7)],
    [(0, 69, 4), (4, 68, 2), (6, 66, 4), (10, 69, 2), (12, 73, 4)],
    [(0, 73, 6), (6, 75, 2), (8, 72, 3)],
]

# The repeated C# and the leap on the "and" of three are the signature.
# Under the second leap the bass has moved from A to C#.
HOOK = [
    [(0, 73, 5), (6, 73, 2), (8, 71, 2), (10, 76, 6)],
    [(0, 75, 6), (6, 71, 2), (8, 68, 5), (14, 71, 2)],
    [(0, 73, 5), (6, 73, 2), (8, 71, 2), (10, 80, 6)],
    [(0, 78, 4), (4, 75, 2), (6, 71, 2), (8, 75, 6)],
    [(0, 76, 3), (3, 75, 3), (6, 73, 6), (12, 68, 2), (14, 69, 2)],
    [(0, 73, 3), (3, 71, 3), (6, 69, 6), (12, 66, 2), (14, 69, 2)],
    [(0, 73, 6), (6, 75, 2), (8, 72, 4), (12, 68, 2), (14, 72, 2)],
    [(0, 73, 10)],
]
CODA = [
    [(0, 76, 3), (3, 78, 3), (6, 81, 6), (12, 80, 2), (14, 78, 2)],
    [(0, 80, 6), (6, 76, 2), (8, 73, 5), (14, 76, 2)],
    [(0, 78, 3), (3, 76, 3), (6, 75, 5), (12, 72, 4)],
    [(0, 73, 8), (8, 72, 3), (12, 68, 2), (14, 72, 2)],
]


def melodies():
    line(KEYS, 5, [
        [(0, 73, 5), (6, 73, 2), (8, 71, 2), (10, 76, 6)],
        [(0, 75, 7), (10, 66, 2), (12, 68, 3)],
        [(0, 69, 4), (6, 73, 3), (12, 76, 4)],
        [(0, 75, 5), (8, 72, 4)],
    ], 88)
    line(LEAD, 9, VERSE + CLIMB, 91)
    for bar, pitches in [(10, (71, 75, 78)), (12, (76, 71, 68)), (14, (80, 76, 73))]:
        line(KEYS, bar, [[(9, pitches[0], 2), (11, pitches[1], 2), (14, pitches[2], 4)]], 77)
    scoop(12, 0, .6)
    scoop(21, 0, .8)

    for bar in (25, 49, 57):
        up = int(bar == 49)  # the pickup is already in D minor over A7
        line(LEAD, bar - 1, [[(12, 68 + up, 2), (14, 72 + up, 2)]], 99)
        line(LEAD, bar, HOOK if bar != 57 else HOOK[:4] + CODA, 106)
        scoop(bar + 2, 10, .95)
    scoop(61, 6, 1.3)

    # Pulse and piano trade the same short syncopation, closing the distance
    # from a whole bar to half a bar, then a single beat.
    line(LEAD, 33, [
        [(0, 69, 2), (3, 73, 2), (6, 76, 3), (10, 73, 1), (12, 71, 2)],
        [],
        [(0, 66, 2), (3, 69, 2), (6, 73, 3), (10, 69, 1), (12, 68, 2)],
        [],
        [(0, 68, 2), (3, 71, 2), (6, 75, 2)],
        [(0, 69, 2), (3, 73, 2), (6, 76, 2)],
        [(0, 78, 3), (8, 75, 3)],
        [(0, 73, 5), (6, 68, 2), (8, 61, 3)],
    ], 93)
    line(KEYS, 34, [
        [(0, 68, 2), (3, 71, 2), (6, 76, 3), (10, 80, 2), (12, 76, 3)],
        [],
        [(0, 66, 2), (3, 69, 2), (6, 75, 3), (10, 78, 2), (12, 75, 3)],
        [(8, 76, 2), (11, 75, 2), (14, 71, 2)],
        [(8, 80, 2), (11, 76, 2), (14, 73, 2)],
        [(4, 73, 3), (12, 72, 3)],
    ], 94)

    # Half-time piano. Each of the first two hook bars now lasts two bars.
    for i, row in enumerate(HOOK[:2]):
        line(KEYS, 41 + i * 2, [[(s * 2, n, d * 2) for s, n, d in row]], 78)
    line(KEYS, 45, [
        [(0, 69, 6), (6, 73, 4), (10, 76, 6)],
        [(0, 75, 5), (6, 71, 3), (10, 68, 5)],
        [(0, 69, 8)],
    ], 85)
    line(LEAD, 45, [
        [(0, 61, 10), (12, 64, 4)], [(0, 66, 10), (12, 68, 4)],
        [(0, 73, 6), (6, 71, 2), (8, 69, 4), (12, 68, 4)],
        [(0, 67, 11)],
    ], 94)

    # The strings move under the long lead notes. In the repeat they join
    # the lead's rhythm in lower thirds and sixths before the last suspension.
    line(KEYS, 49, [
        [(0, 64, 10), (10, 68, 6)], [(0, 66, 8), (8, 63, 8)],
        [(0, 64, 10), (10, 71, 6)], [(0, 71, 8), (8, 66, 7)],
        [(0, 64, 8), (8, 68, 7)], [(0, 66, 8), (8, 64, 7)],
        [(0, 66, 8), (8, 63, 8)], [(0, 64, 10)],
        [(0, 69, 6), (6, 68, 4), (10, 73, 6)], [(0, 71, 6), (6, 66, 2), (8, 63, 7)],
        [(0, 68, 6), (6, 64, 4), (10, 76, 6)], [(0, 75, 4), (4, 71, 4), (8, 68, 7)],
        [(0, 69, 6), (6, 73, 6), (12, 69, 4)], [(0, 71, 6), (6, 68, 2), (8, 64, 8)],
        [(0, 69, 6), (6, 66, 6), (12, 63, 4)], [(0, 66, 11)],
    ], 74)


def automation():
    # Spread the initial mix over two milliseconds. Only these four play at zero.
    for ch, level in enumerate((127, 114, 94, 122, 85, 87, 100, 120)):
        cc(ch, 0 if ch in (KICK, BASS, ARP, PAD) else .001, 11, level)
    for i, cents in enumerate((-5, 1, 6)):
        cc(PAD, .002, 105 + i, 64 + cents)

    def contour(ch, num, points):
        for (b0, v0), (b1, v1) in zip(points, points[1:]):
            ramp(ch, t_of(b0), t_of(b1) - .055, num, v0, v1)

    contour(ARP, 74, [(1, 29), (5, 57), (8, 77), (9, 43), (17, 54), (24, 76),
                      (25, 62), (29, 53), (33, 71), (37, 45), (41, 73), (45, 28),
                      (49, 78), (53, 56), (57, 70), (61, 58), (65, 77), (66, 32)])
    contour(ARP, 71, [(1, 52), (8, 81), (10, 54), (24, 75), (26, 57), (40, 76),
                      (45, 52), (49, 84), (51, 59), (65, 72)])
    contour(ARP, 10, [(1, 31), (5, 88), (9, 26), (25, 42), (33, 23), (41, 91),
                      (45, 97), (49, 25), (57, 45), (65, 24)])
    contour(PAD, 74, [(1, 53), (8, 85), (10, 69), (17, 76), (25, 88), (33, 80),
                      (41, 65), (45, 78), (49, 90), (55, 75), (63, 92), (67, 55)])
    contour(BASS, 74, [(1, 46), (8, 59), (10, 50), (25, 61), (32, 54), (40, 62),
                       (45, 40), (49, 59), (57, 55), (64, 65), (66, 45)])

    prog(KEYS, t_of(16, 13), "xmstab_dac")
    prog(KEYS, t_of(32, 15), "fm_ep")
    prog(KEYS, t_of(40, 10), "rhodes_dac")
    prog(KEYS, t_of(48, 9), "solina_dac")
    prog(LEAD, t_of(32, 15), "pulse_dac")
    prog(LEAD, t_of(42), "xmlead_dac")
    cc(KEYS, t_of(17) - .03, 11, 86)
    cc(KEYS, t_of(33) - .03, 11, 106)
    ramp(KEYS, t_of(40), t_of(41) - .05, 10, 99, 55)
    ramp(KEYS, t_of(46), t_of(49) - .05, 10, 55, 104)
    cc(KEYS, t_of(49) - .03, 11, 89)
    cc(LEAD, t_of(33) - .03, 10, 40)
    cc(LEAD, t_of(44), 10, PANS[LEAD])
    cc(LEAD, t_of(44), 11, 120)

    # Keep the pitch-tracking snare for the rising roll in bars 46-48.
    prog(BACKBEAT, t_of(45), "kit_dac")
    prog(BACKBEAT, t_of(49, 1), "clap_dac")

    # Let the hats die away. A filtered noise swell travels across the
    # piano, falling to silence in time to change back for the downbeat.
    prog(HAT, t_of(42), "wind_dac")
    t0, t1 = t_of(43), t_of(48, 6)
    note(HAT, t0, t1 - t0, 60, 84)
    ramp(HAT, t0, t1, 74, 34, 102)
    ramp(HAT, t0, t1, 10, 108, 21)
    ramp(HAT, t0, t_of(48), 11, 0, 83)
    ramp(HAT, t_of(48, 1), t1, 11, 83, 0)
    prog(HAT, t_of(48, 15), "chromehat_dac")
    cc(HAT, t_of(49) - .02, 11, 94)
    cc(HAT, t_of(49) - .02, 10, PANS[HAT])


def ending():
    t = t_of(65)
    note(KICK, t, .16, 36, 124)
    note(HAT, t, .280, 90, 94)
    note(BASS, t, 15 * STEP, 38, 116)
    chord(PAD, t, 23 * STEP, (53, 57, 64), 87, 0)
    note(KEYS, t, 22 * STEP, 69, 84)
    line(LEAD, 65, [[(0, 73, 16)]], 104)
    for s, n in enumerate((86, 81, 77, 76, 74, 69, 65, 64, 62)):
        note(ARP, t + s * STEP, .09, n, 91 - s * 5)
    for ch, level in ((BASS, 122), (PAD, 87), (KEYS, 89), (LEAD, 120)):
        ramp(ch, t_of(65, 8), t_of(66, 8), 11, level, 0)
    finish = t_of(67) + .25
    for ch, pan in enumerate(PANS):
        cc(ch, finish, 123, 0)
        cc(ch, finish + .002, 11, 127)
        cc(ch, finish + .003, 10, pan)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default="italo.json")
    args = ap.parse_args()
    automation()
    for bar, symbols in enumerate(CHART, 1):
        rhythm(bar)
        backing(bar, symbols.split())
    melodies()
    ending()

    by_ms = {}
    for t, order, msg in ev:
        by_ms.setdefault(round(t * 1000), []).append((order, msg))
    events = []
    for ms in sorted(by_ms):
        stream = []
        for _, msg in sorted(by_ms[ms], key=lambda e: e[0]):
            stream.extend(msg)
        events.append([ms, stream])
    data = dict(title="Vetro Blu", poly=False, programs=[P[p] for p in PROGRAMS],
                pans=PANS, events=events, length_ms=events[-1][0])
    with open(args.out, "w", encoding="utf-8") as f:
        json.dump(data, f)
    print(f"{args.out}: {len(events)} event times, {len(ev)} messages, {data['length_ms'] / 1000:.1f} s")


if __name__ == "__main__":
    main()
