#!/usr/bin/env python3
"""An original jig for the eight cards: a folk dance in 6/8 reimagined on synthesizers (fast ornamented tune traded
between two lead voices, drone, bouncing bass, plucked harp, frame-drum percussion) -> an event file for bp_play.py.
E minor (modal, with G major colour), 6/8, about 115 dotted-quarter beats per minute (bar = 6 eighths), about 115 s.

    python3 jig_events.py [--out jig.json]

Parts mode (channel k -> card k+1). Cards: 1 frame drum (kick_dac: ~38 low, 44-52 toms; a tom roll builds the finale),
2 brush taps and swish (brush_dac) -> ride (ride_dac, interlude) -> hand claps (clap_dac, finale), 3 drone: open fifth
on one paraphonic card (xmstr_dac, CC 102-104 = root, fifth, octave; moving chords in the interlude), 4 bouncing bass
(sqbass_dac, fm_bass in the finale), 5 harp (harp_dac, ripples on every eighth, then on 16ths), 6 second plucked voice
(fm_ep off-beat stabs -> bell_dac in the interlude -> stack_dac harmony a third below the tune in the finale),
7 lead 1 (pulse_dac -> lead_dac -> ether_dac -> moog_lead), 8 lead 2 (flugel_dac -> song_dac -> solina_dac ->
xmlead_dac). The leads swap the tune every four bars; the tune carries grace notes, rolls (cut and tap) and triplet
turns. Program changes happen while the lead that is not playing is silent (the script schedules them).
  1-4    intro: the drone swells, the harp ripples (Em D Em D), frame drum from bar 2, bass bar 3, brushes bar 4
  5-36   pass 1: A (8 bars, Em Em D D Em G D Em), A repeated with the leads swapped, B (G D Em C G D Bm Em), B repeated;
         pulse + flugelhorn, from bar 21 the second plucked voice (fm_ep) chops off the beat
  37-68  pass 2 (slightly brisker, more ornaments): A A B B, lead_dac + singing voice, the harp in 16ths
  69-76  interlude, slow (84): drone chords Em C G D Em C Am Bsus, glide lead (ether), strings in thirds, bells,
         ride, harp arpeggios; bar 76 a harp glissando and a tom roll
  77-108 final run, accelerating 124 -> 136: A (leads trading) B (trading) A and B with both leads in octaves, the
         stack harmony in thirds, claps, 8th-note bass, frame drum in doubled strokes
  109-110 an E minor run up, the big last chord with a harp strum, faded out

Composed by Claude Sonnet 5.5 (Anthropic) from tools/compose_brief.md (2026-12-12).
"""
import argparse, json, math, random

rnd = random.Random(5)
P = dict(kick_dac=32, kit_dac=33, brush_dac=51, ride_dac=52, clap_dac=55, xmstr_dac=49, sqbass_dac=42, fm_bass=37,
         harp_dac=30, fm_ep=35, bell_dac=31, stack_dac=34, pulse_dac=43, flugel_dac=54, lead_dac=23, song_dac=29,
         ether_dac=40, solina_dac=39, moog_lead=18, xmlead_dac=45)
ev = []
INIT = ["kick_dac", "brush_dac", "xmstr_dac", "sqbass_dac", "harp_dac", "fm_ep", "pulse_dac", "flugel_dac"]
PANS = [64, 76, 56, 60, 34, 96, 40, 88]
cur = list(INIT)
last_end = [0.0] * 8


# ---------------------------------------------------------------- time: bars of 6 eighths, tempo per bar
def bpm_of(b):
    if b <= 36: return 115
    if b <= 68: return 118
    if b <= 76: return 84
    if b <= 108: return 124 + (b - 77) * 12 / 31
    if b == 109: return 134
    return 80


BAR = {b: 120.0 / bpm_of(b) for b in range(1, 112)}      # seconds per bar (6 eighths)
START = {1: 0.0}
for _b in range(1, 111):
    START[_b + 1] = START[_b] + BAR[_b]


