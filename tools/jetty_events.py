#!/usr/bin/env python3
"""Last Boat at the Jetty, original rocksteady for TouchSynth Poly.
D major, 4/4 at 80 bpm. The eighths lean back a little.
    python tools/jetty_events.py --out temp/compose/jetty.json

 1-4   Bass and offbeats, two fragments of the horn call
 5-12  Refrain, the rising sixth answered by a borrowed minor IV
13-20  Refrain varied, turning through E7 and F#7
21-28  Low bridge in B minor, sustained outer parts, climb to a stop
29-32  Dub break, the two horns trading decaying echoes
33-40  Refrain with a second horn and a higher crest
41-42  Two-beat replies, final D6 fading to silence, then 5 s release

Cards 1 kick/toms, 2 snare and closed hats, 3 Moog bass,
4 and 6 outer organ voices, 5 electric piano between them,
7 distant flugelhorn, 8 solo flugelhorn.
Composed by GPT 6.3 Astra (OpenAI, in Codex) from tools/compose_brief.md (2026-12-30).
"""
import argparse
import json

KICK, KIT, BASS, LOW, EP, HIGH, REPLY, HORN = range(8)
PROGRAMS = [32, 33, 17, 19, 28, 19, 54, 54]
PANS = [64, 64, 64, 31, 64, 97, 90, 64]
LEVELS = [105, 96, 97, 62, 81, 62, 81, 112]
BPM = 80
Q = 60 / BPM
ev = []

# Bass anchor, two destinations for the bass riff, three offbeat voices.
CHORDS = {
    'D':    (38, 45, 50, (57, 62, 66)),
    'F#m7': (42, 49, 40, (57, 61, 64)),
    'G':    (43, 50, 47, (55, 59, 62)),
    'A7':   (33, 40, 45, (55, 61, 64)),
    'Bm':   (35, 42, 47, (54, 59, 62)),
    'Em7':  (40, 47, 43, (55, 59, 62)),
    'Gm6':  (43, 50, 46, (58, 62, 64)),
    'E7':   (40, 47, 44, (56, 59, 62)),
    'F#7':  (42, 49, 46, (58, 61, 64)),
    'Bm/A': (33, 42, 47, (54, 59, 62)),
    'D/F#': (42, 45, 38, (57, 62, 66)),
    'D6':   (38, 45, 50, (54, 59, 69)),
}
REFRAIN = 'D F#m7 G A7 Bm Em7 Gm6 A7'
CHART = ('D G Em7 A7 ' + REFRAIN +
         ' D F#m7 G A7 Bm E7 Em7 F#7'
         ' Bm Bm/A G D/F# Em7 D/F# G A7'
         ' D Bm Em7 A7 ' + REFRAIN + ' D D6').split()


def time(bar, eighth=0):
    beat, off = divmod(eighth, 2)
    return (4 * (bar - 1) + beat + .55 * off) * Q


def play(card, bar, start, pitch, length, velocity, delay=0):
    t = time(bar, start) + delay
    ev.append((t, 3, [0x90 | card, pitch, velocity]))
    ev.append((t + length * Q / 2, 2, [0x80 | card, pitch, 0]))


def cc(card, t, number, value):
    ev.append((t, 1, [0xB0 | card, number, value]))


def sweep(card, number, points):
    for (a, v), (b, w) in zip(points, points[1:]):
        n = max(1, int((time(b) - time(a)) / .05))
        last = v
        for i in range(1, n + 1):
            value = round(v + (w - v) * i / n)
            if value != last:
                cc(card, time(a) + (time(b) - time(a)) * i / n, number, value)
                last = value


def mix():
    for card, level in enumerate(LEVELS):
        cc(card, 0, 11, level)
    for card in LOW, HIGH:
        for bar, level in [(5, 58), (13, 59), (21, 50), (25, 54),
                           (27, 60), (29, 55), (33, 65), (41, LEVELS[card])]:
            cc(card, time(bar), 11, level)
        cc(card, 0, 74, 62)
        sweep(card, 74, [(1, 62), (5, 85), (13, 80), (20, 92), (21, 65),
                         (25, 72), (28, 88), (29, 55), (33, 91), (41, 79)])
    cc(REPLY, 0, 74, 77)
    sweep(REPLY, 74, [(29, 77), (31, 72), (32, 55), (33, 82)])
    for bar, pan in [(3, 38), (7, 90), (11, 38), (15, 90), (19, 38),
                     (24, 90), (29, 35), (30, 93), (31, 35), (32, 93),
                     (33, 42), (37, 86), (41, 40)]:
        cc(REPLY, time(bar) - .04, 10, pan)


