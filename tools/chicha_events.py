#!/usr/bin/env python3
""""Luciernaga Electrica" (Electric Firefly) - an original psychedelic Amazonian cumbia (chicha) for the eight cards
-> an event file for bp_play.py. E minor, the bridge in G major, the reprise in G minor (the bridge's dominant D7
resolves to minor, so the tune comes back a minor third higher); 4/4, 100 bpm, 58 bars and a held bar, about 146 s with the silent tail.

    python3 chicha_events.py [--out chicha.json]

Parts mode (channel k -> card k+1). Cards: 1 lead "guitar" (lead_dac), with some hammered grace notes, bends into the
held chorus notes and, at the end of the last chorus, tremolo picking; in the bridge a flugelhorn-like voice
(flugel_dac); 2 second "guitar" (pulse_dac): the riff with a wah (CC 74 rocking once per beat), the answers in the
tune's gaps, the harmony below the lead; 3 organ (xmstab_dac, paraphonic): the off-beat chord of the cumbia, retuned
per chord with CC 102-104; 4 plucked sequencer (arpseq_dac): a 3-3-2 figure, running eighths in the first chorus,
the bridge and the end of the last chorus; 5 bass (moog_bass): the cumbia bass, root on 1, then 3 and 4 leading to
the next root; 6 kick and congas (kick_dac): kick on 1 and 3, congas answering on "2 and", "4", "4 and"; 7 scraper
(kit_dac, notes 82-90): long-short-short on every beat, with a snare on 2 and 4 in the choruses; 8 string pad
(xmstr_dac, paraphonic), breathing with the harmony.

Everything shares one sixteenth grid. The tune is one idea: a rising chord in off-beat eighths to a peak on beat 3,
then a long-short-long fall (bars 5-6), moved through the chords. The chorus turns the same rhythm around, the
bridge spreads it out in half notes.
  1-4    Intro: the riff over scraper and congas, bass and organ from bar 3 (Em | Em | Em | F B7)
  5-12   Theme A: Em | D | C | G | Am | Em | F | B7 (the lowered second degree F before the dominant); guitar 2 answers
  13-20  Theme A': guitar 2 harmonizes, the sequencer joins at bar 17; closing F B7 | Em
  21-22  Riff break: guitar 2 with bass and percussion, the lead's pick-up into
  23-30  Chorus B: Am | D7 | G | C | Am | Em | F B7 | Em D7; the riff, fitted to the chord, answers the held notes
  31-38  Bridge in G major: G | Bm | C | D | Em | C | Am7 | D7; the kick and scraper drop out, the horn sings, the
         congas and a build bring the beat back while the sequencer's resonance rises
  39-46  Reprise in G minor: four bars with lead, organ, bass and percussion only; from bar 43 everybody and a new
         continuation: a held high note and a syncopated fall, guitar 2 takes the tune over for a bar, the lead
         answers, a stop with the congas alone
  47-54  Chorus B in G minor, building: the lead's top note in bar 51, then tremolo picking and running eighths
  55-59  Coda: the riff in octaves, Ab D7, a stop, the last G minor
Version 2, after two reviews of the first recording (riff break, new reprise, thinner choruses, softer lead, the
controllers reset only after the last releases have died).

Composed by Claude Opus 5.6 from tools/compose_brief.md (2026-12-30).
"""
import argparse, json, math, random

BPM = 100
Q = 60 / BPM
BAR = 4 * Q
T0 = 0.15                               # the music starts here (setup controllers before it)
P = dict(lead_dac=23, moog_bass=17, kick_dac=32, kit_dac=33, arpseq_dac=41, pulse_dac=43, xmstab_dac=48, xmstr_dac=49,
         flugel_dac=54)
LEAD, GTR, ORGAN, SEQ, BASS, DRUM, SCRAPE, PAD = range(8)
PROGRAMS = ["lead_dac", "pulse_dac", "xmstab_dac", "arpseq_dac", "moog_bass", "kick_dac", "kit_dac", "xmstr_dac"]
PANS = [64, 96, 42, 82, 64, 64, 44, 64]
ev = []                                 # (t, order, [bytes]); order: 0 program, 1 controller, 2 note off, 3 note on
rnd = random.Random(56)