def T(bar, step=0.0):
    return START[bar] + step * BAR[bar] / 6


def Eb(bar):
    return BAR[bar] / 6


# ---------------------------------------------------------------- events
def cc(ch, t, num, v):
    ev.append((t, 1, [0xB0 | ch, num, int(max(0, min(127, round(v))))]))


def note(ch, t, dur, n, v, drum=False):
    lo, hi = (24, 108) if drum else (28, 96)
    n = int(max(lo, min(hi, n)))
    ev.append((t, 3, [0x90 | ch, n, int(max(1, min(127, round(v))))]))
    ev.append((t + dur, 2, [0x80 | ch, n, 0]))
    last_end[ch] = max(last_end[ch], t + dur)


def ramp(ch, t0, t1, num, fn, step=0.04):
    k = max(1, int((t1 - t0) / step))
    for i in range(k + 1):
        cc(ch, t0 + i / k * (t1 - t0), num, fn(i / k))


def need_prog(ch, name, t_start, delay=0.6):
    """program change `delay` s after the card's last note ended (it must be silent), before t_start"""
    if cur[ch] == name:
        return
    t = last_end[ch] + delay
    if t > t_start - 0.05:
        print(f"warning: program change ch{ch} {name} at {t:.2f} too late for {t_start:.2f}")
    ev.append((t, 0, [0xC0 | ch, P[name]]))
    cur[ch] = name
    last_end[ch] = t


# ---------------------------------------------------------------- scale and chords
SC = {0, 2, 4, 6, 7, 9, 11}                          # E minor = G major


def up(n, k=1):
    d = 1 if k > 0 else -1
    c = 0
    while c < abs(k):
        n += d
        if n % 12 in SC:
            c += 1
    return n


CH = {"Em": (40, [55, 59, 64, 67]), "D": (38, [57, 62, 66, 69]), "G": (43, [55, 59, 62, 67]),
      "C": (36, [55, 60, 64, 67]), "Bm": (35, [54, 59, 62, 66]), "Am": (45, [57, 60, 64, 69]),
      "Bs": (35, [59, 64, 66, 71])}
A_CH = ["Em", "Em", "D", "D", "Em", "G", "D", "Em"]
B_CH = ["G", "D", "Em", "C", "G", "D", "Bm", "Em"]

# tune: per bar (start eighth, length in eighths, MIDI note)
A_MEL = [[(0, 1, 71), (1, 1, 76), (2, 1, 71), (3, 2, 67), (5, 1, 71)],
         [(0, 1, 76), (1, 1, 79), (2, 1, 76), (3, 3, 71)],
         [(0, 1, 74), (1, 1, 78), (2, 1, 74), (3, 1, 69), (4, 1, 74), (5, 1, 78)],
         [(0, 2, 76), (2, 1, 74), (3, 3, 69)],
         [(0, 1, 71), (1, 1, 76), (2, 1, 71), (3, 1, 67), (4, 1, 71), (5, 1, 76)],
         [(0, 1, 79), (1, 1, 74), (2, 1, 71), (3, 1, 74), (4, 1, 71), (5, 1, 67)],
         [(0, 2, 69), (2, 1, 74), (3, 2, 78), (5, 1, 74)]]
A_END = [[(0, 1, 74), (1, 1, 76), (2, 1, 74), (3, 3, 71)], [(0, 1, 74), (1, 1, 71), (2, 1, 67), (3, 3, 64)]]
B_MEL = [[(0, 2, 79), (2, 1, 74), (3, 2, 79), (5, 1, 74)],
         [(0, 2, 78), (2, 1, 74), (3, 2, 78), (5, 1, 74)],
         [(0, 2, 76), (2, 1, 71), (3, 1, 76), (4, 1, 79), (5, 1, 76)],
         [(0, 1, 72), (1, 1, 76), (2, 1, 79), (3, 3, 76)],
         [(0, 2, 79), (2, 1, 74), (3, 2, 79), (5, 1, 83)],
         [(0, 1, 81), (1, 1, 78), (2, 1, 74), (3, 1, 78), (4, 1, 74), (5, 1, 69)],
         [(0, 2, 78), (2, 1, 74), (3, 2, 71), (5, 1, 74)]]
