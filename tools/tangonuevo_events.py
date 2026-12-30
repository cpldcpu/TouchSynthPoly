#!/usr/bin/env python3
"""Tango del Silicio -- an original Argentine Tango Nuevo piece for TouchSynth Poly's eight cards -> an event file for
bp_play.py. C minor (modulating to Eb major / Ab major in the cantabile episode), 116 bpm, about 120 s.

    python3 tools/tangonuevo_events.py [--out tangonuevo.json]

Parts mode (channel k -> card k+1). Cards:
  1  violin lead (song_dac): singing melody, CC 68 legato portamento, pitch-bend scoops, CC 1 vibrato swells
  2  bandoneon / flugelhorn (pulse_dac -> flugel_dac in B -> pulse_dac in C/A3/Coda): sharp rhythmic counterlines,
     lyrical cantabile solo in B1, fugato dominant answer, virtuosic 16th-note variacion in A3
  3  paraphonic bandoneon chords / dark strings (chord_dac -> xmstr_dac in B -> chord_dac in C/A3/Coda): three-note
     voice-led chords via CC 102-104 with analog filter bellows sweeps (CC 74 / 71)
  4  tango piano / midnight electric piano (ep_dac -> rhodes_dac in B -> ep_dac in C/A3/Coda): percussive syncopa
     accompaniment, broken chords in B, rhythmic counterpoint in the fugato and finale
  5  guitarra criolla (harp_dac): dark plucked 3-3-2 bordoneo arpeggios and the opening fugato subject
  6  bombo / percussion & cello stack (kick_dac -> stack_dac in B2 -> kick_dac in C/A3/Coda): deep 3-3-2 body knocks,
     tom fills, and a bowed cello counter-voice during the romantic climax
  7  contrabass (fretless_dac): descending chromatic basslines, marcato en cuatro, and gliding arrastre pickups
  8  lija / tango percussion (brush_dac -> kit_dac in C/A3/Coda): brushed snare lija scrapes on the upbeats in A/B,
     switching to crisp snare, rim and 16th hi-hats from the fugato climax through the finale

Form (58 bars of 4/4, ~2.07 s per bar):
  1-4    Introduccion (Llamado): C minor pedal, arrastre bass slides, 3-3-2 bandoneon stabs, guitar bordoneo, violin sigh
  5-12   Tema A1 (Milonga del Acero): 3-3-2 groove, chromatic descending bass (Cm - G7/B - Cm/Bb - F7/A - Abmaj7 - G7b9
         - Fm7 - Dm7b5 - G7 - Cm - Ab7 - D7/F# - G7b9), violin theme answered by bandoneon counter-melody
  13-20  Tema A2 (Marcato en Cuatro): driving four-to-the-bar pulse, secondary dominant twist (C7/E -> Fm, A7/C# ->
         Dm7b5 -> G7b9 -> Cm), high C6 crest, contrabass and guitar pickup modulating to Eb major
  21-28  Seccion B1 (Nocturno Cantabile): intimate Eb major -> Ab major / Abm6 modal mixture -> G7b9; flugelhorn solo
         answered by singing violin over dark paraphonic strings, warm Rhodes and soft brush swishes
  29-36  Seccion B2 (Pasion Creciente): Abmaj7 -> Dbmaj7 -> Gm7b5 - C7b9 -> Fm9 -> Dm7b5 - G7 -> Cm -> G7b9; full
         duet with added cello stack, building to a dramatic bar 36 Gran Pausa
  37-44  Seccion C (Fugato Electrico): syncopated 2-bar fugato subject entering solo on guitar (Cm), answered by
         bandoneon (Gm, filter & resonance sweeping open), violin (Cm high) with paraphonic stabs & drums, converging
         into chromatic stretto over a pounding G7b9 pedal
  45-52  Tema A3 (Variacion y Apoteosis): full-ensemble reprise with violin soaring to D6 and bandoneon unleashing a
         dazzling 16th-note tango variacion
  53-58  Coda (Chan-Chan): fortissimo Llamado over C pedal (Cm - Fm/C - Db/C - G7b9/C), hushed slowing echo, tense
         G7b9 swell into the traditional sharp tango "Chan-Chan!" ending resolving to a wide Cm9 chord that fades out

Composed by Gemini 4 Neon (Google) from tools/compose_brief.md (2026-12-12).
"""
import argparse
import json
import math
import random

BPM = 116
Q = 60.0 / BPM
BAR = 4 * Q
S16 = Q / 4

P = dict(
    ep_dac=28,
    song_dac=29,
    harp_dac=30,
    kick_dac=32,
    kit_dac=33,
    stack_dac=34,
    pulse_dac=43,
    chord_dac=44,
    xmstr_dac=49,
    fretless_dac=50,
    brush_dac=51,
    rhodes_dac=53,
    flugel_dac=54,
)

INIT_PROGS = [
    "song_dac", "pulse_dac", "chord_dac", "ep_dac",
    "harp_dac", "kick_dac", "fretless_dac", "brush_dac",
]
INIT_PANS = [44, 84, 26, 98, 108, 56, 64, 72]

ev = []  # (t_sec, order, [midi bytes]); order: 0 prog, 1 cc/bend, 2 note off, 3 note on
rnd = random.Random(27)
para_state = {}


def t_of(bar, beat=0.0):
    return (bar - 1) * BAR + beat * Q


def prog(ch, t, name):
    ev.append((max(0.0, t), 0, [0xC0 | ch, P[name]]))
    para_state.pop(ch, None)


def cc(ch, t, num, v):
    ev.append((max(0.0, t), 1, [0xB0 | ch, num, int(max(0, min(127, round(v))))]))


def bend(ch, t, v):
    b = int(max(0, min(16383, round(8192 + v * 8191))))
    ev.append((max(0.0, t), 1, [0xE0 | ch, b & 127, b >> 7]))


def note(ch, t, dur, n, v):
    t0 = max(0.0, t)
    d = max(0.015, dur)
    vel = int(max(1, min(127, round(v))))
    ev.append((t0, 3, [0x90 | ch, n, vel]))
    ev.append((t0 + d, 2, [0x80 | ch, n, 0]))


def ramp(ch, t0, t1, num, fn, step=0.06):
    if t1 - t0 < 0.03:
        cc(ch, t0, num, fn(1.0))
        return
    k = max(1, int((t1 - t0) / step))
    for i in range(k + 1):
        x = i / k
        cc(ch, t0 + x * (t1 - t0), num, fn(x))


def bend_ramp(ch, t0, t1, fn, step=0.02):
    if t1 - t0 < 0.02:
        bend(ch, t0, fn(1.0))
        return
    k = max(1, int((t1 - t0) / step))
    for i in range(k + 1):
        x = i / k
        bend(ch, t0 + x * (t1 - t0), fn(x))


# ------------------------------------------------------------------ harmony dictionary
# bass: contrabass root (sweet spot 33..48); alt: fifth / secondary bass note;
# para: (base_midi, (off0, off1, off2)) for CC 102-104 paraphonic 3-note voice-led chord;
# arp: 6 chord tones (low -> high) for guitar bordoneo, piano, and variacion.
CH = {
    "Cm":      dict(bass=36, alt=43, para=(60, (0, 3, 7)),  arp=(48, 55, 60, 63, 67, 72)),
    "Cm9":     dict(bass=36, alt=43, para=(63, (0, 4, 11)), arp=(48, 55, 62, 63, 67, 74)),
    "G7/B":    dict(bass=35, alt=43, para=(59, (0, 3, 6)),  arp=(47, 53, 55, 59, 62, 65)),
    "Cm/Bb":   dict(bass=34, alt=43, para=(58, (0, 5, 9)),  arp=(46, 55, 58, 60, 63, 67)),
    "F7/A":    dict(bass=33, alt=41, para=(57, (0, 6, 8)),  arp=(45, 53, 57, 60, 63, 65)),
    "Abmaj7":  dict(bass=44, alt=39, para=(56, (0, 4, 11)), arp=(44, 51, 56, 60, 63, 67)),
    "Ab7":     dict(bass=44, alt=39, para=(56, (0, 4, 10)), arp=(44, 51, 56, 60, 63, 66)),
    "Abm6":    dict(bass=44, alt=39, para=(56, (0, 3, 9)),  arp=(44, 51, 56, 59, 63, 65)),
    "G7b9":    dict(bass=43, alt=38, para=(59, (0, 6, 9)),  arp=(43, 50, 55, 59, 65, 68)),
    "G7":      dict(bass=43, alt=38, para=(59, (0, 3, 6)),  arp=(43, 50, 55, 59, 62, 65)),
    "G7sus4":  dict(bass=43, alt=38, para=(60, (0, 2, 5)),  arp=(43, 50, 55, 60, 62, 65)),
    "Fm7":     dict(bass=41, alt=36, para=(56, (0, 4, 7)),  arp=(41, 48, 53, 56, 60, 63)),
    "Fm/Eb":   dict(bass=39, alt=36, para=(56, (0, 4, 9)),  arp=(39, 48, 53, 56, 60, 65)),
    "Fm9":     dict(bass=41, alt=36, para=(56, (0, 7, 11)), arp=(41, 48, 56, 60, 63, 67)),
    "Fm6":     dict(bass=41, alt=36, para=(56, (0, 6, 9)),  arp=(41, 48, 53, 56, 62, 65)),
    "Dm7b5":   dict(bass=38, alt=44, para=(60, (0, 5, 8)),  arp=(38, 44, 50, 53, 60, 65)),
    "D7/F#":   dict(bass=42, alt=38, para=(60, (0, 2, 6)),  arp=(42, 50, 54, 57, 60, 66)),
    "C7/E":    dict(bass=40, alt=36, para=(58, (0, 2, 6)),  arp=(40, 48, 52, 55, 58, 64)),
    "A7/C#":   dict(bass=37, alt=45, para=(57, (0, 4, 10)), arp=(37, 45, 52, 57, 61, 67)),
    "Ebmaj7":  dict(bass=39, alt=34, para=(55, (0, 3, 7)),  arp=(39, 46, 51, 55, 58, 62)),
    "Cm7":     dict(bass=36, alt=43, para=(55, (0, 3, 8)),  arp=(36, 43, 48, 55, 58, 63)),
    "Bb13":    dict(bass=34, alt=41, para=(56, (0, 6, 11)), arp=(34, 41, 46, 56, 62, 67)),
    "Bb7b9":   dict(bass=34, alt=41, para=(56, (0, 4, 6)),  arp=(34, 41, 46, 56, 59, 62)),
    "Eb7/G":   dict(bass=43, alt=39, para=(55, (0, 6, 8)),  arp=(43, 49, 51, 55, 61, 63)),
    "Eb/G":    dict(bass=43, alt=39, para=(55, (0, 3, 8)),  arp=(43, 46, 51, 55, 58, 63)),
    "Dbmaj7":  dict(bass=37, alt=44, para=(56, (0, 4, 9)),  arp=(37, 44, 49, 56, 60, 65)),
    "Gm7b5":   dict(bass=43, alt=37, para=(58, (0, 3, 7)),  arp=(43, 49, 53, 58, 61, 65)),
    "C7b9":    dict(bass=36, alt=43, para=(58, (0, 3, 6)),  arp=(36, 43, 52, 58, 61, 64)),
    "Gm":      dict(bass=43, alt=38, para=(55, (0, 3, 7)),  arp=(43, 50, 55, 58, 62, 67)),
    "Db/C":    dict(bass=36, alt=36, para=(56, (0, 5, 9)),  arp=(36, 49, 53, 56, 61, 65)),
    "Fm/C":    dict(bass=36, alt=36, para=(56, (0, 4, 9)),  arp=(36, 48, 53, 56, 60, 65)),
    "G7b9/C":  dict(bass=36, alt=36, para=(59, (0, 6, 9)),  arp=(36, 47, 55, 59, 65, 68)),
}