def rhythm(b, chord):
    root, fifth, turn, _ = CHORDS[chord]
    bridge = 21 <= b <= 24
    dub = 29 <= b <= 32
    stop = b in (4, 28, 32, 40)
    fill = b in (12, 20, 32, 40)
    # The long low note and the short octave answer frame the backbeat.
    riff = [(0, root, 2.45, 97), (3, fifth, .63, 76), (4, turn, 1.48, 91)]
    if b % 2 == 0:
        riff = [(0, root, 1.56, 96), (2, root, .62, 76), (3, turn, .68, 84),
                (4, fifth, 1.68, 91)]
    if bridge or b in (1, 29, 31):
        riff = [(0, root, 3.32, 95), (4, fifth, 1.65, 89)]
    if not stop:
        riff.append((6 if b % 2 else 7, root if b % 2 else turn, .73, 79))
    for s, pitch, gate, v in riff:
        play(BASS, b, s, pitch, gate, v)
    for s in (0, 4):
        if not (dub and s == 4 and b < 32):
            play(KICK, b, s, 36, .34, 106 if s == 0 else 96)
    if b in (6, 10, 14, 18, 30, 34, 38):
        play(KICK, b, 3, 36, .24, 77)
    if b not in (1, 29, 31):
        for s in range(6 if stop or fill else 8):
            if s in (2, 6):
                play(KIT, b, s, 47, .24, 90 if s == 2 else 98, .016)
            elif 5 <= b <= 12 and s in (0, 4):
                continue
            elif b == 28 and s >= 4:
                continue
            elif not (bridge or dub) or s in (1, 5):
                play(KIT, b, s, 96, .07, (39, 52, 0, 36, 42, 54, 0, 38)[s])
    if b == 26:
        play(KICK, b, 7, 43, .24, 81)
    if fill:
        play(KIT, b, 6, 45, .23, 90, .016)
        # Divide the long half of beat four so the last tom lands on the chop.
        pitches = {12: (52, 48, 43), 20: (48, 52, 45),
                   32: (45, 50, 55), 40: (55, 48, 43)}[b]
        for i, pitch in enumerate(pitches):
            play(KICK, b, 6, pitch, .24, 72 + 6*i, i*.275*Q)


def chops(b, voices):
    # Keep one dry offbeat ticking inside the legato bridge chords.
    hits = (1, 3, 5, 7)
    if b in (4, 28, 32, 40):
        hits = (1, 3)
    elif 21 <= b <= 24:
        hits = (1, 5) if b != 22 else (1, 7)
        # Leave D4 to the horn in the second half of 21 and 22.
        voices = {21: (54, 62, None), 22: (54, 62, None),
                  23: (55, 59, 62), 24: (57, 66, None)}[b]
    elif b in (1, 29, 30, 31):
        hits = {1: (3, 7), 29: (1,), 30: (5,), 31: (1, 5)}[b]
    for i, (card, pitch) in enumerate(zip((LOW, EP, HIGH), voices)):
        if pitch is None:
            continue
        if 21 <= b <= 26 and card != EP:
            # Clear the low G before the horn descends through F sharp.
            sustain = b <= 24 and (b, card) != (23, LOW)
            play(card, b, 0, pitch, 7.42 if sustain else 4.65, 52)
            if b <= 24:
                continue
        for s in hits:
            if b in (25, 26) and card != EP and s < 5:
                continue
            v = {1: 78, 3: 62, 5: 83, 7: 67}[s]
            play(card, b, s, pitch, .37 if s in (1, 5) else .27, v, .004*i)
        if card == EP and b in (7, 11, 15, 17, 19, 27, 35, 37, 39):
            play(card, b, 6, pitch, .36, 60)