B_END = [[(0, 1, 71), (1, 1, 74), (2, 1, 76), (3, 3, 76)], [(0, 1, 76), (1, 1, 74), (2, 1, 71), (3, 3, 64)]]


# ---------------------------------------------------------------- leads with ornaments
def render(ch, b0, bars, orn, shift, vel):
    flat = [(b0 + bi, s, d, n + shift) for bi, bar in enumerate(bars) for (s, d, n) in bar]
    out = []
    for k, (b, s, d, n) in enumerate(flat):
        E = Eb(b)
        t = T(b, s)
        nn = flat[k + 1][3] if k + 1 < len(flat) else None
        gap = max(0.05, 0.12 * E)
        dur = max(0.05, d * E - gap)
        v = vel * (1.0 if s == 0 else 0.95 if s == 3 else 0.85)
        n = min(n, 96)
        out.append((t, dur, n, d))
        if d >= 3 and orn >= 1:                                  # roll: note, upper neighbour, note, then held
            nb = min(up(n), 96)
            for j, m in enumerate((n, nb, n)):
                note(ch, t + 0.05 * j, 0.045, m, v)
            note(ch, t + 0.15, dur - 0.15, n, v)
        elif d == 2 and orn >= 1 and ((b + s) % 2 == 0 or orn >= 2):          # grace note from above
            note(ch, t - 0.04, 0.035, min(up(n), 96), v * 0.8)
            note(ch, t, dur, n, v)
        elif d == 1 and orn >= 2 and s in (2, 5) and nn is not None and ((b + k) % 2 == 1 or orn >= 3):
            u, lo = min(up(n), 96), up(n, -1)                    # triplet turn
            seq = (u, n, lo) if nn < n else (lo, n, u)
            for j, m in enumerate(seq):
                note(ch, t + j * E / 3, E / 3 - 0.012, m, v * (1.0 if j == 1 else 0.85))
        else:
            note(ch, t, dur, n, v)
    return out


LEAD_PROG = {1: ("pulse_dac", "flugel_dac"), 2: ("lead_dac", "song_dac"), 3: ("moog_lead", "xmlead_dac")}


def phrase(who, b0, bars, p, orn):
    vel1, vel2 = 98, 94
    if who in (1, 3):
        need_prog(6, LEAD_PROG[p][0], T(b0))
        if cur[6] != "ether_dac":
            cc(6, T(b0) - 0.3, 68, 0)
        out1 = render(6, b0, bars, orn, 0, vel1)
    if who in (2, 3):
        need_prog(7, LEAD_PROG[p][1], T(b0))
        out2 = render(7, b0, bars, orn, 12 if who == 3 else 0, vel2)
    if who == 3:                                               # stack harmony a third below the tune
        need_prog(5, "stack_dac", T(b0))
        for t, dur, n, d in out1:
            if d >= 2:
                note(5, t, dur, up(n, -2), 70)


# ---------------------------------------------------------------- accompaniment
def kick_bar(bar, p, fill, vs=1.0):
    E = Eb(bar)
    if p < 3:
        hits = [(0, 38, 112), (2, 50, 52), (3, 44, 98), (5, 50, 58)]
    else:
        hits = [(0, 38, 118), (1, 50, 50), (2, 50, 62), (3, 44, 106), (4, 50, 56), (5, 52, 72)]
    if fill:
        hits = [h for h in hits if h[0] < 3] + ([(3, 44, 98), (4, 47, 92), (4.5, 50, 88), (5, 52, 100), (5.5, 55, 105)]
                                                if p == 3 else [(3, 44, 98), (4, 47, 92), (5, 52, 100)])
    for s, n, v in hits:
        note(0, T(bar, s), 0.1, n, v * vs, drum=True)


