#!/usr/bin/env python3
""""Half Past Two" - an original late-night jazz-fusion ballad for the eight cards -> an event file for bp_play.py.
E flat major (the solo in G flat major), 76 bpm, swung 8ths (the off-beat at 64 % of the beat, 16ths swung with
it), the lead a little behind the beat; 40 bars of 4/4, about 127 s.

    python3 fusion_events.py [--out fusion.json]

Parts mode (channel k -> card k+1). Cards: 1 the lead: a flugelhorn-like voice (flugel_dac) for the theme, tongued
on the beats and slurred (legato, CC 68) through the short notes, in the solo a lead without vibrato (xmlead_dac)
played with legato, pitch bends (scoops, a two-semitone bend up, falls) and mod-wheel vibrato; 2-4 electric piano
(rhodes_dac), one note each: rootless three-note voicings (3-7-9, 7-3-13, 7-3-b13 ...), voice led automatically,
rolled low to high, comping in swung rhythms; 5 pad (xmpad_dac, paraphonic: root / fifth or seventh / an extension,
retuned per chord with CC 102-104), breathing: every chord swells in and out (CC 11) while its filter opens and
closes (CC 74) and the pan drifts; 6 bass (fretless_dac): melodic two-feel in the theme, walking quarters in the
solo, the chromatic approach notes sliding into the next root (legato); 7 brushes (brush_dac): a swish on 2 and 4,
a quieter stir on 1 and 3, ghost taps in the solo, triplet taps as pick-ups into the sections; 8 ride cymbal
(ride_dac): the swing pattern, ding / ding-a-ding. No bass drum: the bass carries the beat, as in a brush ballad.

Form (bars):
  1-4    Intro: the electric piano arpeggiates Abmaj9 | Gm7 C7alt | Fm9 | Bb13sus Bb7alt over the pad fading in; the
         bass from bar 3 with the ride; the lead foreshadows the theme's G flat -> F sigh
  5-12   Theme A: Ebmaj9 | Cm11 | Abmaj9 Db13 | Gm7 C7alt | Fm9 | Bb13sus Bb7alt | Gm7 C7alt | Fm9 Bb7alt
         (a rising 5-7-9 pick-up to a held G, answered by falling lines that lean on the altered tones)
  13-20  Theme A': the same four bars, then Fm9 | Abm9 Db13 (the minor subdominant) | Ebmaj9 | Abm9 Db13, which is
         the ii-V into
  21-28  Solo in G flat major (a minor third up): Gbmaj9 | Ebm11 | Cbmaj9 | Bbm7 Eb7alt | Abm9 | Db13sus Db7alt |
         Gbmaj9 | Fm9 Bb7alt; walking bass, busier comping, the solo climbing to a held D flat 6 and stepping
         down through C into the dominant of E flat
  29-36  Theme returns (A' with the pad brighter), closing Ebmaj9 Cm11 | Fm9 Bb13sus
  37-40  Ending: Abmaj9 | Db13#11 (the lead holds the same G over both: major seventh, then sharp eleventh) |
         Ebmaj9 for two bars, the lead rising to the fifth, everything fading out (CC 11)

Composed by Claude Fable 5.2 (Anthropic) from tools/compose_brief.md (2026-12-12).
"""
import argparse, json, math, random

BPM = 76
Q = 60 / BPM
BAR = 4 * Q
SWING = 0.64                    # where the off-beat 8th falls in the beat
LAID = 0.025                    # the lead sits this far behind the beat, s
P = dict(xmlead_dac=45, xmpad_dac=46, fretless_dac=50, brush_dac=51, ride_dac=52, rhodes_dac=53, flugel_dac=54)
LEAD, EP_HI, EP_MID, EP_LO, PAD, BASS, BRUSH, RIDE = range(8)
PANS = [64, 42, 88, 60, 64, 66, 50, 84]