# Each phrase is written as eighth position, MIDI pitch, gate in eighths.
CALL = [(0, 69, .76), (1, 78, 2.43), (4, 76, .9), (5, 74, 1.62)]
ANSWER = [(1, 73, 1.6), (3, 69, 1.52)]
THEME = [
    CALL, ANSWER,
    [(0, 67, .78), (1, 76, 2.46), (4, 74, .91), (5, 71, 1.58)],
    [(0, 73, 1.45), (2, 71, .8), (3, 69, 2.65), (7, 64, .72)],
    [(0, 71, 1.62), (2, 74, .84), (3, 78, 2.58), (6, 74, .86)],
    [(1, 76, 1.7), (3, 74, .78), (4, 71, 1.66)],
    [(0, 70, 2.62), (3, 74, 1.64), (5, 76, 1.6)],
    [(0, 73, 2.4), (7, 69, .62)],
]


def line(b, notes, card=HORN, level=112):
    # Lean into the crest, then ease off through the falling answer.
    peak = max(range(len(notes)), key=lambda i: notes[i][1])
    for i, (s, pitch, gate) in enumerate(notes):
        if card == HORN:
            drop = 0 if i == peak else (9 if i < peak else min(16, 6 + 4*(i-peak)))
        else:
            drop = 6 if gate < 1 else 0
        play(card, b, s, pitch, gate, level - drop)


def melodies():
    line(1, CALL[:2], level=107)
    line(2, [(4, 74, .8), (5, 71, 1.6)], REPLY, 92)
    line(3, [(0, 67, .8), (1, 76, 2.4)], level=111)
    line(4, [(4, 69, .7), (5, 73, .7), (6, 76, 1.38)])
    for b, notes in enumerate(THEME, 5):
        line(b, notes, level=105 if b in (6, 8, 10, 12) else 112)
    for b in (6, 34):
        line(b, [(5, 73, .62), (6, 69, .88)], REPLY, 91)
    line(10, [(6, 71, .72), (7, 67, .64)], REPLY, 86)

    second = [
        CALL, ANSWER[:1],
        [(2, 74, .8), (3, 79, 1.58), (5, 76, 1.6)],
        [(0, 76, 1.6), (2, 73, .8), (3, 69, 2.72)],
        [(0, 71, 1.62), (2, 74, .84), (3, 78, 1.44)],
        [(0, 76, 1.6), (2, 74, .87), (3, 71, 1.6), (5, 68, 2.36)],
        [(0, 67, 1.5), (2, 71, .78), (3, 74, 2.3), (6, 71, .79)],
        [(0, 70, 2.36), (3, 73, .7), (4, 66, 1.7)],
    ]
    bridge = [
        [(0, 59, 3.38), (4, 62, .8), (5, 66, 2.34)],
        [(1, 69, 1.5), (3, 66, .7), (4, 62, 2.48)],
        [(0, 59, .79), (1, 67, 3.47), (5, 66, .69), (6, 64, .89)],
        [(1, 62, 1.6), (3, 66, .72), (4, 69, 2.36)],
        [(0, 64, .8), (1, 71, 2.36), (4, 67, 1.5), (6, 64, .8)],
        [(0, 66, .8), (1, 74, 2.36), (4, 69, 1.5), (6, 66, .8)],
        [(0, 67, .8), (1, 76, 2.36), (4, 74, .8), (5, 79, 2.3)],
        [(0, 76, 1.68), (2, 73, .88), (3, 69, 2.4)],
    ]
    for b, notes in enumerate(second + bridge, 13):
        line(b, notes, level=105 if b in (14, 16, 18, 20, 28) else 112)
    line(14, [(4, 69, .8), (5, 73, 1.42), (7, 71, .62)], REPLY, 99)
    line(16, [(6, 73, .8), (7, 76, .65)], REPLY, 90)
    line(17, [(5, 74, .7), (6, 71, 1.36)], REPLY, 96)

    # Re-strike only the head of the call, three eighths later on the far side.
    for s, card, level in [(0, HORN, 110), (3, REPLY, 92), (6, HORN, 61)]:
        line(29, [(s, 69, .56), (s+1, 78, .75)], card, level)
    # Only the distant answer survives. Then the last E repeats into darkness.
    line(30, [(3, 66, .56), (4, 74, .75)], REPLY, 90)
    line(31, [(0, 67, .56), (1, 76, .75)])
    for s, v in [(3, 90), (5, 70), (7, 50)]:
        play(REPLY, 31, s, 76, .65, v)
    line(32, [(1, 76, .69), (2, 73, .76)], REPLY, 84)
    line(32, [(4, 69, .72), (5, 73, .71), (6, 76, 1.4)])
    final = [
        CALL, ANSWER,
        [(0, 67, .78), (1, 76, 1.5), (3, 79, 1.5), (5, 76, 1.5)],
        THEME[3],
        [(0, 71, .8), (1, 78, 1.5), (3, 81, 2.55), (6, 78, .8)],
        [(0, 79, 2.47), (3, 76, 1.52), (5, 74, .7), (6, 71, 1.5)],
        THEME[6],
        [(0, 76, .8), (1, 79, 1.48), (3, 76, .72), (4, 73, 1.66)],
    ]
    for b, notes in enumerate(final, 33):
        line(b, notes, level={34: 106, 36: 106, 37: 119, 38: 108}.get(b, 112))
    line(33, [(4, 69, .69), (5, 66, 1.22)], REPLY, 88)
    line(35, [(1, 71, 1.16), (3, 74, 1.17), (5, 71, 1.14)], REPLY, 86)
    line(37, [(0, 66, .68), (1, 74, 1.2), (3, 78, 2.14), (6, 74, .68)], REPLY, 90)
    line(38, [(3, 71, 1.26), (5, 67, 1.89)], REPLY, 84)
    line(39, [(0, 62, 2.2), (3, 67, 1.34), (5, 67, 1.15)], REPLY, 86)
    line(40, [(1, 76, 1.12), (3, 73, .58), (4, 69, 1.27)], REPLY, 87)