def perc_bar(bar, p, fill):
    E = Eb(bar)
    if p == 3:                                                 # claps: backbeat on the third eighth, light off-beats
        for s, v in ((0, 50), (2, 74), (3, 112), (5, 76)):
            note(1, T(bar, s), 0.1, 60, v + (12 if fill and s >= 2 else 0), drum=True)
        if fill:
            note(1, T(bar, 4), 0.08, 60, 96, drum=True)
        return
    note(1, T(bar, 0), 0.8 * E, 46, 36, drum=True)             # swish
    for s, v, d in ((1, 52, 0.04), (2, 46, 0.04), (3, 90, 0.06), (4, 54, 0.04), (5, 48, 0.04)):
        note(1, T(bar, s), d, 46, v + rnd.uniform(-4, 4), drum=True)


def bass_bar(bar, ch, nxt, p, idx):
    R, _ = CH[ch]
    nr = CH[nxt][0]
    F = R + 7
    E = Eb(bar)
    end_of_phrase = idx % 4 == 3
    if p < 3:
        line = [(0, R, 100), (2, R + 12, 70), (3, F, 90), (5, nr if end_of_phrase else R + 12, 78)]
    else:
        line = [(0, R, 102), (1, R + 12, 70), (2, F, 80), (3, R, 94), (4, R + 12, 74), (5, nr if end_of_phrase else F, 80)]
    for s, n, v in line:
        note(3, T(bar, s), 0.7 * E, n, v)


def harp_bar(bar, ch, p, vs=1.0):
    tones = CH[ch][1]
    E = Eb(bar)
    pat = [0, 1, 2, 3, 2, 1]
    if p <= 1:
        for s in range(6):
            note(4, T(bar, s), 1.7 * E, tones[pat[s]], (72 if s == 0 else 52) * vs)
    else:
        for s in range(12):
            n = tones[pat[s % 6]] + (12 if (p == 3 and s >= 6) else 0)
            note(4, T(bar, s / 2), 1.2 * E, n, (74 if s == 0 else 58 if s % 2 == 0 else 46) * vs)


def pluck_bar(bar, ch):
    tones = CH[ch][1]
    need_prog(5, "fm_ep", T(bar))
    note(5, T(bar, 2), 0.5 * Eb(bar), tones[1] + 12, 64)
    note(5, T(bar, 5), 0.5 * Eb(bar), tones[2] + 12, 60)


def drone(b0, b1, vel, centre=72):
    t0, t1 = T(b0), T(b1) + 0.08
    note(2, t0, t1 - t0, 52, vel)
    ramp(2, t0, t1, 74, lambda x: centre + 9 * math.sin(2 * math.pi * x * 2.0), step=0.15)


# ---------------------------------------------------------------- the form
cc(2, 0, 102, 64); cc(2, 0, 103, 71); cc(2, 0, 104, 76)
cc(2, 0, 11, 0)
ramp(2, 0, T(4), 11, lambda x: 100 * x ** 0.7, step=0.1)
drone(1, 5, 62)

# intro
for i, bar in enumerate(range(1, 5)):
    ch = ["Em", "D", "Em", "D"][i]
    nxt = ["Em", "D", "Em", "D"][(i + 1) % 4]
    harp_bar(bar, ch, 0, vs=0.6 + 0.15 * i)
    if i >= 1:
        kick_bar(bar, 1, i == 3, vs=0.75)
    if i >= 2:
        bass_bar(bar, ch, nxt, 1, i)
    if i == 3:
        perc_bar(bar, 1, False)


