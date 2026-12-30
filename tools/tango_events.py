#!/usr/bin/env python3
"""The Missing Stair — an original tango for TouchSynth Poly in D minor.
4/4, quarter = 116 (108 in the cantabile, 120 on the return, slowing at
the end), about 110 s. Parts mode, channel k drives card k+1.

    python tools/tango_events.py --out temp/compose/tango.json

1 pulse_dac, the right hand of an imaginary bandoneon
2 song_dac, a singing obbligato that takes the middle strain
3 fretless_dac, walking bass and the chromatic descent
4-6 ep_dac, low, middle and high notes of the piano, spread left to right
7 harp_dac, pizzicato answers and broken chords
8 brush_dac, heel taps and the scrape into a downbeat

 1-4   Four steps down, then a stop and the pickup
 5-12  A, short repeated A's spring up a minor sixth over a falling bass
13-20  A', the tune turns upwards and lands on the dominant of F
21-28  B, cantabile in F, piano opens out under the singing voice
29-36  B', through G minor to a long A pedal, the pulse interrupts
37-44  A returns in two parts with 3+3+2 accents
45-48  Climb to the high D and a break
49-52  Coda, the opening steps compressed, dominant and short tonic

Composed by GPT 6.3 Astra (OpenAI, in Codex) from tools/compose_brief.md (2026-12-12).
"""
import argparse
import json

PROGRAMS = [43, 29, 50, 28, 28, 28, 30, 51]
PANS = [54, 82, 64, 24, 43, 68, 105, 91]
TEMPI = [116]*20 + [108]*14 + [112, 116] + [120]*12 + [114, 110, 102, 94]
starts = [0.0]
for bpm in TEMPI:
    starts.append(starts[-1] + 240 / bpm)
ev = []


def time(bar, step=0):
    """One-based bar, zero-based sixteenth."""
    return starts[bar-1] + step * 15 / TEMPI[bar-1]


def note(ch, bar, step, length, pitch, velocity):
    assert 0 <= step < step + length <= 16
    ev.append((time(bar, step), 3, [0x90 | ch, pitch, velocity]))
    ev.append((time(bar, step + length), 2, [0x80 | ch, pitch, 0]))


def cc(ch, t, num, value):
    ev.append((t, 1, [0xB0 | ch, num, round(value)]))


def curve(ch, num, points):
    """Linear segments between bar lines, omit repeated CC values."""
    last = None
    for (a, x), (b, y) in zip(points, points[1:]):
        start, span = starts[a-1], starts[b-1] - starts[a-1]
        count = int(span / .05)
        for i in range(count + 1):
            value = round(x + (y-x)*i/count)
            if value != last:
                cc(ch, start + span*i/count, num, value)
                last = value


# Bass, then piano from the bottom up. Inner voices follow the bass
# down by semitones while the high A stays put.
VOICES = {
    'd': (38, 53, 62, 69), 'dC#': (37, 53, 61, 69),
    'dC': (36, 53, 60, 69), 'GB': (35, 55, 59, 65),
    'Bb': (34, 53, 58, 62), 'eø': (40, 55, 58, 62),
    'A': (33, 55, 61, 64), 'A9': (33, 58, 61, 67),
    'g': (43, 55, 58, 62), 'gF': (41, 55, 58, 62),
    'Eb': (39, 55, 58, 63), 'C': (36, 52, 58, 67),
    'F': (41, 53, 57, 65), 'FE': (40, 53, 57, 64),
    'D': (38, 54, 60, 69), 'Fa': (45, 53, 60, 65),
    'Bb6': (34, 55, 62, 65), 'b°': (35, 56, 62, 65),
    'dA': (33, 53, 62, 69), 'A4': (33, 55, 62, 64),
    'E': (40, 56, 62, 64), 'F7': (41, 57, 60, 63),
}
CHART = """
d dC# dC A9
d dC# dC GB Bb eø A d
d D g gF eø A d C
F FE d F7 Bb b° Fa C
F D g Eb eø E A4 A9
d dC# dC GB Bb eø A d
g E dA A9
d:dC# dC:GB eø:A9 A:d
""".split()
assert len(CHART) == len(TEMPI) == 52


def chord(bar, step=0):
    names = CHART[bar-1].split(':')
    return VOICES[names[-1 if step >= 8 else 0]]