def t_of(bar, beat=0.0):
    return T0 + (bar - 1) * BAR + beat * Q


def prog(ch, t, name):
    ev.append((t, 0, [0xC0 | ch, P[name]]))


def cc(ch, t, num, v):
    ev.append((t, 1, [0xB0 | ch, num, int(max(0, min(127, round(v))))]))


def bend(ch, t, v):                     # semitones, range +-2
    b = int(max(0, min(16383, round(8192 + v / 2 * 8191))))
    ev.append((t, 1, [0xE0 | ch, b & 127, b >> 7]))


def note(ch, t, dur, n, v):
    ev.append((t, 3, [0x90 | ch, n, int(max(1, min(127, round(v))))]))
    ev.append((t + max(0.02, dur), 2, [0x80 | ch, n, 0]))


def ramp(ch, t0, t1, num, fn, step=0.06):
    k = max(1, int((t1 - t0) / step))
    for i in range(k + 1):
        cc(ch, t0 + i / k * (t1 - t0), num, fn(i / k))


# ------------------------------------------------------------------ harmony: (root pc, chord tones above it)
CH = {"Em": (4, (0, 3, 7)), "D": (2, (0, 4, 7)), "D7": (2, (0, 4, 7, 10)), "C": (0, (0, 4, 7)), "G": (7, (0, 4, 7)),
      "Am": (9, (0, 3, 7)), "Am7": (9, (0, 3, 7, 10)), "F": (5, (0, 4, 7)), "B7": (11, (0, 4, 7, 10)),
      "Bm": (11, (0, 3, 7))}
A1 = ["Em", "D", "C", "G", "Am", "Em", "F", "B7"]
A2 = ["Em", "D", "C", "G", "Am", "Em", "F B7", "Em"]
B1 = ["Am", "D7", "G", "C", "Am", "Em", "F B7", "Em D7"]
B2 = ["Am", "D7", "G", "C", "Am", "Em", "F B7", "Em"]
BR = ["G", "Bm", "C", "D", "Em", "C", "Am7", "D7"]
FORM = ["Em", "Em", "Em", "F B7"] + A1 + A2 + ["Em", "Em"] + B1 + BR + A2 + B2 + ["Em", "Em", "F B7", "Em", "Em"]
UP = 39                                 # from this bar on everything sounds a minor third higher


def tr(bar):
    return 3 if bar >= UP else 0


def segs(bar):                          # [(beat, length, root pc, tones)], transposed
    names = FORM[bar - 1].split()
    L = 4 / len(names)
    return [(i * L, L, (CH[c][0] + tr(bar)) % 12, CH[c][1]) for i, c in enumerate(names)]


def chord_at(bar, beat):
    return [s for s in segs(bar) if s[0] <= beat + 1e-6][-1]


def pcs_at(bar, beat):
    _, _, r, tones = chord_at(bar, beat)
    return {(r + x) % 12 for x in tones}


def section(bar):
    for last, name in ((4, "intro"), (12, "A"), (20, "A2"), (22, "break"), (30, "B"), (38, "bridge"),
                       (46, "A3"), (54, "B2")):
        if bar <= last:
            return name
    return "coda"


def voicings(lo, hi, start):
    """Three voices per chord, smoothly led: sevenths leave out the fifth (the bass has the root)."""
    out, prev = {}, start
    for bar in range(1, len(FORM) + 1):
        for beat, _, r, tones in segs(bar):
            use = tones if len(tones) == 3 else (tones[0], tones[1], tones[3])
            pc = [(r + x) % 12 for x in use]
            best = None
            for low in range(lo, hi):
                if low % 12 not in pc:
                    continue
                v, n = [low], low + 1
                while len(v) < 3:
                    if n % 12 in pc and n % 12 not in {x % 12 for x in v}:
                        v.append(n)
                    n += 1
                cost = sum(abs(a - b) for a, b in zip(v, prev)) + 0.4 * abs(v[0] - start[0])
                if best is None or cost < best[0]:
                    best = (cost, v)
            out[bar, beat] = prev = best[1]
    return out