def para_note(ch, t, dur, chord_name, vel):
    base, offs = CH[chord_name]["para"]
    if para_state.get(ch) != offs:
        tc = max(0.0, t - 0.014)
        cc(ch, tc, 102, 64 + offs[0])
        cc(ch, tc, 103, 64 + offs[1])
        cc(ch, tc, 104, 64 + offs[2])
        para_state[ch] = offs
    note(ch, t, dur, base, vel)


def play_melody(ch, items, vel_base=92, legato=True, vib=True, oct_shift=0):
    """items: list of (bar, beat, dur_beats, pitch) or (bar, beat, dur_beats, pitch, vel_off, scoop)."""
    for i, it in enumerate(items):
        bar, beat, db, n = it[0], it[1], it[2], it[3] + 12 * oct_shift
        voff = it[4] if len(it) > 4 else 0
        scoop = it[5] if len(it) > 5 else 0.0
        t = t_of(bar, beat)
        d = db * Q
        overlap = False
        if legato and i + 1 < len(items):
            nb, nbt, _, nn = items[i + 1][0], items[i + 1][1], items[i + 1][2], items[i + 1][3] + 12 * oct_shift
            t_next = t_of(nb, nbt)
            if abs((t + d) - t_next) < 0.025 and nn != n:
                overlap = True
        gate = d + 0.032 if overlap else max(0.04, d - 0.045)
        vel = vel_base + voff + (6 if beat == 0 else 0) + rnd.uniform(-2, 2)
        note(ch, t, gate, n, vel)
        if scoop != 0.0:
            bend(ch, max(0.0, t - 0.012), scoop)
            bend_ramp(ch, t, t + min(0.16, d * 0.4), lambda x, s=scoop: s * (1.0 - x) ** 1.4, step=0.02)
        if vib and db >= 1.5:
            t_v0 = t + 0.18
            t_v1 = t + d - 0.10
            if t_v1 - t_v0 >= 0.08:
                peak = 88 if db >= 2.0 else 72
                ramp(ch, t_v0, t_v1, 1, lambda x, pk=peak: pk * x ** 1.3, step=0.06)
                cc(ch, t + d - 0.02, 1, 0)


# ------------------------------------------------------------------ accompaniment pattern builders
def bass_332(bar, ch1, ch2=None, vel=98, arrastre=False):
    """3-3-2 tango contrabass groove (beats 0, 1.5, 3) with optional gliding arrastre into beat 1."""
    r1 = CH[ch1]["bass"]
    a1 = CH[ch1]["alt"]
    r2 = CH[ch2]["bass"] if ch2 else r1
    if arrastre:
        approach = max(31, r1 - 5)
        note(6, t_of(bar, 0.0) - S16, S16 + 0.025, approach, vel * 0.72)
    note(6, t_of(bar, 0.0), 1.30 * Q, r1, vel + 4)
    if ch2:
        note(6, t_of(bar, 1.5), 0.42 * Q, a1, vel * 0.80)
        note(6, t_of(bar, 2.0), 0.90 * Q, r2, vel + 2)
        note(6, t_of(bar, 3.0), 0.68 * Q, CH[ch2]["alt"], vel * 0.86)
    else:
        note(6, t_of(bar, 1.5), 1.30 * Q, a1, vel * 0.88)
        note(6, t_of(bar, 3.0), 0.68 * Q, r1 + 12 if r1 <= 38 else r1, vel * 0.84)


def bass_marcato(bar, ch1, ch2=None, vel=104, arrastre=False):
    """Marcato en cuatro: driving four-to-the-bar tango contrabass."""
    r1, a1 = CH[ch1]["bass"], CH[ch1]["alt"]
    r2, a2 = (CH[ch2]["bass"], CH[ch2]["alt"]) if ch2 else (r1, a1)
    if arrastre:
        approach = max(31, r1 - 5)
        note(6, t_of(bar, 0.0) - S16, S16 + 0.025, approach, vel * 0.75)
    notes = [(0.0, r1, 1.04), (1.0, a1, 0.84), (2.0, r2, 0.98), (3.0, a2, 0.86)]
    for bt, n, sc in notes:
        note(6, t_of(bar, bt), 0.72 * Q, n, vel * sc + rnd.uniform(-2, 2))


def chords_332(bar, ch1, ch2=None, vel=84):
    """Paraphonic bandoneon 3-3-2 stabs on Card 3."""
    if ch2:
        para_note(2, t_of(bar, 0.0), 1.25 * Q, ch1, vel + 4)
        para_note(2, t_of(bar, 1.5), 0.38 * Q, ch1, vel * 0.78)
        para_note(2, t_of(bar, 2.0), 0.88 * Q, ch2, vel + 2)
        para_note(2, t_of(bar, 3.0), 0.75 * Q, ch2, vel * 0.86)
    else:
        para_note(2, t_of(bar, 0.0), 1.25 * Q, ch1, vel + 4)
        para_note(2, t_of(bar, 1.5), 1.25 * Q, ch1, vel * 0.92)
        para_note(2, t_of(bar, 3.0), 0.75 * Q, ch1, vel * 0.86)


def chords_marcato(bar, ch1, ch2=None, vel=90):
    """Marcato en cuatro paraphonic bandoneon punches on Card 3."""
    c2 = ch2 or ch1
    for bt, cn, sc in ((0.0, ch1, 1.04), (1.0, ch1, 0.78), (2.0, c2, 0.98), (3.0, c2, 0.80)):
        para_note(2, t_of(bar, bt), 0.62 * Q, cn, vel * sc + rnd.uniform(-2, 2))


def guitar_332(bar, ch1, ch2=None, vel=82):
    """Dark plucked guitarra criolla bordoneo arpeggios on Card 5."""
    a1 = CH[ch1]["arp"]
    a2 = CH[ch2]["arp"] if ch2 else a1
    if ch2:
        pat = [
            (0.0, a1[0], 1.02), (0.5, a1[2], 0.74), (1.0, a1[3], 0.80), (1.5, a1[4], 0.92),
            (2.0, a2[0], 1.00), (2.5, a2[2], 0.76), (3.0, a2[4], 0.90), (3.5, a2[3], 0.74),
        ]
    else:
        pat = [
            (0.0, a1[0], 1.02), (0.5, a1[2], 0.72), (1.0, a1[3], 0.78), (1.5, a1[4], 0.96),
            (2.0, a1[5], 0.78), (2.5, a1[3], 0.74), (3.0, a1[4], 0.92), (3.5, a1[2], 0.76),
        ]
    for bt, n, sc in pat:
        note(4, t_of(bar, bt), 0.44 * Q, n, vel * sc + rnd.uniform(-3, 3))


def piano_tango(bar, ch1, ch2=None, vel=84, marcato=False):
    """Percussive tango piano syncopa and rhythmic fills on Card 4 (ep_dac)."""
    a1 = CH[ch1]["arp"]
    a2 = CH[ch2]["arp"] if ch2 else a1
    if marcato:
        pat = [
            (0.0, a1[1], 0.35, 1.02), (0.5, a1[3], 0.30, 0.74), (1.0, a1[4], 0.35, 0.86),
            (1.5, a1[2], 0.30, 0.76), (2.0, a2[1], 0.35, 0.98), (2.5, a2[4], 0.30, 0.78),
            (3.0, a2[5], 0.35, 0.90), (3.5, a2[3], 0.30, 0.80),
        ]
    else:
        pat = [
            (0.0, a1[1], 0.45, 1.00), (0.75, a1[3], 0.25, 0.72), (1.5, a1[4], 0.45, 0.94),
            (2.0, a2[2], 0.35, 0.80), (2.75, a2[3], 0.25, 0.72), (3.0, a2[5], 0.45, 0.90),
            (3.5, a2[4], 0.30, 0.78),
        ]
    for bt, n, db, sc in pat:
        note(3, t_of(bar, bt), db * Q, n, vel * sc + rnd.uniform(-3, 3))