ev = []                         # (t, order, [bytes]); order: 0 program, 1 controller, 2 note off, 3 note on
rnd = random.Random(1402)


def t_of(bar, beat=0.0):        # straight time: bar from 1, beat in quarters from 0
    return (bar - 1) * BAR + beat * Q


def T(ab):                      # swung time of an absolute beat (0 = bar 1 beat 0): each beat warped
    whole = math.floor(ab + 1e-9)
    fr = ab - whole
    fr = fr * SWING / 0.5 if fr < 0.5 else SWING + (fr - 0.5) * (1 - SWING) / 0.5
    return (whole + fr) * Q


def AB(bar, beat=0.0):
    return (bar - 1) * 4 + beat


def prog(ch, t, name):
    ev.append((t, 0, [0xC0 | ch, P[name]]))


def cc(ch, t, num, v):
    ev.append((t, 1, [0xB0 | ch, num, int(max(0, min(127, round(v))))]))


def bend(ch, t, v):             # -1...+1 = +-2 semitones
    b = int(max(0, min(16383, round(8192 + v * 8191))))
    ev.append((t, 1, [0xE0 | ch, b & 127, b >> 7]))


def note(ch, t, dur, n, v):
    ev.append((t, 3, [0x90 | ch, n, int(max(1, min(127, round(v))))]))
    ev.append((t + max(0.02, dur), 2, [0x80 | ch, n, 0]))


def ramp(ch, t0, t1, num, fn, step=0.04):
    k = max(1, int((t1 - t0) / step))
    for i in range(k + 1):
        x = i / k
        if num == "bend":
            bend(ch, t0 + x * (t1 - t0), fn(x))
        else:
            cc(ch, t0 + x * (t1 - t0), num, fn(x))


# ------------------------------------------------------------------ harmony
PC = dict(C=0, Db=1, D=2, Eb=3, E=4, F=5, Gb=6, G=7, Ab=8, A=9, Bb=10, Cb=11)
# quality: electric-piano voicings (semitones above the root, low to high), pad (three oscillators above the
# root), bass tones (third, fifth, seventh)
QUAL = {
    "maj9": dict(ep=[(4, 11, 14), (11, 14, 16), (7, 11, 14)], pad=(0, 7, 14), bass=(4, 7, 11)),
    "m9": dict(ep=[(3, 10, 14), (10, 14, 15), (3, 7, 14)], pad=(0, 7, 14), bass=(3, 7, 10)),
    "m11": dict(ep=[(10, 15, 17), (3, 10, 17), (5, 10, 15)], pad=(0, 7, 17), bass=(3, 7, 10)),
    "m7": dict(ep=[(10, 15, 19), (3, 7, 10), (3, 10, 15)], pad=(0, 7, 10), bass=(3, 7, 10)),
    "13": dict(ep=[(10, 16, 21), (4, 10, 14), (4, 9, 14)], pad=(0, 10, 16), bass=(4, 7, 10)),
    "13sus": dict(ep=[(10, 14, 21), (5, 10, 14), (10, 14, 17)], pad=(0, 10, 17), bass=(5, 7, 10)),
    "7alt": dict(ep=[(10, 16, 20), (4, 10, 15), (4, 10, 13)], pad=(0, 10, 16), bass=(4, 8, 10)),
    "13#11": dict(ep=[(10, 16, 18), (4, 10, 18), (4, 9, 18)], pad=(0, 10, 18), bass=(4, 6, 10)),
}


def c(root, qual, beats=4):
    return (root, qual, beats)


A_HEAD = [[c("Eb", "maj9")], [c("C", "m11")], [c("Ab", "maj9", 2), c("Db", "13", 2)],
          [c("G", "m7", 2), c("C", "7alt", 2)], [c("F", "m9")]]
FORM = {}
for i, segs in enumerate([[c("Ab", "maj9")], [c("G", "m7", 2), c("C", "7alt", 2)], [c("F", "m9")],
                          [c("Bb", "13sus", 2), c("Bb", "7alt", 2)]]):
    FORM[1 + i] = segs                                                        # intro