ORG_V = voicings(55, 66, (59, 64, 67))
PAD_V = voicings(48, 60, (52, 55, 59))


def tune(ch, t, v):                     # a paraphonic card: the three oscillators above its lowest note
    for k, n in enumerate(v):
        cc(ch, t, 102 + k, 64 + n - v[0])


# ------------------------------------------------------------------ the tune (bar in the section, beat, length, note)
def shape(bar, up, fall):               # two bars: the rising chord to beat 3, then the fall
    a, b, c1, top, d, e = up
    x, y, z = fall
    return [(bar, .5, .5, a), (bar, 1, .5, b), (bar, 1.5, .5, c1), (bar, 2, 1, top), (bar, 3, .5, d), (bar, 3.5, .5, e),
            (bar + 1, 0, 1.5, x), (bar + 1, 1.5, .5, y), (bar + 1, 2, 1.25, z)]


HEAD = (shape(1, (71, 76, 78, 79, 78, 76), (78, 74, 69)) + shape(3, (67, 72, 74, 76, 74, 72), (74, 71, 67))
        + shape(5, (69, 72, 76, 81, 79, 78), (79, 76, 71)))
THEME_1 = HEAD + [(7, .5, .5, 72), (7, 1, .5, 77), (7, 1.5, .5, 79), (7, 2, 1, 81), (7, 3, .5, 79), (7, 3.5, .5, 77),
                  (8, 0, 1, 78), (8, 1, .5, 75), (8, 1.5, .5, 78), (8, 2, 1.5, 83)]
CLOSE = [(7, .5, .5, 72), (7, 1, .5, 77), (7, 1.5, .5, 81), (7, 2, .5, 83), (7, 2.5, .5, 81), (7, 3, .5, 78),
         (7, 3.5, .5, 75), (8, 0, 2.5, 76)]
THEME_2 = []
for b_, s_, d_, n_ in HEAD:             # second time: the peak is picked twice
    if b_ % 2 and s_ == 2:
        THEME_2 += [(b_, 2, .75, n_), (b_, 2.75, .25, n_)]
    else:
        THEME_2.append((b_, s_, d_, n_))
REPRISE = [x for x in THEME_2 if x[0] <= 4] + [              # the reprise: known for four bars, then somewhere else
    (5, 0, 1.75, 84), (5, 1.75, .75, 83), (5, 2.5, .75, 81), (5, 3.25, .75, 76), (6, 0, .75, 79),
    (7, 0, 1.5, 81), (7, 1.5, .5, 77), (7, 2, .75, 83), (7, 2.75, .75, 81), (7, 3.5, .5, 78), (8, 0, 1.8, 76)]
TAKEOVER = [(6, 1, .5, 71), (6, 1.5, .5, 76), (6, 2, .75, 79), (6, 2.75, .25, 79), (6, 3, .5, 78), (6, 3.5, .5, 76)]
THEME_2 += CLOSE
CHORUS = [(1, 0, 1.5, 81), (1, 1.5, .5, 83), (1, 2, 1, 84), (1, 3, .5, 83), (1, 3.5, .5, 81),
          (2, 0, .5, 81), (2, .5, 2.5, 78), (2, 3, .5, 74), (2, 3.5, .5, 78),
          (3, 0, 1.5, 79), (3, 1.5, .5, 81), (3, 2, 1, 83), (3, 3, .5, 81), (3, 3.5, .5, 79),
          (4, 0, .5, 79), (4, .5, 2.75, 76),
          (5, 0, 1.5, 81), (5, 1.5, .5, 83), (5, 2, 1, 84), (5, 3, .5, 83), (5, 3.5, .5, 81),
          (6, 0, .5, 83), (6, .5, 2.5, 79), (6, 3, .5, 76), (6, 3.5, .5, 79),
          (7, 0, 1, 81), (7, 1, .5, 84), (7, 1.5, .5, 81), (7, 2, .5, 83), (7, 2.5, .5, 81), (7, 3, .5, 78),
          (7, 3.5, .5, 75), (8, 0, 2.5, 76)]