def perc_a(bar, marcato=False, fill=False, vel=1.0):
    """Card 6 (kick_dac bombo/toms) and Card 8 (brush_dac lija scrapes & taps) for A1/A2."""
    # bombo on Card 6
    kicks = (0.0, 1.0, 2.0, 3.0) if marcato else (0.0, 1.5, 3.0)
    for bt in kicks:
        if fill and bt >= 3.0:
            continue
        v = (112 if bt == 0.0 else (96 if bt in (1.5, 2.0) else 86)) * vel
        note(5, t_of(bar, bt), 0.09, 36 if bt == 0.0 else 34, v)
    if fill:
        for s, n in ((12, 52), (13, 48), (14, 45), (15, 41)):
            note(5, t_of(bar) + s * S16, 0.08, n, 100 * vel)
    # brush_dac lija scrapes (long gate on upbeat before beats 1 & 3) and crisp taps on Card 8
    taps = [
        (0.0, 0.04, 66, 62), (0.5, 0.04, 68, 48), (1.0, 0.05, 64, 68),
        (1.5, 0.16, 60, 96),  # lija scrape into beat 3!
        (2.0, 0.04, 66, 64), (2.5, 0.04, 68, 50), (3.0, 0.05, 64, 70),
        (3.5, 0.17, 60, 102),  # lija scrape into next bar's beat 1!
    ]
    for bt, dur, n, v in taps:
        note(7, t_of(bar, bt), dur, n, v * vel + rnd.uniform(-3, 3))


def drums_kit(bar, fill=False, vel=1.0, use_kick=True):
    """Card 6 (kick_dac) + Card 8 (kit_dac snare/hats) for Fugato climax & A3 Variacion."""
    if use_kick:
        for bt in (0.0, 1.5, 2.0, 3.0):
            if fill and bt >= 3.0:
                continue
            v = (116 if bt == 0.0 else (100 if bt in (1.5, 2.0) else 92)) * vel
            note(5, t_of(bar, bt), 0.09, 36 if bt == 0.0 else 34, v)
        if fill:
            for s, n in ((12, 53), (13, 50), (14, 45), (15, 41)):
                note(5, t_of(bar) + s * S16, 0.08, n, 106 * vel)
    for s in range(16):
        t = t_of(bar) + s * S16
        if s in (4, 12):
            note(7, t, 0.095, 56, (108 + rnd.uniform(-3, 3)) * vel)  # crisp tango snare
        elif s in (6, 14):
            note(7, t, 0.06, 96, (78 + rnd.uniform(-4, 4)) * vel)   # accented open-ish hat
        elif s % 2 == 0:
            note(7, t, 0.025, 100, (56 + rnd.uniform(-4, 4)) * vel)
        else:
            note(7, t, 0.020, 102, (36 + rnd.uniform(-3, 3)) * vel)


def variacion_bar(bar, ch1, ch2=None, vel=96):
    """Virtuosic 16th-note tango bandoneon variacion on Card 2 (pulse_dac)."""
    a1 = CH[ch1]["arp"]
    a2 = CH[ch2]["arp"] if ch2 else a1
    # 8-step broken-chord + upper neighbor shapes per half-bar
    half1 = [a1[2], a1[3], a1[4], a1[5], a1[4], a1[3], a1[4] + 1, a1[4]]
    half2 = [a2[5], a2[4], a2[3], a2[2], a2[3], a2[4], a2[5] - 1, a2[5]]
    seq = half1 + half2
    for s, n in enumerate(seq):
        n_clamped = min(84, max(55, n))
        v = vel * (1.06 if s % 4 == 0 else (0.90 if s % 2 == 0 else 0.76)) + rnd.uniform(-3, 3)
        note(1, t_of(bar) + s * S16, S16 * 0.72, n_clamped, v)


# ==================================================================
# 1-4: INTRODUCCION (LLAMADO) - C minor pedal
# ==================================================================
cc(0, 0.0, 68, 127)   # violin legato on
cc(1, 0.0, 68, 0)     # bandoneon crisp articulation
cc(6, 0.0, 68, 127)   # contrabass legato/arrastre on
cc(2, 0.02, 71, 46)   # bandoneon chord resonance
cc(6, 0.02, 74, 62)   # contrabass warm growl

INTRO_CHORDS = ["Cm", "Fm/C", "G7b9/C", "Cm"]
for i, bar in enumerate(range(1, 5)):
    cn = INTRO_CHORDS[i]
    # stark 3-3-2 pedal stabs
    chords_332(bar, cn, vel=76 + 5 * i)
    bass_332(bar, cn, vel=94 + 3 * i, arrastre=(bar == 3))
    guitar_332(bar, cn, vel=74 + 4 * i)
    if bar >= 2:
        piano_tango(bar, cn, vel=76 + 4 * i, marcato=False)
        perc_a(bar, marcato=False, fill=(bar == 4), vel=0.72 + 0.08 * i)
    else:
        # sparse opening thump + scrape into bar 2
        note(5, t_of(1, 0.0), 0.10, 36, 108)
        note(5, t_of(1, 1.5), 0.09, 34, 88)
        note(7, t_of(1, 3.5), 0.17, 60, 86)

# Card 3 filter opens like a drawing bandoneon bellows across bars 1-4
ramp(2, 0.03, t_of(5) - 0.06, 74, lambda x: 52 + 32 * x ** 1.1, step=0.07)

# Card 2 enters bar 2 with terse rhythmic call motifs
INTRO_BANDO = [
    (2, 0.0, 0.75, 65, 0, 0.0), (2, 1.5, 0.75, 68, 4, 0.0), (2, 3.0, 0.75, 67, 2, 0.0),
    (3, 0.0, 0.75, 68, 4, 0.0), (3, 1.5, 0.75, 65, 2, 0.0), (3, 3.0, 0.75, 62, 0, 0.0),
    (4, 0.0, 1.25, 63, 4, 0.0), (4, 1.5, 0.5, 67, 2, 0.0), (4, 2.0, 0.5, 71, 6, 0.0),
    (4, 2.5, 0.5, 74, 8, 0.0), (4, 3.0, 0.75, 72, 6, 0.0),
]
play_melody(1, INTRO_BANDO, vel_base=84, legato=False, vib=False)

# Card 1 violin enters bar 3 with a brooding minor-ninth sigh leading into A1
INTRO_VIOLIN = [
    (3, 0.0, 1.5, 79, -6, -0.30), (3, 1.5, 0.5, 80, -2, 0.0), (3, 2.0, 1.5, 77, -4, 0.0),
    (3, 3.5, 0.5, 74, -4, 0.0), (4, 0.0, 2.0, 75, 0, 0.0), (4, 2.0, 1.0, 74, 2, 0.0),
    (4, 3.0, 0.5, 71, 4, 0.0), (4, 3.5, 0.5, 74, 6, 0.0),
]
cc(0, t_of(3, 0.0) - 0.05, 11, 72)
ramp(0, t_of(3, 0.0), t_of(4, 3.5), 11, lambda x: 72 + 55 * x, step=0.08)
play_melody(0, INTRO_VIOLIN, vel_base=88, legato=True, vib=True)


# ==================================================================
# 5-12: TEMA A1 (MILONGA DEL ACERO) - 3-3-2 groove, C minor
# ==================================================================
A1_PROG = [
    (5, "Cm", None),
    (6, "G7/B", None),
    (7, "Cm/Bb", "F7/A"),
    (8, "Abmaj7", "G7b9"),
    (9, "Fm7", None),
    (10, "Dm7b5", "G7"),
    (11, "Cm", "Ab7"),
    (12, "D7/F#", "G7b9"),
]
for bar, c1, c2 in A1_PROG:
    bass_332(bar, c1, c2, vel=100, arrastre=(bar in (5, 9, 11)))
    chords_332(bar, c1, c2, vel=84)
    guitar_332(bar, c1, c2, vel=82)
    piano_tango(bar, c1, c2, vel=84, marcato=False)
    perc_a(bar, marcato=False, fill=(bar == 12), vel=0.92)

# Analog bellows waves on Card 3 and brightening lead filter on Card 2
ramp(2, t_of(5) + 0.03, t_of(13) - 0.06, 74,
     lambda x: 66 + 18 * x + 12 * math.sin(8 * math.pi * x), step=0.07)
ramp(1, t_of(5) + 0.03, t_of(13) - 0.06, 74, lambda x: 64 + 28 * x, step=0.08)