for i, segs in enumerate(A_HEAD + [[c("Bb", "13sus", 2), c("Bb", "7alt", 2)], [c("G", "m7", 2), c("C", "7alt", 2)],
                                   [c("F", "m9", 2), c("Bb", "7alt", 2)]]):
    FORM[5 + i] = segs                                                        # theme A
for i, segs in enumerate(A_HEAD + [[c("Ab", "m9", 2), c("Db", "13", 2)], [c("Eb", "maj9")],
                                   [c("Ab", "m9", 2), c("Db", "13", 2)]]):
    FORM[13 + i] = segs                                                       # theme A'
for i, segs in enumerate([[c("Gb", "maj9")], [c("Eb", "m11")], [c("Cb", "maj9")],
                          [c("Bb", "m7", 2), c("Eb", "7alt", 2)], [c("Ab", "m9")],
                          [c("Db", "13sus", 2), c("Db", "7alt", 2)], [c("Gb", "maj9")],
                          [c("F", "m9", 2), c("Bb", "7alt", 2)]]):
    FORM[21 + i] = segs                                                       # solo
for i, segs in enumerate(A_HEAD + [[c("Ab", "m9", 2), c("Db", "13", 2)], [c("Eb", "maj9", 2), c("C", "m11", 2)],
                                   [c("F", "m9", 2), c("Bb", "13sus", 2)]]):
    FORM[29 + i] = segs                                                       # reprise
FORM[37] = [c("Ab", "maj9")]
FORM[38] = [c("Db", "13#11")]
FORM[39] = [c("Eb", "maj9", 8)]                                               # two bars
LAST_BAR = 40

SEGS = []                                         # (bar, beat, length, root, quality), in order
for bar in sorted(FORM):
    b = 0
    for root, qual, beats in FORM[bar]:
        SEGS.append((bar, b, beats, root, qual))
        b += beats


def section(bar):
    return ("intro" if bar <= 4 else "theme" if bar <= 20 else "solo" if bar <= 28 else "reprise" if bar <= 36
            else "end")


def bass_root(root):
    return 31 + (PC[root] - 31) % 12              # G1 ... F#2


# ------------------------------------------------------------------ electric piano (cards 2-4)
def voicings():
    """Choose for every chord the voicing closest to the previous one (lowest note 52-63)."""
    out, prev = [], (55, 62, 65)
    for bar, beat, L, root, qual in SEGS:
        best = None
        for iv in QUAL[qual]["ep"]:
            low = 52 + (PC[root] + iv[0] - 52) % 12
            v = tuple(low + x - iv[0] for x in iv)
            cost = sum(abs(a - b) for a, b in zip(v, prev)) + 0.6 * abs(sum(v) / 3 - 61) + (8 if v[2] > 73 else 0)
            if best is None or cost < best[0]:
                best = (cost, v)
        out.append(best[1])
        prev = best[1]
    return out


def ep_hit(ab, dur, v, vel, roll=0.016):
    t = T(ab)
    for i, (ch, n) in enumerate(zip((EP_LO, EP_MID, EP_HI), v)):
        note(ch, t + 0.004 + i * roll, T(ab + dur) - t - 0.05 - i * roll, n, vel + 5 * (i == 2) + rnd.uniform(-4, 4))


COMP4 = dict(A=[(0, 1.5, 1.0), (1.5, 2.4, 0.85)], B=[(0, 2.4, 1.0), (2.5, 1.4, 0.8)], C=[(0, 3.8, 1.0)],
             D=[(0, 1.0, 0.95), (1.5, 1.0, 0.8), (3, 0.9, 0.75)], E=[(0.5, 1.4, 0.9), (2, 1.9, 0.9)])