CHORUS_2 = [x for x in CHORUS if x[0] not in (5, 6)] + [      # the last time: up to the top note and down again
    (5, 0, .5, 81), (5, .5, 2.5, 84), (5, 3, 1, 86), (6, 0, .5, 86), (6, .5, 2.5, 83), (6, 3, .5, 79), (6, 3.5, .5, 81)]
CHORUS_2.sort()
BRIDGE = [(1, 0, 2, 71), (1, 2, 2, 74), (2, 0, 3, 78), (2, 3, 1, 74), (3, 0, 2, 76), (3, 2, 2, 79),
          (4, 0, 3, 78), (4, 3, 1, 74), (5, 0, 2, 79), (5, 2, 2, 83), (6, 0, 2.5, 84), (6, 2.5, .5, 83), (6, 3, 1, 79),
          (7, 0, 1.5, 81), (7, 1.5, .5, 79), (7, 2, 2, 76), (8, 0, 1, 78), (8, 1, 1, 81), (8, 2, .9, 84)]
RIFF = [(1, 0, .75, 76), (1, .75, .25, 76), (1, 1, .5, 79), (1, 1.5, .5, 76), (1, 2, .5, 74), (1, 2.5, 1.25, 71),
        (2, 0, .75, 76), (2, .75, .25, 76), (2, 1, .5, 79), (2, 1.5, .5, 81), (2, 2, .5, 79), (2, 2.5, 1.25, 76)]
TURN = [(1, 0, .5, 77), (1, .5, .5, 81), (1, 1, .5, 77), (1, 1.5, .5, 72), (1, 2, .5, 71), (1, 2.5, .5, 75),
        (1, 3, .75, 78)]


def at(bar0, phrase):
    return [(bar0 + b - 1, s, d, n + tr(bar0 + b - 1)) for b, s, d, n in phrase]


def scale_at(bar, beat):                # E natural minor bent to the chord: F with F, D# with B7
    s = {4, 6, 7, 9, 11, 0, 2}
    name = FORM[bar - 1].split()
    name = name[int(beat >= 2) if len(name) == 2 else 0]
    if name == "F":
        s = s - {6} | {5}
    if name == "B7":
        s = s - {2} | {3}
    return {(x + tr(bar)) % 12 for x in s}


def below(bar, beat, d, n):
    """The second guitar's note under the tune: a chord tone on the longer notes and main beats, else a scale third."""
    if d >= 1 or beat in (0, 2):
        k = n - 3
        while k % 12 not in pcs_at(bar, beat):
            k -= 1
        return k
    k, steps, sc = n, 0, scale_at(bar, beat)
    while steps < 2:
        k -= 1
        steps += k % 12 in sc
    return k


def accent(beat):
    return 6 if beat == 0 else 3 if beat == 2 else 0 if beat == int(beat) else -5


def play(ch, phrase, vel, gate=0.88, grace=None, trem_from=999, held=None):
    """grace: the bar the phrase starts in, its bars 1 and 5 get a hammer-on; held: CC 11 of the lead, for a bend into
    the held notes and a slight decay on them."""
    for bar, s, d, n in phrase:
        t = t_of(bar, s)
        v = vel + accent(s) + rnd.uniform(-2, 2)
        if d >= 2.5 and bar >= trem_from:                      # tremolo picking: sixteenths, swelling
            k = int(d * 4)
            for i in range(k):
                note(ch, t + i * Q / 4, Q / 4 * 0.8, n, v - 14 * math.sin(math.pi * i / k) + (4 if i % 4 == 0 else 0))
            continue
        if grace and s == 2 and (bar - grace) % 4 == 0 and d >= .75:   # hammered on from the scale tone below
            g = n - 1
            while g % 12 not in scale_at(bar, s):
                g -= 1
            cc(ch, t - 0.004, 68, 127)
            note(ch, t, 0.085, g, v)
            note(ch, t + 0.06, d * Q * gate - 0.06, n, v)
            cc(ch, t + d * Q * gate + 0.004, 68, 0)
        else:
            note(ch, t, d * Q * gate, n, v)
        end = t + d * Q * gate
        if d >= 2.5:                                           # a held note: the vibrato comes in late
            ramp(ch, t + 0.5, end - 0.05, 1, lambda x: 34 * x)
            cc(ch, end + 0.02, 1, 0)
            if held:
                g = n - 1
                while g % 12 not in scale_at(bar, s):
                    g -= 1
                bend(ch, t - 0.004, g - n)                     # from the scale tone below, a half or whole step
                for i in range(1, 9):
                    bend(ch, t + 0.04 + 0.022 * i, (g - n) * (1 - i / 8) ** 1.3)
                ramp(ch, t + 0.4, end - 0.05, 11, lambda x: held * (1 - 0.16 * x))
                cc(ch, end + 0.03, 11, held)


