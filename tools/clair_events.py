#!/usr/bin/env python3
"""Debussy, Clair de lune (Suite bergamasque), for the poly part over the eight cards -> an event file for bp_play.py.

    python3 clair_events.py clair.mid [--out clair.json] [--prog 27] [--tempo 1.0]

Source: the Mutopia Project's public-domain edition (Mutopia-2010/12/21-1778, typeset by Keith O'Hara from the 1905
E. Fromont edition), https://www.mutopiaproject.org/cgibin/piece-info.cgi?id=1778 - the .mid from that page.
Both hands go to MIDI channel 1 (the poly part); the controller's allocation spreads the notes over the cards
(midi.md 2). Each card gets its own pan first (parts mode), so successive notes move across the stereo field.
The file has no pedal: the preset's release stands in for it.

[2026-12-06] The file is flat (every velocity 90, one quarter = 1 s throughout); with --expr (default) the events get a
performance, by bar (9/8, 4.5 quarters; bar 1 starts at quarter 0):
  dynamics  a velocity curve after the score's sections: pp at the start, swelling through the Tempo rubato (bar 19),
            pp again at Un poco mosso (27), growing through En animant (37) to the climax (41-42), Calmato (43),
            pp at Tempo I (51), morendo to the end (DYN);
  voicing   the top note of each right-hand chord (track 1) is the melody: +14; the other right-hand notes -4, the
            left hand -10, its lowest note (the bass) -4;
  rubato    a tempo factor per bar (TEMPO: Un poco mosso / En animant faster, ritardandi at the phrase ends, the last
            bars broadening), applied as a continuous time warp;
  roll      chords of three or more notes in one hand are spread bottom-up, 12 ms per note (at most 40 ms);
  humanize  velocity +-3, seeded (repeatable).
The cards need ep_dac (or another preset with vel_sens) for the velocities to be heard.

[2026-12-06] --voices roles (default): a sound per role instead of one poly part. Parts mode (channel k -> card k+1),
the allocation done here per group of cards (ROLES): the melody (the right hand's top notes) on cards 1-2 (song_dac),
the right hand's other notes on 3-4 (ep_dac), the left hand on 5-8 (harp_dac). In a group: the card already holding
the note, else the one released longest ago, else the one held longest (stolen: its new NOTE_ON retriggers it; the
old note's NOTE_OFF is then ignored by the controller, which releases only the card holding that note).
--voices poly: all notes on the poly part (channel 1), the controller allocates, --prog for every card.
"""
import argparse, bisect, json, os, random, sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import smf  # noqa: E402

PANS = [40, 88, 52, 76, 34, 94, 58, 70]                   # per slot: alternating left / right, wide
BAR = 4.5                                                  # quarters per bar (9/8)
DYN = [(1, 40), (9, 44), (14, 50), (15, 46), (17, 60), (19, 56), (22, 68), (25, 58), (26, 50), (27, 40), (31, 50),
       (35, 62), (37, 70), (39, 86), (41, 104), (42.5, 100), (43, 62), (47, 52), (50, 46), (51, 40), (59, 48),
       (63, 44), (66, 36), (70, 28), (73, 22)]           # (bar, velocity of a middle note), linear in between
ROLES = {"mel": ([0, 1], 29, [58, 70]),               # cards (0-based), program, pans
         "rh": ([2, 3], 28, [40, 88]),
         "lh": ([4, 5, 6, 7], 30, [30, 98, 48, 80])}
TEMPO = [(1, 1.06), (13, 1.06), (14.5, 1.25), (15, 1.04), (18, 1.04), (18.8, 1.2), (19, 1.0), (24, 1.0),
         (26.5, 1.3), (27, 0.92), (36, 0.9), (37, 0.86), (41, 0.84), (42.5, 1.15), (43, 1.08), (49, 1.08),
         (50.8, 1.35), (51, 1.06), (64, 1.06), (65, 1.12), (69, 1.2), (73, 1.5)]   # (bar, time factor: > 1 slower)


def interp(tab, x):
    xs = [p[0] for p in tab]
    i = bisect.bisect_right(xs, x)
    if i == 0:
        return tab[0][1]
    if i == len(tab):
        return tab[-1][1]
    (x0, y0), (x1, y1) = tab[i - 1], tab[i]
    return y0 + (y1 - y0) * (x - x0) / (x1 - x0)


def warp_table(q_end, dq=0.05):
    """Performed seconds at each quarter (step dq): the integral of the tempo factor."""
    t, out = 0.0, [0.0]
    for k in range(int(q_end / dq) + 2):
        q = (k + 0.5) * dq
        t += dq * interp(TEMPO, q / BAR + 1)
        out.append(t)
    return out, dq