COMP2 = dict(a=[(0, 1.9, 1.0)], b=[(0, 0.45, 0.9), (0.5, 1.4, 0.95)], c=[(0, 1.4, 1.0), (1.5, 0.45, 0.75)])


def ep_part():
    for (bar, beat, L, root, qual), v in zip(SEGS, voicings()):
        ab, sec = AB(bar, beat), section(bar)
        if sec == "intro" or bar in (37, 38):                 # arpeggio: low, mid, high, swung
            vel = 58 if sec == "intro" else 54
            reps = (0, 2) if L == 4 else (0,)
            for k, r in enumerate(reps):
                for i, (ch, n) in enumerate(zip((EP_LO, EP_MID, EP_HI), v)):
                    a = ab + r + i * 0.5
                    note(ch, T(a) + 0.004, T(ab + r + (2 if len(reps) > 1 else L)) - T(a) - 0.06, n,
                         vel - 8 * k + 6 * i + rnd.uniform(-3, 3))
        elif bar == 39:                                       # the last chord, rolled slowly, struck again softly
            for i, (ch, n) in enumerate(zip((EP_LO, EP_MID, EP_HI), v)):
                note(ch, T(ab + i * 0.5) + 0.004, T(ab + 4) - T(ab + i * 0.5) - 0.1, n, 66 + 5 * i)
                note(ch, T(ab + 4 + i * 0.25) + 0.004, T(ab + 8) - T(ab + 4 + i * 0.25) - 0.4, n + (12 if i == 2 else 0),
                     50 + 3 * i)
        else:
            base = dict(theme=62, solo=72, reprise=66)[sec]
            if L == 4:
                pat = COMP4[("DAEB" if sec == "solo" else "ACBE")[bar % 4]]
            else:
                pat = COMP2[(("bc" if sec == "solo" else "ac") if beat == 0 else ("cb" if sec == "solo" else "ab"))
                            [bar % 2]]
            for o, d, s in pat:
                ep_hit(ab + o, d, v, base * s)


# ------------------------------------------------------------------ pad (card 5, paraphonic)
def pad_part():
    cc(PAD, 0, 11, 0)
    for bar, beat, L, root, qual in SEGS:
        sec = section(bar)
        t0, t1 = T(AB(bar, beat)), T(AB(bar, beat) + L) - 0.16
        for k, iv in enumerate(QUAL[qual]["pad"]):
            cc(PAD, t0 - 0.002, 102 + k, 64 + iv)
        note(PAD, t0, t1 - t0, 46 + (PC[root] - 46) % 12, 72)
        hi = dict(intro=84, theme=92, solo=100, reprise=108, end=100)[sec]
        lo = 34 if sec != "solo" else 44
        cen = dict(intro=62, theme=66, solo=70, reprise=73, end=68)[sec]
        if bar == 1:
            ramp(PAD, t0, t1, 11, lambda x: hi * min(1.0, 1.4 * x) ** 1.5 * (1 - 0.5 * max(0, x - 0.7) / 0.3), 0.08)
        elif bar == 39:                                       # swell, then the fade with everything else
            ramp(PAD, t0, t_of(40), 11, lambda x: lo + (hi - lo) * x ** 0.7, 0.08)
        else:
            ramp(PAD, t0, t1, 11, lambda x: lo + (hi - lo) * math.sin(math.pi * x) ** 0.7, 0.08)
        ramp(PAD, t0 + 0.02, t1, 74, lambda x: cen - 8 + 16 * math.sin(math.pi * x) ** 1.2, 0.08)
    ramp(PAD, 0.3, t_of(40), 10, lambda x: 64 + 22 * math.sin(2 * math.pi * x * 9), 0.3)


# ------------------------------------------------------------------ bass (card 6)
def approach(last, nxt):
    a = nxt - 1 if last < nxt else nxt + 1
    if a == last:
        a = nxt + 1 if a < nxt else nxt - 1
    return max(28, a)