def lead_sound(bar, beat, level, cutoff=None):
    cc(LEAD, t_of(bar, beat) - 0.01, 11, level)
    if cutoff:
        cc(LEAD, t_of(bar, beat) - 0.01, 74, cutoff)


def harmony(phrase):
    return [(b, s, d, below(b, s, d, n)) for b, s, d, n in phrase]


def answer(bar):
    """The riff's first bar on this bar's chord, from beat 2: root, root, third, root, the step below, fifth."""
    _, _, r, tones = chord_at(bar, 1)
    lo = 60 + (r - 60) % 12
    k = lo - 1
    while k % 12 not in scale_at(bar, 1):
        k -= 1
    return [(bar, 1, .75, lo), (bar, 1.75, .25, lo), (bar, 2, .5, lo + tones[1]), (bar, 2.5, .5, lo), (bar, 3, .5, k),
            (bar, 3.5, .5, lo + tones[2] - 12)]


def wah(a, b):                          # the pedal rocks once per beat; then the patch's own values again
    cc(GTR, a - 0.01, 71, 60)
    ramp(GTR, a, b, 74, lambda x: 81 - 11 * math.cos(2 * math.pi * x * (b - a) / Q), 0.05)
    cc(GTR, b + 0.05, 74, 81)
    cc(GTR, b + 0.05, 71, 32)


def guitars():
    lead_sound(1, 0, 104, 74)
    play(GTR, at(1, RIFF), 92)
    play(GTR, at(3, RIFF[:6]) + at(4, TURN), 92)
    wah(t_of(1), t_of(4, 3.7))
    play(LEAD, at(5, THEME_1), 102, grace=5)
    for bar in (6, 8, 10):                                     # the answers: up the chord in the tune's gap
        low = min(n for n in range(64, 76) if n % 12 in pcs_at(bar, 3))
        up = [n for n in range(low, low + 13) if n % 12 in pcs_at(bar, 3)]
        play(GTR, [(bar, 3, .25, up[0]), (bar, 3.25, .25, up[1]), (bar, 3.5, .5, up[2])], 86)
    play(GTR, [(12, 3.5, .5, 75)], 80)
    play(LEAD, at(13, THEME_2), 103, grace=13)
    play(GTR, harmony(at(13, THEME_2)), 72)
    play(GTR, at(21, RIFF), 98)                                # the break
    wah(t_of(21), t_of(22, 3.7))
    lead_sound(22, 3, 109, 75)
    play(LEAD, [(22, 3, .5, 76), (22, 3.5, .5, 79)], 100)
    play(LEAD, at(23, CHORUS), 105, held=109)
    play(GTR, harmony([x for x in at(23, CHORUS) if x[0] in (23, 25, 27, 29, 30)]), 72)
    for bar in (24, 26, 28):
        play(GTR, answer(bar), 84)
    prog(LEAD, t_of(30, 3.45), "flugel_dac")                   # the bridge: the horn
    lead_sound(30, 3.6, 120)
    play(LEAD, at(31, BRIDGE), 104, gate=0.95)
    for bar in (32, 34, 36):
        tones = [n for n in range(59, 72) if n % 12 in pcs_at(bar, 2)][-3:]
        play(GTR, [(bar, 1.5, .5, tones[0]), (bar, 2, .5, tones[1]), (bar, 2.5, .75, tones[2])], 68)
    prog(LEAD, t_of(38, 3.9), "lead_dac")
    lead_sound(39, 0, 107, 75)
    play(GTR, [(38, 3, .25, 69), (38, 3.25, .25, 72), (38, 3.5, .5, 74)], 88)
    play(LEAD, at(39, REPRISE), 105, grace=39)
    play(GTR, harmony([x for x in at(39, REPRISE) if x[0] in (43, 45, 46)]), 74)
    play(GTR, at(39, TAKEOVER), 100)
    lead_sound(47, 0, 113, 76)
    play(LEAD, at(47, CHORUS_2), 107, held=113, trem_from=51)
    play(GTR, harmony([x for x in at(47, CHORUS_2) if x[0] not in (48, 50, 52)]), 74)
    for bar in (48, 50, 52):
        play(GTR, answer(bar), 86)
    lead_sound(55, 0, 108, 75)
    coda = at(55, RIFF) + at(57, TURN)
    play(LEAD, coda, 105)
    play(GTR, [(b, s, d, n - 12) for b, s, d, n in coda], 92)
    wah(t_of(55), t_of(57, 3.7))