THEME_A1 = [
    (5, 0.0, 1.5, 79, 6, -0.35), (5, 1.5, 1.5, 75, 2, 0.0), (5, 3.0, 0.5, 74, 0, 0.0), (5, 3.5, 0.5, 72, 0, 0.0),
    (6, 0.0, 1.5, 71, 2, 0.0),   (6, 1.5, 1.0, 74, 2, 0.0), (6, 2.5, 0.5, 77, 4, 0.0), (6, 3.0, 1.0, 79, 6, 0.0),
    (7, 0.0, 1.5, 80, 8, -0.25), (7, 1.5, 0.5, 79, 4, 0.0), (7, 2.0, 1.5, 77, 4, 0.0), (7, 3.5, 0.5, 75, 2, 0.0),
    (8, 0.0, 1.5, 79, 6, 0.0),   (8, 1.5, 0.5, 75, 2, 0.0), (8, 2.0, 1.5, 74, 4, 0.0), (8, 3.5, 0.5, 72, 2, 0.0),
    (9, 0.0, 1.5, 80, 8, -0.30), (9, 1.5, 1.0, 79, 4, 0.0), (9, 2.5, 0.5, 77, 2, 0.0), (9, 3.0, 0.5, 75, 0, 0.0),
    (9, 3.5, 0.5, 72, 0, 0.0),
    (10, 0.0, 1.5, 77, 4, 0.0),  (10, 1.5, 0.5, 80, 6, 0.0), (10, 2.0, 1.5, 79, 6, 0.0), (10, 3.5, 0.5, 77, 2, 0.0),
    (11, 0.0, 1.5, 75, 4, 0.0),  (11, 1.5, 0.5, 79, 6, 0.0), (11, 2.0, 1.5, 78, 8, -0.25), (11, 3.5, 0.5, 75, 2, 0.0),
    (12, 0.0, 1.0, 78, 6, 0.0),  (12, 1.0, 1.0, 81, 10, 0.0), (12, 2.0, 1.25, 79, 10, 0.0),
]
play_melody(0, THEME_A1, vel_base=96, legato=True, vib=True)

# Card 2 bandoneon crisp counter-melody answering the violin's phrasing
BANDO_A1 = [
    (5, 2.0, 0.5, 67), (5, 2.5, 0.5, 63), (5, 3.0, 0.5, 62), (5, 3.5, 0.5, 60),
    (6, 0.0, 0.5, 59), (6, 0.5, 0.5, 62), (6, 1.0, 0.5, 65), (6, 1.5, 1.0, 67),
    (7, 0.5, 0.5, 63), (7, 1.0, 0.5, 67), (7, 1.5, 0.5, 69), (7, 2.5, 0.5, 65), (7, 3.0, 0.5, 63),
    (8, 0.5, 0.5, 68), (8, 1.0, 0.5, 67), (8, 2.5, 0.25, 65), (8, 2.75, 0.25, 67),
    (8, 3.0, 0.5, 68), (8, 3.5, 0.5, 67),
    (9, 1.5, 0.5, 65), (9, 2.0, 0.5, 68), (9, 2.5, 0.5, 72), (9, 3.0, 0.75, 68),
    (10, 0.5, 0.5, 65), (10, 1.0, 0.5, 68), (10, 2.5, 0.5, 67), (10, 3.0, 0.5, 71), (10, 3.5, 0.5, 74),
    (11, 0.5, 0.5, 72), (11, 1.0, 0.5, 67), (11, 2.5, 0.5, 66), (11, 3.0, 0.5, 63),
    # fiery 16th-note pickup run on bar 12 beat 3 into A2!
    (12, 0.5, 0.5, 66), (12, 1.5, 0.5, 69), (12, 2.0, 0.75, 67),
    (12, 3.0, 0.25, 67), (12, 3.25, 0.25, 68), (12, 3.5, 0.25, 71), (12, 3.75, 0.25, 74),
]
play_melody(1, BANDO_A1, vel_base=86, legato=False, vib=False)


# ==================================================================
# 13-20: TEMA A2 (MARCATO EN CUATRO) - driving four-to-the-bar, C minor
# ==================================================================
cc(2, t_of(13) + 0.02, 71, 56)
cc(6, t_of(13) + 0.02, 74, 72)

A2_PROG = [
    (13, "Cm", None),
    (14, "G7/B", None),
    (15, "Cm/Bb", "C7/E"),
    (16, "Fm7", "Fm/Eb"),
    (17, "Dm7b5", "G7b9"),
    (18, "Cm", "A7/C#"),
    (19, "Dm7b5", "G7b9"),
]
for bar, c1, c2 in A2_PROG:
    bass_marcato(bar, c1, c2, vel=106, arrastre=(bar in (13, 16, 18)))
    chords_marcato(bar, c1, c2, vel=90)
    guitar_332(bar, c1, c2, vel=86)
    piano_tango(bar, c1, c2, vel=90, marcato=True)
    perc_a(bar, marcato=True, fill=(bar == 16), vel=1.0)

# Bar 20: crisp Cm cadence ending by beat 1.25 so Cards 2, 3, 4, 6 have >1.1s silence for prog changes!
para_note(2, t_of(20, 0.0), 1.10 * Q, "Cm", 96)
note(3, t_of(20, 0.0), 1.10 * Q, 60, 96)
note(5, t_of(20, 0.0), 0.10, 36, 114)
note(7, t_of(20, 0.0), 0.06, 64, 84)
note(6, t_of(20, 0.0), 1.40 * Q, 36, 104)
note(4, t_of(20, 0.0), 1.10 * Q, 48, 88)

# Gentle solo contrabass + guitar pickup on bar 20 beats 2.0-3.85 modulating smoothly to Eb major!
for bt, n, v in ((2.0, 34, 82), (2.5, 38, 76), (3.0, 41, 84), (3.5, 46, 86)):
    note(6, t_of(20, bt), 0.44 * Q, n, v)
for bt, n, v in ((2.0, 58, 72), (2.5, 62, 74), (3.0, 65, 78), (3.5, 68, 80)):
    note(4, t_of(20, bt), 0.44 * Q, n, v)

ramp(2, t_of(13) + 0.03, t_of(20, 1.2), 74, lambda x: 78 + 20 * x, step=0.07)
ramp(1, t_of(13) + 0.03, t_of(20, 1.2), 74, lambda x: 78 + 22 * x, step=0.08)

THEME_A2 = [
    (13, 0.0, 1.5, 79, 8, -0.35), (13, 1.5, 1.5, 75, 4, 0.0), (13, 3.0, 0.5, 74, 2, 0.0), (13, 3.5, 0.5, 72, 2, 0.0),
    (14, 0.0, 1.5, 71, 4, 0.0),   (14, 1.5, 0.5, 74, 4, 0.0), (14, 2.0, 0.5, 77, 6, 0.0), (14, 2.5, 0.5, 80, 8, 0.0),
    (14, 3.0, 1.0, 79, 6, 0.0),
    (15, 0.0, 1.5, 79, 6, 0.0),   (15, 1.5, 0.5, 75, 4, 0.0), (15, 2.0, 1.5, 76, 8, -0.25), (15, 3.5, 0.5, 79, 6, 0.0),
    (16, 0.0, 1.5, 84, 12, -0.35), (16, 1.5, 0.5, 82, 8, 0.0), (16, 2.0, 1.5, 80, 8, 0.0), (16, 3.5, 0.5, 79, 4, 0.0),
    (17, 0.0, 1.0, 77, 6, 0.0),   (17, 1.0, 1.0, 80, 8, 0.0), (17, 2.0, 1.5, 83, 10, 0.0), (17, 3.5, 0.5, 80, 6, 0.0),
    (18, 0.0, 1.5, 79, 8, 0.0),   (18, 1.5, 0.5, 75, 4, 0.0), (18, 2.0, 1.0, 76, 6, 0.0), (18, 3.0, 0.5, 79, 8, 0.0),
    (18, 3.5, 0.5, 82, 10, 0.0),
    (19, 0.0, 0.5, 81, 8, 0.0),   (19, 0.5, 1.0, 80, 6, 0.0), (19, 1.5, 0.5, 77, 4, 0.0), (19, 2.0, 1.0, 74, 4, 0.0),
    (19, 3.0, 0.5, 71, 2, 0.0),   (19, 3.5, 0.5, 74, 4, 0.0),
    (20, 0.0, 1.5, 72, 8, 0.0),
]
play_melody(0, THEME_A2, vel_base=100, legato=True, vib=True)

BANDO_A2 = [
    (13, 0.0, 0.5, 72), (13, 1.5, 0.5, 67), (13, 2.0, 0.5, 63), (13, 2.5, 0.5, 67), (13, 3.0, 0.75, 72),
    (14, 0.0, 0.5, 67), (14, 0.5, 0.5, 65), (14, 1.0, 0.5, 62), (14, 2.0, 0.5, 65), (14, 2.5, 0.5, 68),
    (14, 3.0, 0.75, 67),
    (15, 0.0, 0.5, 67), (15, 1.0, 0.5, 63), (15, 2.0, 0.5, 64), (15, 2.5, 0.5, 67), (15, 3.0, 0.75, 70),
    (16, 0.0, 0.5, 72), (16, 0.5, 0.5, 75), (16, 1.0, 0.5, 77), (16, 2.0, 0.5, 75), (16, 2.5, 0.5, 72),
    (16, 3.0, 0.75, 68),
    (17, 0.0, 0.5, 68), (17, 0.5, 0.5, 72), (17, 1.0, 0.5, 74), (17, 2.0, 0.5, 71), (17, 2.5, 0.5, 74),
    (17, 3.0, 0.75, 77),
    (18, 0.0, 0.5, 75), (18, 0.5, 0.5, 72), (18, 1.0, 0.5, 67), (18, 2.0, 0.5, 69), (18, 2.5, 0.5, 73),
    (18, 3.0, 0.75, 76),
    (19, 0.0, 0.5, 74), (19, 0.5, 0.5, 72), (19, 1.0, 0.5, 68), (19, 2.0, 0.5, 67), (19, 2.5, 0.5, 65),
    (19, 3.0, 0.5, 62), (19, 3.5, 0.5, 65),
    (20, 0.0, 1.1, 63),
]
play_melody(1, BANDO_A2, vel_base=90, legato=False, vib=False)