def bass_part():
    def bn(ab, dur, n, vel, slide=False):                     # slide: held into the next note (legato, glide)
        note(BASS, T(ab) + 0.006, T(ab + dur) - T(ab) + (0.05 if slide else -0.04), n, vel + 8 + rnd.uniform(-3, 3))

    cc(BASS, 0.02, 68, 127)

    bars = [b for b in sorted(FORM) if b >= 3]
    for bar in bars:
        segs = FORM[bar]
        ab = AB(bar)
        r = bass_root(segs[0][0])
        third, fifth, sev = QUAL[segs[0][1]]["bass"]
        nxt = bass_root(FORM[bar + 1][0][0]) if bar + 1 in FORM else r
        sec = section(bar)
        if bar == 39:
            bn(ab, 7.6, 39, 84)
            continue
        if sec == "solo":                                     # walking quarters
            if len(segs) == 1:
                line = [r, r + third, r + fifth] if bar % 2 else [r + 12 if r <= 36 else r, r + sev, r + fifth]
                if r > 36 and not bar % 2:
                    line = [r, r + sev - 12, r + fifth - 12]
            else:
                r2 = bass_root(segs[1][0])
                line = [r, approach(r, r2) if bar % 2 else r + third, r2]
            line.append(approach(line[-1], nxt))
            for i, n in enumerate(line):
                bn(ab + i, 0.45 if i == 2 and bar % 2 == 0 else 1.0 if i == 3 else 0.92, n, (80, 68, 76, 70)[i],
                   slide=(i == 3))
            if bar % 2 == 0:                                  # a swung skip note into beat 4
                bn(ab + 2.5, 0.42, line[2], 50)
        elif len(segs) == 1:                                  # two-feel
            bn(ab, 1.5, r, 80)
            bn(ab + 1.5, 0.42, r + fifth, 56)
            mid = (r + 12 if r <= 36 else r + third) if bar % 2 else r + sev - (12 if r > 34 else 0)
            bn(ab + 2, 1.45 if bar % 2 else 0.95, mid, 72)
            if bar % 2:
                bn(ab + 3.5, 0.5, approach(mid, nxt), 60, True)
            else:
                bn(ab + 3, 1.0, approach(mid, nxt), 64, True)
        else:
            r2 = bass_root(segs[1][0])
            bn(ab, 1.5, r, 80)
            if r2 != r:
                bn(ab + 1.5, 0.5, approach(r, r2), 54, True)
            bn(ab + 2, 1.45, r2, 76)
            bn(ab + 3.5, 0.5 if nxt != r2 else 0.42, approach(r2, nxt) if nxt != r2 else r2 + 7, 60, nxt != r2)


# ------------------------------------------------------------------ brushes and ride (cards 7 and 8)
def drums_part():
    def ride(ab, vel, n=80):                                  # a short gate: the cymbal rings out in its release
        note(RIDE, T(ab) + 0.002, 0.05, n, vel + rnd.uniform(-4, 4))

    def swish(ab, vel, dur=0.26, n=64):                       # the brush speaks 35 ms late: start it a little early
        note(BRUSH, T(ab) - 0.015, dur, n, vel + rnd.uniform(-3, 3))

    def tap(ab, vel, n=67):
        note(BRUSH, T(ab) - 0.01, 0.07, n, vel + rnd.uniform(-3, 3))

    def pickup(bar, vel):                                     # a triplet of taps into the next bar
        for i, n in enumerate((60, 64, 69)):
            note(BRUSH, t_of(bar, 3) + i * Q / 3 - 0.01, 0.08, n, vel + 9 * i)

    for bar in range(3, 39):
        ab, sec = AB(bar), section(bar)
        fill = bar in (4, 20, 28, 36)
        if sec in ("intro", "end"):
            for o, v in ((0, 46), (1, 42), (1.5, 30), (2, 44), (3, 42), (3.5, 30)):
                ride(ab + o, v, 80 if o == int(o) else 78)
            if sec == "end":
                swish(ab + 1, 46)
                swish(ab + 3, 42)
            elif fill:
                pickup(bar, 44)
            continue
        loud = dict(theme=1.0, solo=1.15, reprise=1.08)[sec]
        for o, v in ((0, 56), (1, 50), (1.5, 36), (2, 54), (3, 50), (3.5, 38)):
            ride(ab + o, v * loud, 80 if o == int(o) else 78)
        swish(ab, 40 * loud, 0.3, 57)                         # the stir on 1 and 3, darker
        swish(ab + 1, 62 * loud)                              # the backbeat
        swish(ab + 2, 38 * loud, 0.3, 57)
        if fill:
            pickup(bar, 52)
        else:
            swish(ab + 3, 66 * loud)
        if sec == "solo":
            tap(ab + 1.5, 44)                                 # ghost notes
            if bar % 2 and not fill:
                tap(ab + 3.5, 46)
            ride(ab + 0.5 + 2 * (bar % 2), 30, 78)
    ride(AB(39), 62, 76)                                      # one stroke and a long swish on the last chord
    swish(AB(39), 56, 0.45, 60)