# ------------------------------------------------------------------ organ, sequencer, pad
def organ():
    for bar in range(3, 58):
        sec = section(bar)
        if sec == "break" or sec == "bridge" and bar < 35:
            continue
        vel = dict(intro=72, A=72, A2=71, B=67, bridge=60, A3=72, B2=70, coda=74)[sec]
        for beat, L, _, _ in segs(bar):
            v = ORG_V[bar, beat]
            tune(ORGAN, t_of(bar, beat) + 0.02, v)
            for i in range(2 if bar == 46 else int(L)):        # bar 46: the stop
                note(ORGAN, t_of(bar, beat + i + .5), Q * 0.24, v[0], vel + (4 if i % 2 else 0) + rnd.uniform(-3, 3))


def sequencer():
    def tones(bar, beat):
        return [n for n in range(52, 80) if n % 12 in pcs_at(bar, beat)]

    for bar in [b for b in range(17, 57) if b not in (21, 22, 39, 40, 41, 42, 46)]:
        sec = section(bar)
        if sec in ("A2", "A3", "coda") or 47 <= bar <= 50:
            pat = [(0, 0), (.75, 1), (1.5, 2), (2, 3), (2.75, 2), (3.5, 1)]
        else:
            pat = [(i / 2, k) for i, k in enumerate((0, 2, 1, 3, 2, 4, 3, 1))]
        vel = dict(A2=68, B=65, bridge=76, A3=68, B2=68, coda=72)[sec]
        for s, k in pat:
            note(SEQ, t_of(bar, s), Q * 0.36, tones(bar, s)[k], vel + (6 if s in (0, 2) else 0) + rnd.uniform(-3, 3))
    for a, b, lo, hi in ((17, 21, 40, 54), (23, 31, 50, 58), (31, 35, 46, 62), (35, 39, 62, 74), (43, 47, 50, 56),
                         (47, 55, 52, 60), (55, 57, 60, 64)):
        ramp(SEQ, t_of(a) - 0.01, t_of(b) - 0.08, 74, lambda x: lo + (hi - lo) * x, 0.1)
    ramp(SEQ, t_of(35), t_of(39) - 0.1, 71, lambda x: 76 + 20 * x ** 1.2, 0.15)   # towards whistling, and back
    cc(SEQ, t_of(39) + 0.3, 71, 76)