def perform(notes, seed=1):
    """notes with beats (smf.read(..., beats=True)) -> (on_s, off_s, note, vel) with dynamics, voicing, rubato, roll."""
    rnd = random.Random(seed)
    spq = (notes[-1][0] - notes[0][0]) / (notes[-1][6] - notes[0][6])   # the file's seconds per quarter (constant)
    q_end = max((off - on) / spq + qb for on, off, _, _, _, _, qb in notes)
    wt, dq = warp_table(q_end)
    wq = lambda q: wt[int(q / dq)] + (wt[int(q / dq) + 1] - wt[int(q / dq)]) * (q / dq - int(q / dq))
    groups = {}
    for x in notes:
        groups.setdefault((round(x[6] * 96), x[4]), []).append(x)
    out = []
    for (_, trk), g in groups.items():
        g.sort(key=lambda x: x[2])
        for j, (on, off, n, v, _, _, qb) in enumerate(g):
            vel = interp(DYN, qb / BAR + 1)
            if trk == 1:
                vel += 14 if j == len(g) - 1 else -4
            else:
                vel += -4 if j == 0 else -10
            vel = int(round(max(8, min(127, vel + rnd.uniform(-3, 3)))))
            roll = min(0.040, 0.012 * j) if len(g) >= 3 else 0.0
            qoff = qb + (off - on) / spq
            role = ("mel" if j == len(g) - 1 else "rh") if trk == 1 else "lh"
            out.append((wq(qb) + roll, wq(qoff), n, vel, role))
    out.sort()
    return out


def allocate(played):
    """(on, off, note, vel, role) -> (on, off, note, vel, card): per role group, see the module doc."""
    held = {}                                              # card -> (note, off time)
    last = {}                                              # card -> last NOTE_ON / release time
    out, steals = [], 0
    for on, off, n, v, role in played:
        cards = ROLES[role][0]
        busy = {c for c in cards if c in held and held[c][1] > on}
        same = [c for c in busy if held[c][0] == n]
        free = [c for c in cards if c not in busy]
        if same:
            c = same[0]
        elif free:
            c = min(free, key=lambda c: held[c][1] if c in held else -1.0)
        else:
            c = min(busy, key=lambda c: last[c])
            steals += 1
        held[c] = (n, off)
        last[c] = on
        out.append((on, off, n, v, c))
    return out, steals


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("mid")
    ap.add_argument("--out", default="clair.json")
    ap.add_argument("--prog", type=int, default=28)        # ep_dac (27: pad_dac)
    ap.add_argument("--tempo", type=float, default=1.0)    # > 1: faster
    ap.add_argument("--flat", action="store_true")         # the file as it is (no performance)
    ap.add_argument("--voices", choices=["roles", "poly"], default="roles")
    a = ap.parse_args()
    notes, _ = smf.read(a.mid, beats=True)
    played = [(on, off, n, v, "mel" if trk == 1 else "lh") for on, off, n, v, trk, *_ in notes] if a.flat         else perform(notes)
    if a.voices == "roles":
        played, steals = allocate(played)
        programs, pans = [0] * 8, [64] * 8
        for cards, pg, pn in ROLES.values():
            for c, p in zip(cards, pn):
                programs[c], pans[c] = pg, p
        print(f"roles: {steals} notes stole a held card")
    else:
        played = [(on, off, n, v, 0) for on, off, n, v, _ in played]
        programs, pans = [a.prog] * 8, PANS
    t0 = played[0][0]
    ev = {}
    for on, off, n, v, c in played:
        ton = int(round((on - t0) / a.tempo * 1000))
        toff = max(ton + 30, int(round((off - t0) / a.tempo * 1000)) - 5)   # off a hair early: a repeated note
        ev.setdefault(ton, []).append((0, [0x90 | c, n, v]))                    # gets a clean NOTE_OFF first
        ev.setdefault(toff, []).append((1, [0x80 | c, n, 0]))
    events = []
    for t in sorted(ev):
        msgs = []
        for _, m in sorted(ev[t], key=lambda e: -e[0]):  # offs before ons at the same time
            msgs += m
        events.append([t, msgs])
    d = dict(title="Debussy: Clair de lune", poly=a.voices == "poly", programs=programs, pans=pans,
             events=events, length_ms=events[-1][0])
    json.dump(d, open(a.out, "w"))
    vs = [p[3] for p in played]
    print(f"velocity {min(vs)}...{max(vs)}, median {sorted(vs)[len(vs) // 2]}")
    print(f"{a.out}: {len(notes)} notes, {len(events)} event times, {d['length_ms'] / 1000:.1f} s, "
          f"peak polyphony {smf.polyphony(notes)}")


if __name__ == "__main__":
    main()