# ------------------------------------------------------------------ the lead (card 1)
# (bar, beat, length in beats, note, flags): s scoop from a semitone below, u bend up from two semitones below,
# f fall at the end, v vibrato (long notes get it anyway), x no swell
INTRO = [(3, 2, 2, 79, "s"), (4, 0, 2, 77, ""), (4, 2, 1.5, 78, "")]
HEAD_A = [(1, 1.5, .5, 70, "s"), (1, 2, 1, 74, ""), (1, 3, 1, 77, ""),
          (2, 0, 2, 79, "v"), (2, 2, .5, 77, ""), (2, 2.5, .5, 75, ""), (2, 3, 1, 72, ""),
          (3, 0, 1.5, 75, ""), (3, 1.5, .5, 72, ""), (3, 2, 1.5, 71, "s"), (3, 3.5, .5, 70, ""),
          (4, 0, 2, 74, ""), (4, 2, 1, 75, "s"), (4, 3, 1, 73, ""),
          (5, 0, 1.5, 72, ""), (5, 1.5, .5, 75, ""), (5, 2, 2, 79, "v")]
HEAD_B = [(1, 1, .5, 67, ""), (1, 1.5, .5, 70, ""), (1, 2, 1, 74, ""), (1, 3, 1, 77, ""),
          (2, 0, 2, 79, "vs"), (2, 2, .5, 77, ""), (2, 2.5, .5, 75, ""), (2, 3, .5, 72, ""), (2, 3.5, .5, 74, "")
          ] + HEAD_A[7:]
TAIL_A = [(6, .5, .5, 80, ""), (6, 1, .5, 79, ""), (6, 1.5, .5, 77, ""), (6, 2, 1.5, 78, "s"), (6, 3.5, .5, 77, ""),
          (7, 0, 2, 74, ""), (7, 2, 1, 68, ""), (7, 3, .5, 70, ""), (7, 3.5, .5, 72, ""),
          (8, 0, 1.5, 75, ""), (8, 1.5, .5, 72, ""), (8, 2, 1.5, 71, "f")]
TAIL_B = [(6, .5, .5, 80, ""), (6, 1, .5, 78, ""), (6, 1.5, .5, 75, ""), (6, 2, 1.5, 77, "s"), (6, 3.5, .5, 75, "")]
END_1 = TAIL_B + [(7, 0, 1.5, 79, ""), (7, 1.5, 2.5, 77, "v")]
END_2 = TAIL_B + [(7, 0, 1.5, 79, ""), (7, 1.5, .5, 77, ""), (7, 2, 2, 75, "v"),
                  (8, 1.5, .5, 72, ""), (8, 2, 1, 75, ""), (8, 3, 1, 77, ""),
                  (9, 0, 3, 79, "v"), (9, 3, .5, 75, ""), (9, 3.5, .5, 77, ""),
                  (10, 0, 2.5, 79, "vs"), (10, 3, 1, 77, ""),
                  (11, 0, 1, 77, ""), (11, 1, 1, 79, ""), (11, 2, 5.6, 82, "vxs")]