def pad():
    peak = dict(intro=74, A=54, A2=60, B=76, bridge=94, A3=66, B2=80, coda=80)
    for bar in range(1, 58):
        for beat, L, _, _ in segs(bar):
            if bar in (2, 21, 22, 39, 40, 41, 42):
                continue
            t0 = t_of(bar, beat)
            t1 = t_of(bar + 1 if bar == 1 else bar, 1.8 if bar == 46 else beat + L) - 0.1
            v = PAD_V[bar, beat]
            hi = peak[section(bar)]
            tune(PAD, t0 - 0.003, v)
            note(PAD, t0, t1 - t0, v[0], 72)
            ramp(PAD, t0 + 0.001, t1, 11, lambda x: hi * ((0.1 + 0.9 * x) if bar == 1
                                                           else 0.72 + 0.28 * math.sin(math.pi * x)), 0.08)
    ramp(PAD, t_of(31), t_of(39) - 0.1, 74, lambda x: 62 + 18 * x, 0.1)
    cc(PAD, t_of(42), 74, 67)


# ------------------------------------------------------------------ bass and percussion
def root_of(r):
    return 33 + (r - 33) % 12                                  # A1 ... G#2


def bass():
    def b(bar, s, d, n, v):
        note(BASS, t_of(bar, s), d * Q * 0.9, n, v + rnd.uniform(-2, 2))

    for bar in range(3, 58):
        sg, sec = segs(bar), section(bar)
        nxt = root_of(segs(bar + 1)[0][2])
        r = root_of(sg[0][2])
        fifth = r + 7 if r <= 38 else r - 5
        if bar == 46:                                          # the stop
            b(bar, 0, 1.8, r, 102)
        elif len(sg) == 2:
            r2 = root_of(sg[1][2])
            b(bar, 0, 1.4, r, 100)
            b(bar, 1.5, .5, fifth, 84)
            b(bar, 2, 1, r2, 98)
            b(bar, 3, 1, r2 + 7 if r2 <= 38 else r2 - 5, 90)
        elif sec == "bridge" and bar < 35:                     # long notes under the horn
            b(bar, 0, 2.8, r, 94)
            b(bar, 3, 1, fifth, 82)
        else:
            third = r + sg[0][3][1]
            b(bar, 0, 1.5, r, 102)
            b(bar, 2, 1, fifth, 92)
            if bar % 2 or nxt == r or bar in (12, 38):         # 12, 38: the leading note, held into the next root
                b(bar, 3, 1, third, 90)
            else:                                              # a step into the next bar, from its scale
                b(bar, 3, .5, third, 88)
                sc = scale_at(*((bar, 3) if len(sg[0][3]) == 4 else (bar + 1, 0)))
                k = nxt + (1 if third > nxt else -1)
                while k % 12 not in sc:
                    k += 1 if third > nxt else -1
                b(bar, 3.5, .5, k, 84)