# ==================================================================
# PROGRAM CHANGES FOR SECTION B1 (all >= 1.1 s after last note-off!)
# ==================================================================
prog(1, t_of(20, 3.50), "flugel_dac")
prog(2, t_of(20, 3.55), "xmstr_dac")
prog(3, t_of(20, 3.60), "rhodes_dac")
cc(1, t_of(20, 3.65), 68, 127)
cc(1, t_of(20, 3.65), 10, 74)   # bring flugelhorn slightly toward center for its solo
cc(2, t_of(20, 3.70), 71, 32)
cc(2, t_of(20, 3.70), 11, 70)
cc(6, t_of(20, 3.75), 74, 56)   # darker mellow contrabass for B1


# ==================================================================
# 21-28: SECCION B1 (NOCTURNO CANTABILE) - Eb major -> Ab -> G7b9
# ==================================================================
B1_PROG = [
    (21, [("Ebmaj7", 0.0, 4.0)]),
    (22, [("Cm7", 0.0, 4.0)]),
    (23, [("Fm9", 0.0, 4.0)]),
    (24, [("Bb13", 0.0, 2.0), ("Bb7b9", 2.0, 2.0)]),
    (25, [("Ebmaj7", 0.0, 2.0), ("Eb7/G", 2.0, 2.0)]),
    (26, [("Abmaj7", 0.0, 2.0), ("Abm6", 2.0, 2.0)]),
    (27, [("Eb/G", 0.0, 2.0), ("D7/F#", 2.0, 2.0)]),
    (28, [("Fm7", 0.0, 2.0), ("G7sus4", 2.0, 1.0), ("G7b9", 3.0, 1.0)]),
]

# Lush paraphonic dark strings (Card 3) swelling gently, opening filter across B1
ramp(2, t_of(21) + 0.02, t_of(23, 0.0), 11, lambda x: 70 + 46 * x, step=0.08)
ramp(2, t_of(21) + 0.03, t_of(29) - 0.06, 74, lambda x: 46 + 34 * x, step=0.08)

for bar, segs in B1_PROG:
    for cn, bt, db in segs:
        para_note(2, t_of(bar, bt), db * Q - 0.06, cn, 74)
        # bowed singing contrabass on Card 7
        r = CH[cn]["bass"]
        a = CH[cn]["alt"]
        if db >= 4.0:
            note(6, t_of(bar, 0.0), 2.8 * Q, r, 84)
            note(6, t_of(bar, 3.0), 0.9 * Q, a, 76)
        elif db >= 2.0:
            note(6, t_of(bar, bt), 1.85 * Q, r, 84)
        else:
            note(6, t_of(bar, bt), 0.90 * Q, r, 82)
        # warm Rhodes broken voicings on Card 4
        arp = CH[cn]["arp"]
        if db >= 4.0:
            for j, step_bt in enumerate((0.0, 1.0, 1.5, 2.5, 3.5)):
                note(3, t_of(bar, step_bt), 0.85 * Q, arp[min(5, j + 1)], 64 + 4 * (j % 2))
        elif db >= 2.0:
            note(3, t_of(bar, bt), 0.90 * Q, arp[2], 66)
            note(3, t_of(bar, bt + 1.0), 0.85 * Q, arp[4], 62)
        else:
            note(3, t_of(bar, bt), 0.85 * Q, arp[3], 68)
        # delicate rolled guitarra criolla arpeggios on Card 5
        if db >= 4.0:
            for j, step_bt in enumerate((0.5, 1.0, 2.0, 2.5, 3.0, 3.5)):
                note(4, t_of(bar, step_bt), 0.48 * Q, arp[j % 6], 62 + rnd.uniform(-3, 3))
        elif db >= 2.0:
            for j, step_bt in enumerate((0.0, 0.5, 1.0, 1.5)):
                note(4, t_of(bar, bt + step_bt), 0.46 * Q, arp[(j + 2) % 6], 62 + rnd.uniform(-3, 3))
        else:
            note(4, t_of(bar, bt), 0.45 * Q, arp[4], 66)
            note(4, t_of(bar, bt + 0.5), 0.45 * Q, arp[5], 68)
    # Soft brushed swishes enter at bar 25 on Card 8
    if bar >= 25:
        for bt, dur, n, v in ((0.0, 0.22, 58, 50), (1.5, 0.22, 60, 56), (3.0, 0.18, 62, 52)):
            note(7, t_of(bar, bt), dur, n, v + rnd.uniform(-3, 3))

# Flugelhorn solo (bars 21-24) then warm baritone counter-melody (bars 25-28)
FLUGEL_B1 = [
    (21, 0.0, 1.5, 70, 0, -0.25), (21, 1.5, 0.5, 67, -4, 0.0), (21, 2.0, 2.0, 74, 4, 0.0),
    (22, 0.0, 1.5, 72, 2, 0.0),   (22, 1.5, 0.5, 70, -2, 0.0), (22, 2.0, 1.5, 67, -2, 0.0),
    (22, 3.5, 0.5, 63, -6, 0.0),
    (23, 0.0, 1.5, 67, 0, 0.0),   (23, 1.5, 0.5, 68, 2, 0.0),  (23, 2.0, 1.5, 72, 6, 0.0),
    (23, 3.5, 0.5, 75, 6, 0.0),
    (24, 0.0, 1.5, 74, 6, 0.0),   (24, 1.5, 0.5, 72, 2, 0.0),  (24, 2.0, 1.5, 71, 4, 0.0),
    (24, 3.5, 0.5, 70, 0, 0.0),
    # warm counter-melody underneath the violin in bars 25-28
    (25, 0.0, 2.0, 67, -6, 0.0),  (25, 2.0, 2.0, 63, -4, 0.0),
    (26, 0.0, 2.0, 68, -2, 0.0),  (26, 2.0, 2.0, 65, -2, 0.0),
    (27, 0.0, 2.0, 67, -2, 0.0),  (27, 2.0, 2.0, 66, 0, 0.0),
    (28, 0.0, 2.0, 65, 0, 0.0),   (28, 2.0, 1.0, 67, 2, 0.0),  (28, 3.0, 1.0, 68, 4, 0.0),
]
play_melody(1, FLUGEL_B1, vel_base=86, legato=True, vib=True)

# Violin enters gently at bar 23, then soars into the lyrical crest on bars 25-28
VIOLIN_B1 = [
    (23, 2.0, 2.0, 79, -12, 0.0),
    (24, 0.0, 2.0, 77, -10, 0.0), (24, 2.0, 2.0, 74, -8, 0.0),
    (25, 0.0, 1.5, 82, 2, -0.30), (25, 1.5, 0.5, 79, 0, 0.0), (25, 2.0, 1.0, 77, 0, 0.0),
    (25, 3.0, 0.5, 75, -2, 0.0),  (25, 3.5, 0.5, 73, 0, 0.0),
    (26, 0.0, 1.5, 72, 2, 0.0),   (26, 1.5, 0.5, 75, 2, 0.0), (26, 2.0, 1.5, 77, 4, 0.0),
    (26, 3.5, 0.5, 71, 0, 0.0),
    (27, 0.0, 1.5, 70, 0, 0.0),   (27, 1.5, 0.5, 75, 2, 0.0), (27, 2.0, 1.5, 74, 4, 0.0),
    (27, 3.5, 0.5, 72, 2, 0.0),
    (28, 0.0, 1.0, 68, 0, 0.0),   (28, 1.0, 1.0, 72, 4, 0.0), (28, 2.0, 1.0, 74, 6, 0.0),
    (28, 3.0, 1.0, 77, 8, 0.0),
]
play_melody(0, VIOLIN_B1, vel_base=88, legato=True, vib=True)


# ==================================================================
# 29-36: SECCION B2 (PASION CRECIENTE) - Ab major -> C minor -> Gran Pausa
# ==================================================================
# Card 6 has been silent since bar 20 (18 seconds!): switch to stack_dac for a rich bowed cello voice!
prog(5, t_of(28, 3.40), "stack_dac")
cc(5, t_of(28, 3.50), 10, 54)
cc(5, t_of(28, 3.50), 11, 72)
cc(6, t_of(28, 3.60), 74, 68)   # fuller contrabass for the climax

B2_PROG = [
    (29, [("Abmaj7", 0.0, 4.0)]),
    (30, [("Dbmaj7", 0.0, 4.0)]),
    (31, [("Gm7b5", 0.0, 2.0), ("C7b9", 2.0, 2.0)]),
    (32, [("Fm9", 0.0, 4.0)]),
    (33, [("Dm7b5", 0.0, 2.0), ("G7", 2.0, 2.0)]),
    (34, [("Cm", 0.0, 2.0), ("Cm/Bb", 2.0, 2.0)]),
    (35, [("Abmaj7", 0.0, 2.0), ("Dm7b5", 2.0, 2.0)]),
    (36, [("G7b9", 0.0, 2.9)]),  # cut sharply at beat 2.9 for dramatic Gran Pausa!
]

ramp(2, t_of(29) + 0.03, t_of(36, 2.85), 74, lambda x: 74 + 32 * x, step=0.07)
ramp(2, t_of(29) + 0.05, t_of(36, 2.85), 71, lambda x: 36 + 24 * x, step=0.16)
ramp(5, t_of(29) + 0.03, t_of(31, 0.0), 11, lambda x: 72 + 48 * x, step=0.08)
ramp(5, t_of(29) + 0.04, t_of(36, 2.85), 74, lambda x: 54 + 44 * x, step=0.08)