# Sixteenth-note spans. A dot is a rest, ! leans into the note,
# a trailing slash cuts it short. Unwritten ends of bars are silent.
def line(ch, first, score, level):
    for bar, measure in enumerate(score.split('|'), first):
        step = 0
        for token in measure.split():
            key, span = token.split(':')
            n = int(span)
            if key != '.':
                v = level + (15 if '!' in key else 3 if step in (0, 6, 12) else -5)
                gate = .46 if '/' in key else .96 if ch == 1 else .87
                note(ch, bar, step, n*gate, int(key.strip('!/')), v)
            step += n
        assert step <= 16, (bar, measure)


HOOK = """
!77:5 76:1 74/:2 .:2 69/:2 70:2 69:2 |
!73:3 74:1 76:6 .:2 69/:2 69/:2 |
!77:4 81:2 79:3 77:1 76:2 72:4 |
71:6 74/:2 .:2 71:2 72:2 74:2
"""


def soloists():
    line(0, 2, '.:10 69/:2 70:2 69:2 | 72:6 65/:2 | .:12 69/:2 69/:2', 83)
    line(0, 5, HOOK, 91)
    line(0, 9, """
    !77:6 74:2 70:3 69:1 67:4 | 64:3 65:1 67:2 70:4 74:2 77:2 76:2 |
    76/:2 73/:2 .:2 !70:3 69:1 67:2 64:2 61:2 | 62:8 .:4 69/:2 69/:2 |
    !77:5 76:1 74/:2 .:2 77:2 81:2 80:2 | 81:4 78:2 !84:5 81:1 78:2 74:2 |
    70:3 69:1 67:6 74:2 79:4 | 82:6 81:2 79:2 77:2 74:4 |
    76:2 77:2 79:2 82:4 79:2 76:2 74:2 | !73:6 70/:2 .:2 69:2 67:2 64:2 |
    65:4 69:2 74:6 72:2 69:2 | 70:3 69:1 67:4 64/:2
    """, 91)
    line(1, 6, '.:8 61:4 64:4 | 65:8 64:4 60:4 | 59:10 62:6 | 65:12', 69)
    line(1, 12, '.:6 65:2 64:2 62:6 | 69:12 | 66:8 69:8 | 67:10 65:6 | 62:12', 74)

    line(1, 20, """
    .:10 67:2 69:2 70:2 |
    !72:10 69:2 65:4 | 64:6 65:2 69:4 72:2 76:2 |
    !77:8 76:3 74:1 69:4 | 75:6 72:2 69:6 65:2 |
    62:4 65:2 70:8 69:2 | 68:6 71:2 74:4 77:4 |
    76:2 77:2 81:6 79:2 77:4 | 76:8 .:2 67:2 69:2 70:2 |
    72:6 77:6 76:2 72:2 | 78:6 81:4 84:2 81:2 78:2 |
    !79:10 74:2 70:4 | 67:3 70:1 75:6 74:2 70:4 |
    67:6 70:2 76:8 | 80:6 76:2 74:4 71:4 |
    69:4 76:4 74:8 | 73:8
    """, 88)
    line(0, 23, '.:8 62:2 64:2 65:4 | 69:6 67:2 63:6', 68)
    line(0, 27, '.:10 65/:2 69/:2 72/:2 | 70:4 67:2 64:4', 72)
    line(0, 33, """
    .:10 64/:2 67:2 70:2 | 74:4 71:2 68:4 .:2 64/:2 64/:2 |
    !72:5 71:1 69/:2 .:2 64/:2 65:2 64:2 | 67:4 64:2 61/:2 .:4 69/:2 69/:2
    """, 84)
    line(0, 37, HOOK, 98)
    line(1, 37, """
    62:6 65:4 64:2 62:4 | 69:8 67:4 64:4 | 65:6 60:6 64:4 | 67:8 65:6 |
    62:4 65:2 70:6 69:4 | 67:6 64:4 67:2 70:4 | 69:6 67:2 64:4 61:4 |
    62:6 65:4 69:6 | 70:8 74:8 | 71:6 68:2 64:4 68:4 | 69:12
    """, 77)
    line(0, 41, """
    !77:3 76:1 77:2 82:4 81:2 77:4 | 79:3 77:1 76:2 74:4 70:2 67:4 |
    69/:2 70/:2 .:2 !76:3 74:1 73:2 70:2 69:2 | 74:6 69:2 65:4 69/:2 69/:2 |
    79:5 77:1 74:2 70:2 74:2 77:2 79:2 | 80:3 79:1 80:2 83:4 80:2 76:4 |
    77:2 81:2 86:8 84:2 81:2 | !82:3 81:1 79:2 73/:2 |
    .:4 69/:2 69/:2 77:5 76:1 74:2 | 72:4 69:2 65:2 71:4 74:4 |
    76:3 77:1 79:2 76:2 73:6 | !69:5 .:3 !74/:4
    """, 97)