SOLO = [(20, 3, .5, 73, "s"), (20, 3.5, .5, 75, ""),
        (21, 0, 1.5, 77, "v"), (21, 1.5, .5, 73, ""), (21, 2, .5, 70, ""), (21, 2.5, .5, 68, ""), (21, 3, 1, 70, ""),
        (22, .5, .5, 66, ""), (22, 1, .5, 68, ""), (22, 1.5, .5, 70, ""), (22, 2, .5, 73, ""), (22, 2.5, .5, 75, ""),
        (22, 3, 1, 80, ""),
        (23, 0, 2, 82, "uv"), (23, 2, .5, 80, ""), (23, 2.5, .5, 78, ""), (23, 3, .5, 75, ""), (23, 3.5, .5, 73, ""),
        (24, 0, 1, 77, ""), (24, 1, .5, 73, ""), (24, 1.5, .5, 70, ""), (24, 2, .5, 78, "s"), (24, 2.5, .5, 76, ""),
        (24, 3, .5, 73, ""), (24, 3.5, .5, 71, ""),
        (25, 0, 2, 70, "v"), (25, 2.5, .5, 71, ""), (25, 3, .5, 75, ""), (25, 3.5, .5, 78, ""),
        (26, 0, 1, 82, "s"), (26, 1, .5, 80, ""), (26, 1.5, .5, 78, ""), (26, 2, .5, 81, ""), (26, 2.5, .25, 77, ""),
        (26, 2.75, .25, 76, ""), (26, 3, .5, 74, ""), (26, 3.5, .5, 71, ""),
        (27, 0, .5, 73, ""), (27, .5, .5, 77, ""), (27, 1, .5, 80, ""), (27, 1.5, 2.5, 85, "uv"),
        (28, 0, 1, 84, ""), (28, 1, .5, 80, ""), (28, 1.5, .5, 79, ""), (28, 2, 1, 78, "f")]


def at(bar0, phrase):
    return [(bar0 + b - 1, beat, d, n, fl) for b, beat, d, n, fl in phrase]


def lead_line(notes, legato=False, base=104, vib=45, vel=1.0):
    notes = sorted(notes)
    for j, (bar, beat, d, n, fl) in enumerate(notes):
        ab = AB(bar, beat)
        t0, t1 = T(ab) + LAID, T(ab + d) + LAID
        joined = (j + 1 < len(notes) and abs(AB(notes[j + 1][0], notes[j + 1][1]) - (ab + d)) < 1e-6
                  and notes[j + 1][3] != n)
        if joined and legato == "slur":                       # the horn: slur the short notes, tongue the others
            joined = d <= 0.5 or notes[j + 1][2] <= 0.5
        dur = t1 - t0 + (0.03 if legato and joined else -0.04)
        strong = beat == int(beat)
        note(LEAD, t0, dur, n, ((96 if beat == 0 else 88) if strong else 78) * vel + rnd.uniform(-3, 3))
        cc(LEAD, t0 - 0.004, 1, 0)
        if "x" not in fl:
            cc(LEAD, t0 - 0.004, 11, base)
        if d >= 1.5 or "v" in fl:                             # long notes: the vibrato comes in late, a swell
            ramp(LEAD, t0 + 0.42, t1 - 0.06, 1, lambda x: vib * min(1.0, 1.6 * x) ** 1.5, 0.06)
            if "x" not in fl:
                ramp(LEAD, t0 + 0.06, t1 - 0.06, 11, lambda x: base + 14 * math.sin(math.pi * min(1.0, x / 0.75))
                     - 12 * max(0.0, x - 0.75) / 0.25, 0.06)
        if "s" in fl:
            bend(LEAD, t0 - 0.006, -0.5)
            ramp(LEAD, t0 + 0.02, t0 + 0.18, "bend", lambda x: -0.5 * (1 - x) ** 1.5, 0.02)
        if "u" in fl:
            bend(LEAD, t0 - 0.006, -1.0)
            ramp(LEAD, t0 + 0.06, t0 + 0.4, "bend", lambda x: -(1 - x) ** 2, 0.02)
        if "f" in fl:
            ramp(LEAD, t1 - 0.34, t1 - 0.04, "bend", lambda x: -x ** 2, 0.02)
            bend(LEAD, t1 + 0.24, 0)