def part(kind, b0, p, who, endv, orn):
    chords = A_CH if kind == "A" else B_CH
    mel = (A_MEL + [A_END[endv]]) if kind == "A" else (B_MEL + [B_END[endv]])
    if p == 3:
        need_prog(3, "fm_bass", T(b0))
        need_prog(1, "clap_dac", T(b0), delay=1.3)
    for ph in range(2):
        phrase(who[ph], b0 + 4 * ph, mel[4 * ph:4 * ph + 4], p, orn)
    for i in range(8):
        bar, ch, nxt = b0 + i, chords[i], chords[(i + 1) % 8]
        fill = i in (3, 7)
        kick_bar(bar, p, fill and i == 7 or (p == 3 and i == 3))
        perc_bar(bar, p, fill and i == 7)
        bass_bar(bar, ch, nxt, p, i)
        harp_bar(bar, ch, p)
        if (p == 1 and kind == "B") or p == 2:
            pluck_bar(bar, ch)
    drone(b0, b0 + 8, 62 + 8 * (p == 3))


def apass(p, b0, whos, ends, orn0):
    for j, (kind, who, endv) in enumerate(zip("AABB", whos, ends)):
        part(kind, b0 + 8 * j, p, who, endv, min(3, orn0 + (j % 2)))


apass(1, 5, [[1, 2], [2, 1], [1, 2], [2, 1]], [0, 1, 0, 1], 1)
apass(2, 37, [[2, 1], [1, 2], [2, 1], [1, 2]], [0, 1, 0, 1], 2)

# ---------------------------------------------------------------- interlude (bars 69-76)
INT = ["Em", "C", "G", "D", "Em", "C", "Am", "Bs"]
DR = [(52, (0, 7, 14)), (48, (0, 7, 16)), (55, (0, 7, 16)), (50, (0, 7, 16)), (52, (0, 7, 15)), (48, (0, 7, 14)),
      (57, (0, 7, 15)), (47, (0, 5, 7))]
IM = [[(0, 3, 71), (3, 3, 76)], [(0, 4, 79), (4, 2, 76)], [(0, 3, 74), (3, 3, 79)], [(0, 3, 78), (3, 3, 74)],
      [(0, 3, 76), (3, 3, 79)], [(0, 4, 83), (4, 2, 79)], [(0, 3, 81), (3, 3, 76)], [(0, 4, 74), (4, 2, 71)]]