# Cello counter-voice on Card 6 (stack_dac)
CELLO_B2 = [
    (29, 0.0, 2.0, 56), (29, 2.0, 2.0, 55),
    (30, 0.0, 2.0, 53), (30, 2.0, 2.0, 56),
    (31, 0.0, 2.0, 58), (31, 2.0, 2.0, 55),
    (32, 0.0, 2.0, 56), (32, 2.0, 2.0, 53),
    (33, 0.0, 2.0, 53), (33, 2.0, 2.0, 55),
    (34, 0.0, 2.0, 60), (34, 2.0, 2.0, 58),
    (35, 0.0, 2.0, 56), (35, 2.0, 2.0, 53),
    (36, 0.0, 2.85, 55),
]
for bar, bt, db, n in CELLO_B2:
    note(5, t_of(bar, bt), db * Q - 0.05, n, 82 + (10 if bar >= 33 else 0))

for bar, segs in B2_PROG:
    for cn, bt, db in segs:
        para_note(2, t_of(bar, bt), db * Q - 0.05, cn, 82 + (8 if bar >= 33 else 0))
        r = CH[cn]["bass"]
        a = CH[cn]["alt"]
        if bar == 36:
            note(6, t_of(36, 0.0), 2.85 * Q, r, 108)
            arp = CH[cn]["arp"]
            for j, step_bt in enumerate((0.0, 0.5, 1.0, 1.5, 2.0, 2.5)):
                note(3, t_of(36, step_bt), 0.36 * Q, arp[j], 82 + 5 * j)
                note(4, t_of(36, step_bt), 0.36 * Q, arp[j], 80 + 5 * j)
        else:
            if db >= 4.0:
                note(6, t_of(bar, 0.0), 1.40 * Q, r, 94)
                note(6, t_of(bar, 1.5), 1.40 * Q, a, 88)
                note(6, t_of(bar, 3.0), 0.90 * Q, r, 90)
            else:
                note(6, t_of(bar, bt), 1.40 * Q, r, 96)
                note(6, t_of(bar, bt + 1.5), 0.44 * Q, a, 86)
            arp = CH[cn]["arp"]
            if db >= 4.0:
                for j, step_bt in enumerate((0.0, 0.5, 1.0, 1.5, 2.0, 2.5, 3.0, 3.5)):
                    note(3, t_of(bar, step_bt), 0.44 * Q, arp[(j + 1) % 6], 74 + 4 * (j % 2))
                    note(4, t_of(bar, step_bt), 0.44 * Q, arp[j % 6], 74 + rnd.uniform(-3, 3))
            else:
                for j, step_bt in enumerate((0.0, 0.5, 1.0, 1.5)):
                    note(3, t_of(bar, bt + step_bt), 0.44 * Q, arp[(j + 2) % 6], 78)
                    note(4, t_of(bar, bt + step_bt), 0.44 * Q, arp[(j + 1) % 6], 78)
    # Brushed snare building momentum, cutting sharply at bar 36 beat 2.85
    if bar < 36:
        bvel = 58 + 5 * (bar - 29)
        for bt, dur, n, v in ((0.0, 0.16, 60, bvel), (1.5, 0.18, 62, bvel + 8),
                              (2.5, 0.05, 66, bvel - 6), (3.0, 0.18, 60, bvel + 6)):
            note(7, t_of(bar, bt), dur, n, v)
    else:
        for s in range(11):
            note(7, t_of(36) + s * S16, 0.08, 62, 65 + 5 * s)

VIOLIN_B2 = [
    (29, 0.0, 1.5, 79, 4, -0.25), (29, 1.5, 0.5, 75, 0, 0.0), (29, 2.0, 1.5, 72, 0, 0.0), (29, 3.5, 0.5, 75, 2, 0.0),
    (30, 0.0, 1.5, 77, 4, 0.0),   (30, 1.5, 0.5, 80, 6, 0.0), (30, 2.0, 1.5, 84, 12, -0.35), (30, 3.5, 0.5, 82, 8, 0.0),
    (31, 0.0, 1.5, 82, 8, 0.0),   (31, 1.5, 0.5, 79, 4, 0.0), (31, 2.0, 1.5, 76, 6, 0.0), (31, 3.5, 0.5, 79, 6, 0.0),
    (32, 0.0, 1.5, 80, 8, 0.0),   (32, 1.5, 0.5, 79, 4, 0.0), (32, 2.0, 1.5, 77, 4, 0.0), (32, 3.5, 0.5, 75, 2, 0.0),
    (33, 0.0, 1.0, 77, 6, 0.0),   (33, 1.0, 1.0, 80, 8, 0.0), (33, 2.0, 1.0, 79, 8, 0.0), (33, 3.0, 1.0, 83, 12, 0.0),
    (34, 0.0, 1.5, 84, 12, -0.30), (34, 1.5, 0.5, 82, 8, 0.0), (34, 2.0, 1.5, 79, 8, 0.0), (34, 3.5, 0.5, 75, 4, 0.0),
    (35, 0.0, 1.5, 79, 8, 0.0),   (35, 1.5, 0.5, 75, 4, 0.0), (35, 2.0, 1.0, 77, 8, 0.0), (35, 3.0, 1.0, 80, 10, 0.0),
    (36, 0.0, 1.5, 83, 12, 0.0),  (36, 1.5, 0.5, 80, 10, 0.0), (36, 2.0, 0.85, 79, 14, 0.0),
]
play_melody(0, VIOLIN_B2, vel_base=94, legato=True, vib=True)

FLUGEL_B2 = [
    (29, 0.0, 1.5, 72, 0, 0.0), (29, 1.5, 0.5, 70, -2, 0.0), (29, 2.0, 2.0, 68, 0, 0.0),
    (30, 0.0, 1.5, 68, 2, 0.0), (30, 1.5, 0.5, 72, 4, 0.0),  (30, 2.0, 2.0, 77, 8, 0.0),
    (31, 0.0, 1.5, 73, 4, 0.0), (31, 1.5, 0.5, 70, 2, 0.0),  (31, 2.0, 1.0, 70, 2, 0.0), (31, 3.0, 1.0, 73, 4, 0.0),
    (32, 0.0, 2.0, 72, 6, 0.0), (32, 2.0, 2.0, 68, 4, 0.0),
    (33, 0.0, 1.0, 72, 4, 0.0), (33, 1.0, 1.0, 77, 6, 0.0),  (33, 2.0, 1.0, 74, 6, 0.0), (33, 3.0, 1.0, 77, 8, 0.0),
    (34, 0.0, 1.5, 75, 8, 0.0), (34, 1.5, 0.5, 74, 6, 0.0),  (34, 2.0, 2.0, 70, 6, 0.0),
    (35, 0.0, 1.5, 72, 6, 0.0), (35, 1.5, 0.5, 70, 4, 0.0),  (35, 2.0, 1.0, 72, 6, 0.0), (35, 3.0, 1.0, 74, 8, 0.0),
    (36, 0.0, 1.5, 77, 10, 0.0), (36, 1.5, 0.5, 74, 8, 0.0), (36, 2.0, 0.85, 71, 12, 0.0),
]
play_melody(1, FLUGEL_B2, vel_base=90, legato=True, vib=True)


# ==================================================================
# 37-44: SECCION C (FUGATO ELECTRICO) - contrapuntal build in C minor
# ==================================================================
# 2-bar syncopated Fugato Subject (step_16, semitone_offset, dur_16ths)
FUGATO_SUBJ = [
    (0, 0, 2), (2, 7, 1), (3, 8, 2), (5, 7, 1), (6, 6, 2),
    (8, 7, 2), (10, 3, 2), (12, 2, 2), (14, 0, 2),
    (16, -1, 2), (18, 0, 1), (19, 2, 2), (21, 3, 1), (22, 7, 2),
    (24, 6, 2), (26, 7, 2), (28, 8, 2), (30, 7, 2),
]

FUGATO_CSUBJ = [
    (0, 7, 2), (2, 5, 2), (4, 3, 2), (6, 2, 2), (8, 0, 2), (10, 3, 2), (12, 7, 2), (14, 6, 2),
    (16, 7, 2), (18, 3, 2), (20, 2, 2), (22, 0, 2), (24, -1, 2), (26, 2, 2), (28, 5, 2), (30, 3, 2),
]


def play_subject(ch, bar0, root, pat, vel=94, gate_ratio=0.72):
    for s, off, d16 in pat:
        v = vel * (1.06 if s in (0, 3, 6, 16, 19, 22) else 0.86) + rnd.uniform(-3, 3)
        note(ch, t_of(bar0) + s * S16, d16 * S16 * gate_ratio, root + off, v)


# Crisp staccato contrabass for early fugato
cc(6, t_of(37) - 0.02, 68, 0)
cc(6, t_of(37) + 0.02, 74, 74)
cc(0, t_of(37) + 0.02, 68, 0)  # violin crisp articulation for fugato entry

# Bars 37-38: Entry 1 -- solo guitarra criolla (Card 5) + sparse contrabass (Card 7)
play_subject(4, 37, 60, FUGATO_SUBJ, vel=96, gate_ratio=0.78)
for bar, seq in ((37, [(0.0, 36), (1.5, 43), (3.0, 36), (3.5, 35)]),
                 (38, [(0.0, 43), (1.5, 38), (3.0, 43), (3.5, 42)])):
    for bt, n in seq:
        note(6, t_of(bar, bt), 0.36 * Q, n, 92)

