#!/usr/bin/env python3
"""Debussy, Clair de lune (Suite bergamasque), for the poly part over the eight cards -> an event file for bp_play.py.

    python3 clair_events.py clair.mid [--out clair.json] [--prog 27] [--tempo 1.0]

Source: the Mutopia Project's public-domain edition (Mutopia-2010/12/21-1778, typeset by Keith O'Hara from the 1905
E. Fromont edition), https://www.mutopiaproject.org/cgibin/piece-info.cgi?id=1778 - the .mid from that page.
Both hands go to MIDI channel 1 (the poly part); the controller's allocation spreads the notes over the cards
(midi.md 2). Each card gets its own pan first (parts mode), so successive notes move across the stereo field.
The file has no pedal: the preset's long release (pad_dac) stands in for it.
"""
import argparse, json, os, sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import smf  # noqa: E402

PANS = [40, 88, 52, 76, 34, 94, 58, 70]                   # per slot: alternating left / right, wide


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("mid")
    ap.add_argument("--out", default="clair.json")
    ap.add_argument("--prog", type=int, default=27)        # pad_dac
    ap.add_argument("--tempo", type=float, default=1.0)    # > 1: faster
    a = ap.parse_args()
    notes, _ = smf.read(a.mid)
    t0 = notes[0][0]
    ev = {}
    for on, off, n, v, trk, ch in notes:
        ton = int(round((on - t0) / a.tempo * 1000))
        toff = max(ton + 30, int(round((off - t0) / a.tempo * 1000)) - 5)   # off a hair early: a repeated note
        ev.setdefault(ton, []).append((0, [0x90, n, v]))                    # gets a clean NOTE_OFF first
        ev.setdefault(toff, []).append((1, [0x80, n, 0]))
    events = []
    for t in sorted(ev):
        msgs = []
        for _, m in sorted(ev[t], key=lambda e: -e[0]):  # offs before ons at the same time
            msgs += m
        events.append([t, msgs])
    d = dict(title="Debussy: Clair de lune", poly=True, programs=[a.prog] * 8, pans=PANS,
             events=events, length_ms=events[-1][0])
    json.dump(d, open(a.out, "w"))
    print(f"{a.out}: {len(notes)} notes, {len(events)} event times, {d['length_ms'] / 1000:.1f} s, "
          f"peak polyphony {smf.polyphony(notes)}")


if __name__ == "__main__":
    main()
