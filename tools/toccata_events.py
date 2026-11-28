#!/usr/bin/env python3
"""Bach's Toccata BWV 565 (sim/behav/pieces.py, the Space Toccata's main part) as timed MIDI events for eight voice
cards on the backplane: one monophonic track per card (MIDI channel k -> card k+1, bench_ctrl 'V' 8 with V_PARTS).

    python tools/toccata_events.py [out.json]

The piece has nine tracks (m1-m8 manual, pedal); m5 is folded into m4 (4 overlapping notes, the earlier one
shortened to end where the next starts). Programs: the manuals on moog_toccata, the pedal on moog_bass; pan per
track from the piece's mix (CC 10). The cutoff automation of the original is left out (each preset's own filter).
Output: {"programs": [...], "pans": [...], "events": [[t_ms, [midi bytes ...]], ...], "length_ms": ...}
"""
import json, os, sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(os.path.dirname(HERE), "sim", "behav"))
import pieces as P  # noqa: E402

TRACKS = [["m1"], ["m2"], ["m3"], ["m4", "m5"], ["m6"], ["m7"], ["m8"], ["pedal"]]
PRESET = {"moog_toccata": 19, "moog_bass": 17}
VEL = 100


def main(out):
    tp, step = P._tp, P.TOCCATA_STEP_MS
    ev = {}
    programs, pans = [], []
    for ch, names in enumerate(TRACKS):
        notes = sorted(n for k in names for n in tp[k][0] if n[2])
        mono = []
        for i, (s, d, m, f) in enumerate(notes):              # one card plays one note at a time
            if i + 1 < len(notes):
                d = min(d, notes[i + 1][0] - s)
            if d > 0:
                mono.append((s, d, m))
        for s, d, m in mono:
            ev.setdefault(s * step, [[], []])[1] += [0x90 | ch, m, VEL]
            ev.setdefault((s + d) * step, [[], []])[0] += [0x80 | ch, m, 0]
        programs.append(PRESET["moog_bass" if names == ["pedal"] else "moog_toccata"])
        pans.append(int(round(64 + 63 * P._pan[names[0]])))
    events = [[t, offs + ons] for t, (offs, ons) in sorted(ev.items())]      # note-offs first at the same time
    length = max(t for t, _ in events)
    json.dump(dict(programs=programs, pans=pans, events=events, length_ms=length), open(out, "w"))
    print(f"{out}: {sum(len(b) // 3 for _, b in events)} MIDI messages, {len(events)} time points, "
          f"{length / 1000:.1f} s; programs {programs}, pans {pans}")


if __name__ == "__main__":
    main(sys.argv[1] if len(sys.argv) > 1 else "toccata_events.json")