SOL = {3: 67, 4: 66, 5: 64, 6: 64, 7: 60}
need_prog(6, "ether_dac", T(69))
cc(6, T(69) - 0.2, 68, 127)
cc(6, last_end[6] + 0.7, 11, 0)
ramp(6, T(69), T(71), 11, lambda x: 40 + 87 * x, step=0.08)
need_prog(1, "ride_dac", T(70))
need_prog(5, "bell_dac", T(70))
need_prog(3, "fm_bass", T(77))
for i, bar in enumerate(range(69, 77)):
    E = Eb(bar)
    n0, offs = DR[i]
    for k, o in zip((102, 103, 104), offs):
        cc(2, T(bar) - 0.05, k, 64 + o)
    note(2, T(bar), BAR[bar] + 0.1, n0, 66)
    for s, (st, d, n) in enumerate(IM[i]):
        gate = d * E + (0.08 if not (i == 7 and st > 0) else -0.1)
        note(6, T(bar, st), gate, n, 82)
    if i + 1 in SOL:
        need_prog(7, "solina_dac", T(bar))
        note(7, T(bar), BAR[bar] - 0.04, SOL[i + 1], 70)
    tones = CH[INT[i]][1]
    if i < 7:
        for s, n in enumerate([tones[0], tones[1], tones[2], tones[3], tones[2] + 12, tones[3] + 12]):
            note(4, T(bar, s), 3 * E, n, 44 + 6 * (s % 2))
    if i in (1, 3, 5):
        note(1, T(bar, 0), 1.0, 80, 52 + 8 * (i // 2), drum=True)
    if i == 6:
        note(1, T(bar, 0), 1.0, 80, 78, drum=True)
    if i in (4, 5, 6):
        note(0, T(bar, 0), 0.1, 38, 52 + 8 * (i - 4), drum=True)
for bar, st, n in ((70, 0, 76), (71, 3, 83), (72, 0, 79), (73, 3, 74), (74, 0, 76)):
    note(5, T(bar, st), 1.4, n, 70)
ramp(7, T(71), T(74), 11, lambda x: 40 + 70 * x, step=0.08)
# bar 76: harp glissando up the scale, tom roll, then the leads restart in the finale
g = 59
for s in range(12):
    note(4, T(76, s / 2), 0.4, g, 40 + 5 * s)
    g = up(g)
for s in range(12):
    note(0, T(76, s / 2), 0.07, 40 + s * 2, 62 + 4 * s, drum=True)
cc(7, last_end[7] + 0.2, 11, 127)
cc(2, T(77) - 0.3, 102, 64); cc(2, T(77) - 0.3, 103, 71); cc(2, T(77) - 0.3, 104, 76)

# ---------------------------------------------------------------- final run (bars 77-108)
apass(3, 77, [[2, 1], [1, 2], [3, 3], [3, 3]], [0, 0, 0, 1], 3)

# ---------------------------------------------------------------- coda (bars 109-110)
E = Eb(109)
for s, (a, b) in enumerate(zip((64, 67, 71, 76, 79, 83), (55, 59, 64, 67, 71, 76))):
    note(6, T(109, s), 0.8 * E, a, 90 + 4 * s)
    note(7, T(109, s), 0.8 * E, b + 12, 88 + 4 * s)
    note(0, T(109, s), 0.08, 52 - 3 * s, 100, drum=True)
    note(3, T(109, s), 0.7 * E, 40 + (12 if s % 2 else 0), 90)
    note(4, T(109, s), 1.2 * E, (52, 59, 64, 67, 71, 76)[s], 80)
note(1, T(109, 5), 0.1, 60, 100, drum=True)
tc = T(110)
tail = 4.4
for s, n in enumerate((40, 52, 59, 64, 67, 71, 76, 79, 83)):
    note(4, tc + 0.06 * s, 3.5, n, 96 - 3 * s)
note(6, tc, tail, 76, 118)
note(7, tc, tail, 88, 108)
note(5, tc, tail, 64, 100)
note(3, tc, tail, 40, 115)
note(2, tc, tail + 0.2, 52, 90)
note(0, tc, 0.12, 38, 127, drum=True)
note(1, tc, 0.12, 60, 125, drum=True)
note(0, tc + 0.5, 0.12, 36, 100, drum=True)
for k in (0, 2, 3, 5, 6, 7):
    ramp(k, tc + 1.6, tc + tail, 11, lambda x: 127 * (1 - x) ** 1.3, step=0.06)
t_fin = tc + tail + 0.5
for k in range(8):
    cc(k, t_fin + 0.002 * (k // 4), 11, 127)
    cc(k, t_fin + 0.002 * (k // 4) + 0.004, 10, PANS[k])
cc(6, t_fin + 0.01, 68, 0)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default="jig.json")
    a = ap.parse_args()
    by_ms = {}
    for t, o, m in sorted(ev, key=lambda e: (e[0], e[1])):
        by_ms.setdefault(int(round(max(0.0, t) * 1000)), []).append((o, m))
    events = [[ms, sum((m for _, m in sorted(by_ms[ms], key=lambda e: e[0])), [])] for ms in sorted(by_ms)]
    d = dict(title="Jig for eight cards", poly=False, programs=[P[p] for p in INIT], pans=PANS,
             events=events, length_ms=events[-1][0])
    json.dump(d, open(a.out, "w"))
    n_msg = sum(1 for _, m in events for b in m if b & 0x80)
    print(f"{a.out}: {len(events)} event times, {n_msg} messages, {d['length_ms'] / 1000:.1f} s")


if __name__ == "__main__":
    main()