# Safe program changes during bar 38 (> 2.6 s after bar 36 beat 2.9 cutoff!)
prog(1, t_of(38, 0.0), "pulse_dac")
prog(2, t_of(38, 0.2), "chord_dac")
prog(3, t_of(38, 0.4), "ep_dac")
prog(5, t_of(38, 0.6), "kick_dac")
prog(7, t_of(38, 0.8), "kit_dac")

cc(1, t_of(38, 0.10), 68, 0)
cc(1, t_of(38, 0.10), 10, INIT_PANS[1])
cc(2, t_of(38, 0.30), 11, 127)
cc(5, t_of(38, 0.70), 10, INIT_PANS[5])
cc(5, t_of(38, 0.70), 11, 127)
cc(7, t_of(38, 0.90), 10, INIT_PANS[7])
cc(7, t_of(38, 0.90), 11, 127)

# Bars 39-40: Entry 2 -- bandoneon (Card 2) answers in G minor with dramatic analog filter & resonance sweep!
play_subject(1, 39, 67, FUGATO_SUBJ, vel=96, gate_ratio=0.72)
play_subject(4, 39, 55, FUGATO_CSUBJ, vel=84, gate_ratio=0.75)
ramp(1, t_of(39) + 0.03, t_of(45) - 0.06, 74, lambda x: 42 + 62 * x ** 1.15, step=0.06)
ramp(1, t_of(39) + 0.05, t_of(45) - 0.06, 71, lambda x: 38 + 44 * x, step=0.14)

piano_tango(39, "Gm", None, vel=84, marcato=False)
piano_tango(40, "D7/F#", "G7", vel=88, marcato=False)
bass_332(39, "Gm", None, vel=98)
bass_332(40, "D7/F#", "C7/E", vel=100)

# Bars 41-42: Entry 3 -- violin (Card 1) enters soaring in C minor; paraphonic chords & kit_dac slam in!
cc(6, t_of(41) - 0.02, 68, 127)
play_subject(0, 41, 72, FUGATO_SUBJ, vel=102, gate_ratio=0.78)
play_subject(1, 41, 60, FUGATO_CSUBJ, vel=94, gate_ratio=0.70)
chords_332(41, "Fm7", "Dm7b5", vel=90)
chords_332(42, "G7/B", "Cm", vel=94)
ramp(2, t_of(41) + 0.03, t_of(45) - 0.06, 74, lambda x: 52 + 54 * x, step=0.06)
ramp(2, t_of(41) + 0.05, t_of(45) - 0.06, 71, lambda x: 48 + 32 * x, step=0.14)
guitar_332(41, "Fm7", "Dm7b5", vel=86)
guitar_332(42, "G7/B", "Cm", vel=88)
piano_tango(41, "Fm7", "Dm7b5", vel=90, marcato=True)
piano_tango(42, "G7/B", "Cm", vel=94, marcato=True)
bass_marcato(41, "Fm7", "Dm7b5", vel=104, arrastre=True)
bass_marcato(42, "G7/B", "Cm", vel=106)
drums_kit(41, fill=False, vel=0.88, use_kick=False)
drums_kit(42, fill=False, vel=0.95, use_kick=False)

# Bars 43-44: Stretto & dominant G7b9 pedal climax -- all 8 cards ignite!
STRETTO_VIOLIN = [
    (43, 0.0, 0.5, 80), (43, 0.5, 0.25, 79), (43, 0.75, 0.5, 78), (43, 1.25, 0.25, 79),
    (43, 1.5, 0.5, 84), (43, 2.0, 0.5, 83),  (43, 2.5, 0.5, 80),  (43, 3.0, 1.0, 79),
    (44, 0.0, 0.5, 79), (44, 0.5, 0.5, 80),  (44, 1.0, 0.5, 81),  (44, 1.5, 0.5, 83),
    (44, 2.0, 0.5, 84), (44, 2.5, 0.5, 83),  (44, 3.0, 0.5, 80),  (44, 3.5, 0.5, 79),
]
play_melody(0, STRETTO_VIOLIN, vel_base=106, legato=False, vib=False)

STRETTO_BANDO = [
    (43, 0.0, 0.25, 68), (43, 0.25, 0.25, 71), (43, 0.5, 0.25, 74), (43, 0.75, 0.25, 77),
    (43, 1.0, 0.25, 74), (43, 1.25, 0.25, 71), (43, 1.5, 0.5, 72),  (43, 2.0, 0.5, 75),
    (43, 2.5, 0.5, 74),  (43, 3.0, 0.5, 71),   (43, 3.5, 0.5, 74),
    (44, 0.0, 0.25, 67), (44, 0.25, 0.25, 71), (44, 0.5, 0.25, 74), (44, 0.75, 0.25, 77),
    (44, 1.0, 0.25, 74), (44, 1.25, 0.25, 77), (44, 1.5, 0.25, 80), (44, 1.75, 0.25, 77),
    (44, 2.0, 0.5, 79),  (44, 2.5, 0.5, 77),   (44, 3.0, 0.25, 74), (44, 3.25, 0.25, 77),
    (44, 3.5, 0.25, 79), (44, 3.75, 0.25, 80),
]
play_melody(1, STRETTO_BANDO, vel_base=100, legato=False, vib=False)

chords_marcato(43, "Dm7b5", "Cm", vel=96)
chords_marcato(44, "Ab7", "G7b9", vel=102)
guitar_332(43, "Dm7b5", "G7b9", vel=92)
guitar_332(44, "Ab7", "G7b9", vel=96)
piano_tango(43, "Dm7b5", "G7b9", vel=96, marcato=True)
piano_tango(44, "Ab7", "G7b9", vel=102, marcato=True)
# Pounding G2 dominant pedal on contrabass
for bar in (43, 44):
    for bt in (0.0, 0.5, 1.0, 1.5, 2.0, 2.5, 3.0, 3.5):
        d = 0.22 * Q if (bar == 44 and bt == 3.5) else 0.34 * Q
        note(6, t_of(bar, bt), d, 43 if bt % 1.0 == 0 else 38, 108 if bt % 1.0 == 0 else 86)
drums_kit(43, fill=False, vel=1.02, use_kick=True)
drums_kit(44, fill=True, vel=1.08, use_kick=True)


# ==================================================================
# 45-52: TEMA A3 (VARIACION Y APOTEOSIS) - full blazing reprise, C minor
# ==================================================================
cc(0, t_of(45) - 0.03, 68, 127)  # violin back to soaring legato
cc(1, t_of(45) + 0.02, 71, 60)
cc(2, t_of(45) + 0.02, 71, 54)

ramp(1, t_of(45) + 0.03, t_of(53) - 0.06, 74,
     lambda x: 86 + 14 * math.sin(6 * math.pi * x), step=0.06)
ramp(2, t_of(45) + 0.03, t_of(53) - 0.06, 74,
     lambda x: 86 + 12 * math.sin(8 * math.pi * x), step=0.07)

A3_PROG = [
    (45, "Cm", None),
    (46, "G7/B", None),
    (47, "Cm/Bb", "C7/E"),
    (48, "Fm7", "Fm/Eb"),
    (49, "Dm7b5", "G7b9"),
    (50, "Cm", "A7/C#"),
    (51, "Dm7b5", "Ab7"),
    (52, "D7/F#", "G7b9"),
]
for bar, c1, c2 in A3_PROG:
    bass_marcato(bar, c1, c2, vel=110, arrastre=(bar in (45, 48, 50)))
    chords_marcato(bar, c1, c2, vel=96)
    guitar_332(bar, c1, c2, vel=92)
    piano_tango(bar, c1, c2, vel=96, marcato=True)
    variacion_bar(bar, c1, c2, vel=96)
    drums_kit(bar, fill=(bar in (48, 52)), vel=1.06, use_kick=True)

# Soaring violin theme in A3, cresting to D6 (86) in bar 51!
THEME_A3 = [
    (45, 0.0, 1.5, 79, 10, -0.35), (45, 1.5, 1.5, 75, 6, 0.0), (45, 3.0, 0.5, 74, 4, 0.0), (45, 3.5, 0.5, 72, 4, 0.0),
    (46, 0.0, 1.5, 71, 6, 0.0),    (46, 1.5, 0.5, 74, 6, 0.0), (46, 2.0, 0.5, 77, 8, 0.0), (46, 2.5, 0.5, 80, 10, 0.0),
    (46, 3.0, 1.0, 79, 8, 0.0),
    (47, 0.0, 1.5, 79, 8, 0.0),    (47, 1.5, 0.5, 75, 6, 0.0), (47, 2.0, 1.5, 76, 10, -0.25), (47, 3.5, 0.5, 79, 8, 0.0),
    (48, 0.0, 1.5, 84, 14, -0.35), (48, 1.5, 0.5, 82, 10, 0.0), (48, 2.0, 1.5, 80, 10, 0.0), (48, 3.5, 0.5, 79, 6, 0.0),
    (49, 0.0, 1.0, 80, 10, 0.0),   (49, 1.0, 1.0, 84, 12, 0.0), (49, 2.0, 1.5, 83, 12, 0.0), (49, 3.5, 0.5, 80, 8, 0.0),
    (50, 0.0, 1.5, 84, 12, 0.0),   (50, 1.5, 0.5, 79, 8, 0.0), (50, 2.0, 1.0, 81, 10, 0.0), (50, 3.0, 0.5, 82, 10, 0.0),
    (50, 3.5, 0.5, 85, 12, 0.0),
    (51, 0.0, 1.5, 86, 14, -0.30), (51, 1.5, 0.5, 84, 10, 0.0), (51, 2.0, 1.5, 80, 10, 0.0), (51, 3.5, 0.5, 78, 8, 0.0),
    (52, 0.0, 1.0, 81, 10, 0.0),   (52, 1.0, 1.0, 83, 12, 0.0), (52, 2.0, 1.5, 84, 14, 0.0), (52, 3.5, 0.5, 83, 10, 0.0),
]
play_melody(0, THEME_A3, vel_base=104, legato=True, vib=True)