def ending():
    line(41, [(0, 74, 2.53), (4, 69, .8), (5, 78, 1.7)])
    line(41, [(2, 69, .8), (3, 78, 1.55)], REPLY, 88)
    line(42, [(0, 74, 8)], level=108)
    for b, s in [(41, 0), (41, 4), (42, 0)]:
        play(KICK, b, s, 36, .38, 104)
        play(BASS, b, s, 45 if s else 38, 8 if b == 42 else 2.5, 98)
        for card, pitch in zip((LOW, EP, HIGH), CHORDS[CHART[b-1]][3]):
            play(card, b, s if b == 42 else s+1, pitch, 8 if b == 42 else .45, 79)
    # Leave the attack intact, then fade over the last two seconds of D6.
    for card in BASS, LOW, EP, HIGH, HORN:
        for i in range(1, 51):
            cc(card, time(43) - (50-i)*.04, 11, round(LEVELS[card]*(1-i/50)))
    end = max(t for t, order, _ in ev if order == 2) + 5
    for card, pan in enumerate(PANS):
        cc(card, end, 123, 0)
        cc(card, end + .002, 11, 127)
        cc(card, end + .003, 10, pan)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--out', default='jetty.json')
    args = parser.parse_args()
    mix()
    for b, chord in enumerate(CHART[:40], 1):
        rhythm(b, chord)
        chops(b, CHORDS[chord][3])
    melodies()
    ending()
    by_ms = {}
    for t, order, msg in ev:
        by_ms.setdefault(round(1000*t), []).append((order, msg))
    events = []
    for ms in sorted(by_ms):
        stream = []
        for _, msg in sorted(by_ms[ms], key=lambda e: e[0]):
            stream.extend(msg)
        events.append([ms, stream])
    data = dict(title="Last Boat at the Jetty", poly=False, programs=PROGRAMS,
                pans=PANS, events=events, length_ms=events[-1][0])
    with open(args.out, 'w', encoding='utf-8') as f:
        json.dump(data, f)
    print(f"{args.out}: {len(events)} event times, {len(ev)} messages, {data['length_ms']/1000:.1f} s")


if __name__ == '__main__':
    main()
