#!/usr/bin/env python3
"""Vela Patrol — opening titles for an imaginary space adventure.
G minor, 4/4, 120 bpm. Each bar lasts two seconds.
    python tools/vela_events.py --out temp/compose/vela.json

 1-4   Beacon through static, rhythm section enters
 5-12  Main call and horn replies
13-20  The crew, lower and more rhythmic, in the relative major
21-28  Horn takes the head, Moog answers, interrupted cadence
29-36  Adrift, the opening intervals stretched across changing skies
37-40  Ignition over a rising bass
41-48  Main call, brass accents and running sequencer
49-56  Higher answer, extended crest and descent
57-60  Stops, pickup and sustained G minor fading out
61-63  Silent release and controller reset

Cards in order: kick/toms, snare and hats, Moog bass, wah chord stabs,
paraphonic strings, flugelhorn, wind then sequencer and zaps, gliding Moog lead.
Composed by GPT 6.3 Astra (OpenAI, in Codex) from tools/compose_brief.md (2026-12-30).
"""
import argparse
import json

BPM = 120
STEP = 60 / BPM / 4
K, KIT, B, W, S, H, A, L = range(8)
PROGRAMS = [32, 33, 17, 48, 49, 54, 25, 18]
PANS = [64, 69, 64, 32, 85, 43, 99, 64]
ev = []

# Root, fifth (or chord tone for slash bass), close upper voices, bass turnaround.
CH = {
    'g': (43, 50, (55, 58, 62), 41),
    'Eb': (39, 46, (55, 58, 62), 38),
    'C9': (36, 43, (52, 58, 62), 40),
    'D7': (38, 45, (54, 57, 60), 42),
    'Bb/F': (41, 46, (53, 58, 62), 41),
    'Bb': (34, 41, (53, 57, 62), 36),
    'd': (38, 45, (53, 57, 60), 40),
    'c': (36, 43, (51, 55, 58), 39),
    'F': (41, 48, (53, 57, 60), 36),
    'Ab': (32, 39, (51, 55, 60), 34),
    'Ds': (38, 45, (55, 57, 60), 38),
}
HOME = 'g Eb C9 D7 g Bb/F Eb D7'.split()
CHART = ('g g Eb D7'.split() + HOME + 'Bb d Eb c F Bb c D7'.split() + HOME
         + 'Eb Eb c c Ab Ab Ds Ds c D7 Eb D7'.split() + HOME
         + 'g Eb C9 F Bb c Eb D7 Eb D7 g g'.split())


def time(bar, step=0):
    return ((bar - 1) * 16 + step) * STEP


def cc(ch, t, num, val):
    ev.append((t, 1, [176 | ch, num, round(val)]))


def play(ch, bar, s, length, pitch, vel):
    t = time(bar, s)
    ev.append((t, 3, [144 | ch, pitch, vel]))
    ev.append((t + length * STEP, 2, [128 | ch, pitch, 0]))


def ramp(ch, bar, start, end, num, lo, hi):
    count = max(1, int((end - start) * STEP / .045))
    prev = None
    for i in range(count + 1):
        x = i / count
        value = round(lo + x * (hi - lo))
        if value != prev:
            cc(ch, time(bar, start + x * (end - start)), num, value)
            prev = value


def chord(ch, bar, s, length, pitches, vel):
    for i, p in enumerate(pitches):
        cc(ch, max(0, time(bar, s) - .008), 102 + i, 64 + p - pitches[0])
    play(ch, bar, s, length, pitches[0], vel)