# ==================================================================
# 53-58: CODA (LLAMADO REPRISE & CHAN-CHAN FINALE)
# ==================================================================
# Bars 53-54: Fortissimo 3-3-2 Llamado over C2 pedal
for bar, c1, c2 in ((53, "Cm", "Fm/C"), (54, "Db/C", "G7b9/C")):
    bass_332(bar, c1, c2, vel=112, arrastre=(bar == 53))
    chords_332(bar, c1, c2, vel=100)
    guitar_332(bar, c1, c2, vel=94)
    piano_tango(bar, c1, c2, vel=98, marcato=False)
    drums_kit(bar, fill=(bar == 54), vel=1.05, use_kick=True)

CODA_VIOLIN_1 = [
    (53, 0.0, 1.5, 84, 12, 0.0), (53, 1.5, 0.5, 79, 8, 0.0), (53, 2.0, 1.5, 80, 10, 0.0), (53, 3.5, 0.5, 77, 6, 0.0),
    (54, 0.0, 1.5, 85, 14, -0.25), (54, 1.5, 0.5, 80, 8, 0.0), (54, 2.0, 1.5, 83, 12, 0.0), (54, 3.5, 0.5, 80, 6, 0.0),
]
play_melody(0, CODA_VIOLIN_1, vel_base=104, legato=True, vib=True)

CODA_BANDO_1 = [
    (53, 0.0, 1.25, 72), (53, 1.5, 0.45, 67), (53, 2.0, 1.25, 68), (53, 3.5, 0.45, 65),
    (54, 0.0, 1.25, 73), (54, 1.5, 0.45, 68), (54, 2.0, 1.25, 71), (54, 3.5, 0.45, 68),
]
play_melody(1, CODA_BANDO_1, vel_base=98, legato=False, vib=False)

# Bar 55: Subito hush -- written-out ritardando echo on Fm6 -> Dm7b5
cc(1, t_of(55) + 0.02, 71, 45)
cc(2, t_of(55) + 0.02, 71, 40)
cc(2, t_of(55) + 0.02, 74, 60)
cc(1, t_of(55) + 0.02, 74, 62)

para_note(2, t_of(55, 0.0), 1.90 * Q, "Fm6", 70)
para_note(2, t_of(55, 2.0), 1.90 * Q, "Dm7b5", 72)
note(6, t_of(55, 0.0), 1.90 * Q, 41, 80)
note(6, t_of(55, 2.0), 1.90 * Q, 38, 82)
for bt, n in ((0.0, 53), (1.0, 62), (2.0, 50), (3.0, 60)):
    note(3, t_of(55, bt), 0.90 * Q, n, 68)
for bt, n in ((0.5, 56), (1.5, 65), (2.5, 53), (3.5, 65)):
    note(4, t_of(55, bt), 0.48 * Q, n, 66)

play_melody(0, [(55, 0.0, 1.5, 80, -14, 0.0), (55, 1.5, 0.5, 77, -14, 0.0),
                (55, 2.0, 1.5, 74, -12, 0.0), (55, 3.5, 0.5, 72, -10, 0.0)],
            vel_base=86, legato=True, vib=True)
play_melody(1, [(55, 0.0, 1.5, 74, -12, 0.0), (55, 1.5, 0.5, 72, -12, 0.0),
                (55, 2.0, 1.5, 68, -10, 0.0), (55, 3.5, 0.5, 74, -8, 0.0)],
            vel_base=82, legato=False, vib=False)

# Bar 56: Breathless held G7b9 swell (beats 0.0 -> 2.85), then dramatic silence on beat 3.0-4.0!
para_note(2, t_of(56, 0.0), 2.85 * Q, "G7b9", 84)
note(0, t_of(56, 0.0), 2.85 * Q, 83, 86)
note(1, t_of(56, 0.0), 2.85 * Q, 77, 84)
note(3, t_of(56, 0.0), 2.85 * Q, 65, 82)
note(4, t_of(56, 0.0), 2.85 * Q, 59, 80)
note(6, t_of(56, 0.0), 2.85 * Q, 43, 94)
# Tight rising snare roll into the sudden silence
for s in range(11):
    note(7, t_of(56) + s * S16, 0.075, 56, 52 + 6 * s)

ramp(0, t_of(56) + 0.03, t_of(56, 2.85), 11, lambda x: 76 + 51 * x, step=0.07)
ramp(1, t_of(56) + 0.03, t_of(56, 2.85), 74, lambda x: 56 + 48 * x, step=0.07)
ramp(2, t_of(56) + 0.03, t_of(56, 2.85), 74, lambda x: 54 + 50 * x, step=0.07)
ramp(2, t_of(56) + 0.05, t_of(56, 2.85), 11, lambda x: 74 + 53 * x, step=0.08)

# Reset expression & bright cutoff during the silent beat before Chan-Chan!
cc(0, t_of(56, 3.5), 11, 127)
cc(1, t_of(56, 3.5), 74, 100)
cc(2, t_of(56, 3.5), 74, 100)
cc(2, t_of(56, 3.5), 11, 127)

# Bar 57 beat 0.0: Sharp staccato "CHAN!" (G7b9, all 8 cards!)
CHAN1_DUR = 0.16
note(0, t_of(57, 0.0), CHAN1_DUR, 83, 120)
note(1, t_of(57, 0.0), CHAN1_DUR, 77, 118)
para_note(2, t_of(57, 0.0), CHAN1_DUR, "G7b9", 118)
note(3, t_of(57, 0.0), CHAN1_DUR, 65, 118)
note(4, t_of(57, 0.0), CHAN1_DUR, 59, 115)
note(5, t_of(57, 0.0), 0.11, 38, 120)
note(6, t_of(57, 0.0), CHAN1_DUR, 43, 120)
note(7, t_of(57, 0.0), 0.13, 56, 122)

# Bar 57 beat 1.0 -> Bar 58 beat 3.0: Monumental "CHAAAAN!" final Cm9 chord with analog filter close & fade!
FIN_DUR = 6.0 * Q  # bar 57 beat 1.0 -> bar 58 beat 3.0
note(0, t_of(57, 1.0), FIN_DUR, 84, 116)           # C6 violin soaring
note(1, t_of(57, 1.0), FIN_DUR, 74, 108)           # D5 bandoneon (the rich 9th!)
para_note(2, t_of(57, 1.0), FIN_DUR, "Cm9", 112)   # Eb4-G4-D5 paraphonic chord
note(3, t_of(57, 1.0), FIN_DUR, 67, 112)           # G4 piano ringing
note(4, t_of(57, 1.0), FIN_DUR, 60, 110)           # C4 guitar resonance
note(5, t_of(57, 1.0), 0.14, 36, 124)              # deep C2 bombo thump
note(6, t_of(57, 1.0), FIN_DUR, 36, 120)           # C2 contrabass anchor
note(7, t_of(57, 1.0), 0.15, 56, 118)              # crisp final snare punch

# Expressive vibrato bloom on final violin note, then warm analog filter closing & clean fade-out
ramp(0, t_of(57, 1.4), t_of(58, 2.4), 1, lambda x: 76 * math.sin(math.pi * x) ** 0.7, step=0.08)
ramp(1, t_of(57, 2.0), t_of(58, 2.9), 74, lambda x: 100 - 60 * x ** 1.2, step=0.07)
ramp(2, t_of(57, 2.0), t_of(58, 2.9), 74, lambda x: 100 - 66 * x ** 1.2, step=0.07)
ramp(6, t_of(57, 2.0), t_of(58, 2.9), 74, lambda x: 74 - 36 * x, step=0.08)

for k in (0, 1, 2, 3, 4, 6):
    ramp(k, t_of(57, 3.2) + k * 0.006, t_of(58, 2.92) + k * 0.006, 11,
         lambda x: 127 * (1.0 - x) ** 1.6, step=0.07)

# Clean reset of all 8 cards, staggered by 10 ms per card to stay well within bus budget
t_fin = t_of(58, 3.6)
for k in range(8):
    tk = t_fin + k * 0.010
    cc(k, tk, 11, 127)
    cc(k, tk, 10, INIT_PANS[k])
    cc(k, tk, 1, 0)
    bend(k, tk, 0.0)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default="tangonuevo.json")
    a = ap.parse_args()
    by_ms = {}
    for t, o, m in sorted(ev, key=lambda e: (e[0], e[1])):
        by_ms.setdefault(int(round(max(0.0, t) * 1000)), []).append((o, m))
    events = [[ms, sum((m for _, m in sorted(by_ms[ms], key=lambda e: e[0])), [])] for ms in sorted(by_ms)]
    d = dict(
        title="Tango del Silicio",
        poly=False,
        programs=[P[p] for p in INIT_PROGS],
        pans=INIT_PANS,
        events=events,
        length_ms=events[-1][0],
    )
    with open(a.out, "w") as f:
        json.dump(d, f)
    n_msg = sum(1 for _, m in events for b in m if b & 0x80)
    peak = max(sum(1 for b in m if b & 0x80) for _, m in events)
    print(f"{a.out}: {len(events)} event times, {n_msg} messages, {d['length_ms'] / 1000:.1f} s, peak {peak} msg/ms")


if __name__ == "__main__":
    main()