def percussion():
    def drum(bar, s, n, v):
        note(DRUM, t_of(bar, s), 0.08, n, v + rnd.uniform(-3, 3))

    def scrape(bar, s, d, n, v):
        note(SCRAPE, t_of(bar, s), d, n, v + rnd.uniform(-3, 3))

    for bar in range(1, 58):
        sec = section(bar)
        fill = bar in (4, 12, 22, 30, 46, 54)
        light = sec == "bridge"
        if bar >= 3 and not light or bar in (35, 36, 37):
            drum(bar, 0, 35, 112)
            if bar != 46:
                drum(bar, 2, 35, 106)
        if bar == 38:                                          # the build: congas climbing in sixteenths
            for i in range(12):
                drum(bar, i / 4, (45, 45, 50, 45)[i % 4] + 2 * (i // 4), 66 + 3 * i)
            drum(bar, 3, 57, 104)
            drum(bar, 3.5, 52, 108)
        elif fill:
            drum(bar, 1.5, 52, 84)
            for s, n, v in ((2.5, 55, 84), (3, 55, 92), (3.25, 52, 86), (3.5, 48, 98), (3.75, 45, 100)):
                drum(bar, s, n, v)
        else:
            for s, n, v in ((1.5, 52, 82), (3, 47, 88), (3.5, 47, 80)):
                drum(bar, s, n, v)
            if sec in ("B", "B2", "A3") or light:
                drum(bar, 2.75, 55, 62)
        if light and bar < 35:                                 # only a soft tick on 2 and 4
            for s in (1, 3):
                scrape(bar, s, 0.04, 90, 44)
            continue
        soft = 0.8 if sec == "intro" or light else 1.0
        for q in range(2 if bar == 46 else 4):
            if q % 2 and (sec in ("B", "B2", "coda") or 43 <= bar <= 46):
                scrape(bar, q, 0.13, 62, 90 if sec != "B2" else 96)
            else:
                scrape(bar, q, 0.11, 82, 58 * soft)
            rise = 6 * q if bar == 38 else 0
            scrape(bar, q + .5, 0.035, 90, 50 * soft + rise)
            scrape(bar, q + .75, 0.03, 90, 40 * soft + rise)


# ------------------------------------------------------------------ the piece
for k_, pan_ in enumerate(PANS):
    cc(k_, 0.002 * k_, 10, pan_)
    cc(k_, 0.002 * k_, 11, 127 if k_ != PAD else 8)
guitars()
organ()
sequencer()
pad()
bass()
percussion()

# the end: a short G minor chord on 1, a breath, the last one on 3, ringing out
for beat_, dur_, v_ in ((0, 0.3, 104), (2, 5.2, 108)):
    t_ = t_of(58, beat_)
    tune(ORGAN, t_ - 0.004, ORG_V[58, 0.0])
    note(LEAD, t_, dur_ * Q, 79, v_)
    note(GTR, t_, dur_ * Q, 70, v_ - 22)
    note(ORGAN, t_, dur_ * Q, ORG_V[58, 0.0][0], v_ - 22)
    note(BASS, t_, dur_ * Q, 43 if beat_ == 0 else 31, 104)
    note(DRUM, t_ + 0.001, 0.08, 35, 116)
    note(SCRAPE, t_ + 0.001, 0.16, 62, 92)
note(SEQ, t_of(58), 0.18, 55, 84)
for i_, n_ in enumerate((55, 58, 62, 67, 70, 74, 79)):         # the sequencer runs up once through the last chord
    note(SEQ, t_of(58, 2 + i_ / 2), Q * 0.4, n_, 80 - 5 * i_)
tune(PAD, t_of(58, 2) - 0.006, PAD_V[58, 0.0])
cc(PAD, t_of(58, 2) - 0.006, 11, 100)
note(PAD, t_of(58, 2), 5.2 * Q, PAD_V[58, 0.0][0], 76)
for k_ in range(8):
    top_ = 100 if k_ == PAD else 108 if k_ == LEAD else 127
    ramp(k_, t_of(59) + 0.004 * k_, t_of(59, 3.1), 11, lambda x: top_ * (1 - x) ** 1.3)
t_fin = t_of(59, 3.2) + 4.5                                    # CC 11 stays at 0 until the last release has died
for k_ in (ORGAN, SEQ, PAD, LEAD, GTR):                        # their own tuning and cutoff again, still silent
    prog(k_, t_fin - 0.2, PROGRAMS[k_])
for k_ in range(8):                                            # leave the cards as found
    for num_, val_ in ((11, 127), (10, PANS[k_]), (1, 0), (68, 0)):
        cc(k_, t_fin + 0.004 * k_, num_, val_)
    bend(k_, t_fin + 0.004 * k_, 0)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default="chicha.json")
    a = ap.parse_args()
    by_ms = {}
    for t, o, m in sorted(ev, key=lambda e: (e[0], e[1])):
        by_ms.setdefault(int(round(max(0.0, t) * 1000)), []).append((o, m))
    events = [[ms, sum((m for _, m in sorted(by_ms[ms], key=lambda e: e[0])), [])] for ms in sorted(by_ms)]
    d = dict(title="Luciernaga Electrica (psychedelic cumbia)", poly=False, programs=[P[p] for p in PROGRAMS], pans=PANS,
             events=events, length_ms=events[-1][0])
    json.dump(d, open(a.out, "w"))
    n_msg = sum(1 for _, m in events for b in m if b & 0x80)
    print(f"{a.out}: {len(events)} event times, {n_msg} messages, {d['length_ms'] / 1000:.1f} s; "
          f"peak {max(sum(1 for b in m if b & 0x80) for _, m in events)} messages in one ms")


if __name__ == "__main__":
    main()