def rhythm(b, end):
    for s in range(0, end, 4):
        if b == 1 and s or b == 37 and s % 8:
            continue
        play(K, b, s, .88, 36, (119, 108, 114, 110)[s // 4])
        if b in (1, 37):
            continue
        if s in (4, 12):
            play(KIT, b, s+.04, 1.16, 44, 108 if s == 4 else 115)
        elif b > 4:
            play(KIT, b, s, .24, 96, 42)
        if s+2 < end and not (b in (12, 40) and s == 8):
            gate = .72 if s == 8 and b % 4 == 2 else (1.84 if 41 <= b <= 56 else 1.48)
            play(KIT, b, s+2, gate, 92, 63 if s % 8 else 57)
    if b in (4, 20, 56):
        toms = {4:(56,51,46), 20:(46,53), 56:(60,53,45)}[b]
        cc(K, time(b,9)-.004, 11, 99)
        for i, n in enumerate(toms):
            play(K, b, end-len(toms)+i, .78, n, 86+9*i)
        cc(K, time(b,13), 11, 65)
    elif b in (12, 40):
        for s in range(10 if b == 12 else 9, 12):
            play(KIT, b, s, .65, 38+s, 78+(s-9)*15)
    elif b % 4 == 2 and end == 16:
        play(KIT, b, 11, .38, 48, 49)
    if 41 <= b <= 54 and b % 2 == 0 and end == 16:
        play(K, b, 14, .74, 36, 98)


def groove(b, end, root, fifth, voices, turn):
    # The octave pops just ahead of the backbeat, answered by the wah on 6.
    bass = [(0, root, 2.45), (3, root+12, .75), (4, root, 1.36),
            (6, fifth, 1.48), (8, root, 1.72), (10, root+12, .8),
            (11, fifth, .74), (13, root, 1.32), (15, turn, .74)]
    if b % 2 == 0:
        bass[1:4] = [(3, fifth, .74), (5, root+12, 1.6), (7, fifth, .72)]
    if b in (1, 2, 37, 38):
        bass = [(0, root, 5), (8, fifth, 2), (11, root+12, 2)]
    for s, n, length in bass:
        if s < end:
            play(B, b, s, min(length, end-s-.16), n, 106 if s % 8 == 0 else 91 if s%2 == 0 else 81)
    hits = (3, 6, 11, 14) if b % 2 else (2, 7, 10, 13)
    if b in (1, 37):
        hits = ()
    elif b in (4, 12, 20, 28, 40, 48, 56, 57, 58):
        hits = (0, 6, 8)
    elif 41 <= b <= 56 and b % 2:
        hits = (0, 3, 6, 11)
    if 5 <= b <= 55:
        # Open the voicing above the strings and leave room for the solos.
        voices = (voices[1], voices[2], voices[0]+12)
        if b in (5, 7, 9, 11, 15, 19, 21, 23, 25, 27, 45, 49, 51, 53, 55):
            hits = hits[1::2]
    for s in hits:
        if s >= end:
            continue
        accent = s in (0, 6, 10)
        ramp(W, b, s, s+.72, 74, 59, 91 if accent else 78)
        ramp(W, b, s+1, s+1.68, 74, 88 if accent else 77, 55)
        chord(W, b, s, 1.56 if accent else .83, voices, 87 if accent else 68)


def backing(b, symbol):
    root, fifth, voices, turn = CH[symbol]
    # Leave the top of the Eb and Bb chords clear when the tune lands on the root.
    if b in (11, 27, 47, 50, 55):
        voices = (51, 55, 58)
        turn = 41
    if b in (18, 53):
        voices = (53, 58, 62)
    if b == 19:
        turn = 43
    if b == 33:
        voices = (56, 60, 63)
    if b in (10, 26):
        voices = (53, 57, 62)
    space = 29 <= b <= 36
    end = {4:12, 12:12, 20:12, 28:8, 40:12, 48:8, 56:12, 57:10, 58:8}.get(b, 16)
    if not space:
        rhythm(b, end)
        groove(b, end, root, fifth, voices, turn)
    elif b % 2:
        play(B, b, 0, 19, root, 73)
    if b >= 33 and space:
        # Delayed offbeats, then the bass picks up the other half of the pulse.
        high = 60 if b < 35 else 62
        for s in range(2, 16, 4):
            play(A, b, s, 1.08, high if s == 10 else fifth+12, 57)
        if b == 36:
            for s in (4, 8, 12):
                play(B, b, s, 1.34, root, 67+s)
            chord(S, b, 8, 7.5, CH['D7'][2], 75)
            ramp(S, b, 8, 15, 11, 64, 82)
    if space and b % 2 == 0:
        return
    if b not in (13, 14, 17, 18, 38, 41, 42, 43, 44):
        length = 23.6 if b == 35 else 30 if space else end-.6
        chord(S, b, 0, length, voices, 76)
        ramp(S, b, 0, length*.64, 11, 43, 88 if space else 74)
        ramp(S, b, length*.7, length, 11, 88 if space else 74, 47)
    if b < 3 or b in (28, 33, 35, 58):
        return
    pool = (*voices, voices[0]+12)
    if b == 14:
        pool = (50, 57, 60, 62)
    pattern = (2, 0, 3, 1, 2, 3, 0, 2, 1, 0, 2, 3, 1, 2, 0, 3)
    if space:
        steps = (3, 10, 14, 19, 26)
    elif b == 55:
        steps = (0, 1, 9, 11, 13, 15)
    elif b in (3, 19, 39, 47):
        steps = range(16)
    elif 41 <= b <= 56 or b in (37, 38):
        steps = (0, 1, 3, 5, 6, 7, 9, 10, 11, 13, 15)
    else:
        steps = (1, 3, 6, 7, 9, 11, 14, 15)
    for s in steps:
        if (b == 43 and s >= 10) or (b == 44 and s < 9):
            continue  # sequencer takes the answer here
        if s < end or space:
            pitch = pool[pattern[s%16]]
            if b == 39:
                pitch = voices[s%3] + 12*(s//8)
            play(A, b, s, 1.8 if space else .66, pitch, 64 if s%4 else 76)


# Start, pitch, duration in sixteenths. A negative duration ties into
# the next pitch with a three-millisecond overlap for portamento.
# The first note lasts through the backbeat. Drop a fifth, dip one
# more step, then anticipate the change of harmony on the last quarter.
HEAD = [(0,74,6), (6,67,-3), (9,65,2), (11,70,5)]
PICKUP = [(12,72,2), (14,69,2)]


def answer(pitches):
    # Three sixteenths between attacks, straddling beat one.
    return list(zip((11,14,17,20), pitches, (2,2,2,5)))


SIGNAL = answer((64,70,69,66))
CALL = [
    HEAD, [(0,67,7)],
    [(0,72,5), (6,67,3)] + SIGNAL,
    [],  # last two notes of SIGNAL
    [(0,74,5), (6,67,3), (10,70,5)],
    [(0,65,3), (3,69,3), (8,74,5)],
    [(0,75,-4), (4,74,3), (8,70,4), (13,67,2)],
    [(0,69,5), (6,66,4)],
]
CREW = [
    [(2,62,2), (5,65,2), (8,69,5)],
    [(0,65,3), (3,64,-2), (5,62,3)],
    [(2,62,2), (5,67,2), (8,70,5)],
    [(0,67,-3), (3,63,4)],
    [(0,65,2), (3,69,2), (6,72,5), (12,69,3)],
    [(0,70,7), (9,65,2), (12,62,3)],
    [(0,63,3), (3,67,2), (6,70,-4), (10,72,4)],
    [(0,69,-4), (4,66,5)],
]
CREST = [
    HEAD, [(0,67,5), (6,74,-2), (8,75,6)],
    [(0,76,6), (6,79,-3), (9,76,2), (11,74,5)],
    [(0,77,8)],
    [(0,77,3), (3,74,2), (6,70,4), (12,74,3)],
    [(0,75,-5), (5,72,2), (8,67,6)],
    [(0,70,3), (3,74,-3), (6,75,5), (12,70,3)],
    [(0,69,-4), (4,66,6)],
]


def line(ch, b, notes, level=102):
    if ch == L:
        last, _, dur = notes[-1]
        end = last + abs(dur)
        onset = notes[0][0]
        span = end - onset
        ramp(L, b, onset, onset+span*.45, 11, level-3, level+2)
        ramp(L, b, onset+span*.6, end-.25, 11, level+2, level-4)
    for s, pitch, dur in notes:
        gate = -dur+.024 if dur < 0 and ch == L else abs(dur)-.22
        vel = 111 if 50 <= b <= 52 else 101
        if ch != L:
            vel = 98 if ch == A or 20 <= b <= 23 else 84
        play(ch, b, s, gate, pitch, vel - (6 if s%4 else 0))


def melodies():
    for b in (4, 20, 40, 48, 58):
        line(H if b == 20 else L, b, PICKUP)
    for start, tune in ((5,CALL), (13,CREW), (21,CALL), (41,CALL), (49,CREST)):
        for i, notes in enumerate(tune):
            b = start+i
            if not notes:
                continue
            if b in (21, 22):
                line(H, b, notes)
                continue
            if b in (23, 43):
                notes = notes[:2]
                line(H if b == 23 else A, b, SIGNAL)
            if b == 25:
                notes = [(0,70,3), (4,74,4), (10,67,5)]
            if b == 28:
                notes = [(0,69,6)]
            if b == 45:
                notes = [(0,74,4), (5,79,-3), (8,77,2), (11,74,4)]
            if b == 48:
                notes = [(0,69,4), (5,66,3)]
            if b == 46:
                notes = [(0,70,6)]
            line(L, b, notes, 106 if 50 <= b <= 52 else 102)
    line(H, 3, answer((67,74,72,69)))
    line(H, 6, answer((55,62,60,58)))
    line(H, 8, answer((66,72,70,67)))
    line(L, 22, [(8,74,3), (11,70,4)])
    line(L, 24, [(10,72,3), (13,69,3)])
    line(H, 42, [(0,58,8), (10,62,5)])
    line(H, 44, [(0,57,9), (11,60,4)])
    for b, pitches in {14:(57,60,65), 16:(58,63,67), 46:(65,62,58), 52:(72,69,65)}.items():
        line(H, b, list(zip((8,11,14), pitches, (3,2,2))))
    line(H, 2, [(s, n-12, abs(d)) for s, n, d in HEAD])
    # Stretch the drop and recovery over two bars.
    line(L, 29, [(0,74,12), (12,67,-6), (18,65,4), (22,70,6), (28,67,4)], 100)
    line(H, 31, [(0,72,9), (12,67,6), (19,63,9)])
    line(L, 33, [(0,75,12), (12,68,-6), (18,67,4), (22,72,9)], 100)
    line(H, 35, [(0,69,10), (12,67,7), (21,60,6)])
    for b, p, low in ((37,63,60), (38,66,62), (39,70,62), (40,69,66)):
        line(H, b, [(0,p,4), (6,low,2), (9,p,2)])
    line(L, 57, [(0,74,4), (4,67,2), (6,70,4)])
    line(H, 57, answer((55,62,60,57)))
    line(L, 58, [(0,72,-3), (3,69,2), (6,66,2)])
    play(L, 59, 0, 24, 79, 104)
    play(B, 59, 0, 24, 43, 111)
    play(K, 59, 0, 1, 36, 124)
    play(KIT, 59, 0, 1.5, 45, 108)
    play(H, 59, 0, 24, 62, 88)
    chord(W, 59, 0, 24, (58,62,67), 90)
    chord(S, 59, 0, 24, CH['g'][2], 90)
    for ch, level in ((L,103), (H,88), (B,95), (W,78), (S,80)):
        cc(ch, time(59)-.01, 11, level)
        ramp(ch, 59, 10, 27, 11, level, 0)
    cc(W, time(59)-.01, 74, 86)


def effects():
    for ch, level in enumerate((65, 96, 95, 78, 43, 88, 65, 102)):
        cc(ch, .001 if ch in (W, H, L) else 0, 11, level)
    cc(L, .002, 68, 127)
    cc(W, .002, 71, 72)
    play(A, 1, 0, 24, 60, 75)
    ramp(A, 1, 0, 23, 74, 40, 99)
    ramp(A, 1, 0, 24, 10, 10, 112)
    ev.append((time(2,14), 0, [192 | A, 41]))
    cc(A, time(2,15), 10, PANS[A])
    cc(A, time(2,15), 71, 60)
    for b, bars, lo, hi in ((3,2,48,80), (5,8,54,71), (13,8,52,77),
                            (21,7,65,51), (29,8,71,44), (37,4,43,83),
                            (41,8,57,73), (49,9,65,49)):
        ramp(A, b, 0, bars*16-1, 74, lo, hi)
    ramp(A, 29, 0, 62, 10, 99, 22)
    ramp(A, 33, 0, 62, 10, 22, 99)
    ramp(H, 20, 9, 12, 11, 88, 105)
    ramp(H, 24, 9, 12, 11, 105, 88)
    ramp(A, 43, 9, 11, 11, 65, 92)
    ramp(A, 44, 8, 10, 11, 92, 65)
    ramp(W, 37, 0, 62, 71, 53, 87)
    cc(W, time(41), 71, 71)
    # Pitch dives in the two breaks, with the filter briefly wide open.
    for b in (28, 58):
        cc(A, time(b,8), 108, 24)
        cc(A, time(b,8), 74, 88)
        play(A, b, 8, 3.7, 86, 87)
        for i in range(12):
            bend = round(8192*(1-i/11))
            ev.append((time(b,8+i*.32), 1, [224 | A, bend & 127, bend >> 7]))
        ev.append((time(b,13), 1, [224 | A, 0, 64]))
        cc(A, time(b,13), 108, 2)
    for ch, pan in enumerate(PANS):
        cc(ch, time(64)-.004, 123, 0)
        cc(ch, time(64)-.002, 11, 127)
        cc(ch, time(64), 10, pan)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--out', default='vela.json')
    args = parser.parse_args()
    effects()
    for b, symbol in enumerate(CHART[:58], 1):
        backing(b, symbol)
    melodies()
    by_ms = {}
    for t, order, msg in ev:
        by_ms.setdefault(round(t*1000), []).append((order, msg))
    events = []
    for ms in sorted(by_ms):
        stream = []
        for _, msg in sorted(by_ms[ms], key=lambda item: item[0]):
            stream.extend(msg)
        events.append([ms, stream])
    data = dict(title='Vela Patrol', poly=False, programs=PROGRAMS, pans=PANS,
                events=events, length_ms=events[-1][0])
    with open(args.out, 'w', encoding='utf-8') as f:
        json.dump(data, f)
    print(f"{args.out}: {len(events)} event times, {len(ev)} messages, {data['length_ms']/1000:.1f} s")


if __name__ == '__main__':
    main()