def lead_part():
    cc(LEAD, 0.02, 68, 127)                                   # legato: joined (overlapping) notes do not retrigger
    lead_line(INTRO, base=92, vib=30, vel=0.85)
    lead_line(at(5, HEAD_A + TAIL_A), legato="slur", vib=30)
    lead_line(at(13, HEAD_B + END_1), legato="slur", vib=30)
    prog(LEAD, t_of(20, 1.2), "xmlead_dac")                   # the solo voice
    cc(LEAD, t_of(20, 1.3), 68, 127)
    lead_line(SOLO, legato=True, base=100, vib=70, vel=1.05)
    prog(LEAD, t_of(28, 3.75), "flugel_dac")
    cc(LEAD, t_of(28, 3.8), 68, 127)
    lead_line(at(29, HEAD_B + END_2), legato="slur", base=108, vib=34, vel=1.04)


# ------------------------------------------------------------------ the piece
for k, pan in enumerate(PANS):
    cc(k, 0.002 * k, 10, pan)
    if k != PAD:
        cc(k, 0.002 * k, 11, 127 if k != LEAD else 92)
ep_part()
pad_part()
bass_part()
drums_part()
lead_part()

t_fade0, t_fade1 = t_of(40, 0.5), t_of(41) - 0.3              # the fade
for k in range(8):
    top = 108 if k == LEAD else 100 if k == PAD else 127
    ramp(k, t_fade0 + 0.005 * k, t_fade1, 11, lambda x, top=top: top * (1 - x) ** 1.4, 0.06)
t_fin = t_of(41) + 0.5                                        # leave the cards as found
for k in range(8):
    t = t_fin + 0.002 * k
    cc(k, t, 11, 127)
    cc(k, t, 10, PANS[k])
    cc(k, t, 1, 0)
    bend(k, t, 0)
    if k in (LEAD, BASS):
        cc(k, t, 68, 0)
prog(PAD, t_fin + 0.02, "xmpad_dac")                          # the pad's own tuning and cutoff again


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default="fusion.json")
    a = ap.parse_args()
    programs = ["flugel_dac", "rhodes_dac", "rhodes_dac", "rhodes_dac", "xmpad_dac", "fretless_dac", "brush_dac",
                "ride_dac"]
    by_ms = {}
    for t, o, m in sorted(ev, key=lambda e: (e[0], e[1])):
        by_ms.setdefault(int(round(max(0.0, t) * 1000)), []).append((o, m))
    events = [[ms, sum((m for _, m in sorted(by_ms[ms], key=lambda e: e[0])), [])] for ms in sorted(by_ms)]
    d = dict(title="Half Past Two (fusion ballad)", poly=False, programs=[P[p] for p in programs], pans=PANS,
             events=events, length_ms=events[-1][0])
    json.dump(d, open(a.out, "w"))
    n_msg = sum(1 for _, m in events for b in m if b & 0x80)
    print(f"{a.out}: {len(events)} event times, {n_msg} messages, {d['length_ms'] / 1000:.1f} s; "
          f"peak {max(sum(1 for b in m if b & 0x80) for _, m in events)} messages in one ms")


if __name__ == "__main__":
    main()