def ensemble():
    for bar in range(1, 53):
        root, low, mid, high = chord(bar)
        if 21 <= bar <= 34:
            # Leave room for the long line. The piano hands separate,
            # then the harp picks up the top note on the other side.
            note(2, bar, 0, 7, root, 83)
            note(2, bar, 8, 5, root+12, 64)
            for ch, step, pitch in [(3, 0, low), (4, 2, mid), (5, 3, high)]:
                note(ch, bar, step, 10-step, pitch, 63 + (bar-21)//2)
                if bar % 2 == 0:
                    note(ch, bar, 12, 2, pitch, 53)
            for step, pitch in zip((6, 9, 12, 14), (high, mid, low, mid)):
                note(6, bar, step, 1.8, pitch+12, 68 if step == 6 else 53)
            if bar >= 29:
                note(7, bar, 13, 2.8, 49, 55 + 5*(bar-29))
            continue

        # (attack, gate, accent) in sixteenths. Switch between marcato
        # in four and tresillo. The rests before pickups are ensemble cuts.
        if bar in (4, 20, 36, 48):
            hits = [(0, 3, 102), (6, 1, 91)]
        elif bar == 52:
            hits = [(0, 5, 107), (8, 1.8, 120)]
        elif bar >= 49:
            hits = [(0, 3, 98), (4, 1, 70), (8, 5, 106)]
        elif bar <= 3 or 9 <= bar <= 11 or 37 <= bar <= 47:
            hits = [(0, 3, 99), (6, 1.6, 88), (12, 1.4, 94)]
        elif bar in (12, 16, 35):
            hits = [(0, 5, 101), (8, 1, 82), (10, 1, 76), (12, 2, 94)]
        else:
            hits = [(0, 2.8, 94), (4, 1, 71), (8, 2.3, 88), (12, 1, 76)]

        for step, gate, v in hits:
            bass, *keys = chord(bar, step)
            if step in (4, 6, 10) and bass <= 43:
                bass += 12
            if step == 12 and bar < 48:
                target = chord(bar+1)[0]
                bass = target + (1 if root > target else -1)
            note(2, bar, step, gate, bass, v)
            for ch, pitch in enumerate(keys, 3):
                note(ch, bar, step, gate*.84, pitch, v-18 + (5 if ch == 5 else 0))
            if bar >= 5 and (gate < 2 or bar >= 37):
                note(7, bar, step, .8, 45, v-25)

        if bar in (1, 2, 3, 7, 11, 15, 19, 35, 39, 43, 47):
            note(7, bar, 14, 1.9, 51, 74)
        if bar in (4, 20, 36, 48, 51, 52):
            continue
        if bar in (3, 8, 12, 16, 40, 44):
            for step, pitch in zip((8, 10, 12, 14), (low, mid, high, mid)):
                note(6, bar, step, 1.6, pitch+12, 76-step)
        elif bar >= 5:
            note(6, bar, 2, 1.3, mid+12, 57)
            note(6, bar, 10, 1.4, high+12, 66)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--out', default='tango.json')
    args = parser.parse_args()
    soloists()
    ensemble()
    # Bellows pressure, and a brighter edge as the two lines converge.
    curve(0, 74, [(1, 76), (5, 89), (12, 80), (16, 96), (21, 70),
                  (33, 75), (37, 91), (48, 101), (49, 78), (52, 94)])
    curve(1, 11, [(1, 92), (20, 92), (23, 125), (26, 101), (30, 127),
                  (33, 108), (35, 124), (37, 94), (47, 113)])
    for ch, pan in enumerate(PANS):
        cc(ch, starts[-1] - .003, 123, 0)
        cc(ch, starts[-1], 11, 127)
        cc(ch, starts[-1], 10, pan)

    by_ms = {}
    for t, order, msg in sorted(ev):
        by_ms.setdefault(round(t*1000), []).append((order, msg))
    events = [[ms, sum((msg for _, msg in sorted(group)), [])] for ms, group in sorted(by_ms.items())]
    data = dict(title="The Missing Stair", poly=False, programs=PROGRAMS, pans=PANS,
                events=events, length_ms=events[-1][0])
    with open(args.out, 'w', encoding='utf-8') as out:
        json.dump(data, out)
    print(f"{args.out}: {len(events)} event times, {len(ev)} messages, {starts[-1]:.1f} s")


if __name__ == '__main__':
    main()
