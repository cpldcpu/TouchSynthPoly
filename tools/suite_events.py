#!/usr/bin/env python3
"""The 'Space Toccata' suite (01_TouchSynth/tools/suite.py) as timed MIDI for eight voice cards on the backplane: the
Aerosphere intro (wind and pads, bars 1-8, sim/behav/pieces.py) fading into Bach's Toccata BWV 565
(tools/toccata_events.py: one card per track). Board 1 recorded each part alone and mixed them; here it is one take.

    python tools/suite_events.py [out.json]

Intro on the card: the wind on DAC noise (wind_dac, program 25: dsp.c DSP_NOISE through the analog filter, its
cutoff / resonance sweeps as CC 74 / 71 every 100 ms), the pads on strings_dac (26). Eight tracks of the Toccata start
within its first 2.2 s, only the pedal later (13.8 s): the wind plays on the pedal's card 8, the pads on cards 5 and 6
(m6, m7 start 2 s in). The intro fades over its last 1.5 bars (CC 11), the Toccata enters 1 s before the end of the
fade, and after it the three cards get their Toccata program, pan and full expression back.
"""
import json, math, os, subprocess, sys, tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
STEP = 150                                             # Aerosphere: 100 bpm, a 16th = 150 ms
INTRO_END = 128 * STEP                                 # 8 bars: 19.2 s
FADE = 24 * STEP                                       # 1.5 bars
TOC_START = INTRO_END - 1000                           # the Toccata's mordent over the last second of the fade
WIND, PAD1, PAD2 = 7, 4, 5                             # MIDI channels (cards 8, 5, 6)
WIND_DAC, STRINGS_DAC = 25, 26


def cc_cut(hz):                                        # CC 74 -> PARAM 32: cutoff = 20 Hz * 2^(20 d / 256) (synth.c)
    return max(0, min(127, round(256 * math.log2(hz / 20) / 20)))


def cc_res(r):                                         # CC 71 -> PARAM 33: res * 200 = 2 d
    return max(0, min(127, round(r * 100)))


def main(out):
    tmp = os.path.join(tempfile.gettempdir(), "toccata_events.json")
    subprocess.run([sys.executable, os.path.join(HERE, "toccata_events.py"), tmp], check=True, capture_output=True)
    toc = json.load(open(tmp))
    ev = {}

    def add(t, *msg):
        ev.setdefault(int(round(t)), []).extend(msg)

    # wind: C4 for 8 bars; cutoff 200 Hz / res 0.95, from step 2 a sweep to 3000 Hz / 0.98 over 60 steps, from bar 5
    # (step 64) back to 250 Hz over 64 steps (pieces.py _aero)
    add(0, 0xB0 | WIND, 74, cc_cut(200), 0xB0 | WIND, 71, cc_res(0.95), 0x90 | WIND, 60, 100)

    def ramp(t0, t1, a, b, ctl):
        n = max(1, int((t1 - t0) / 100))
        for i in range(1, n + 1):
            add(t0 + (t1 - t0) * i / n, 0xB0 | WIND, ctl, round(a + (b - a) * i / n))
    ramp(2 * STEP, 62 * STEP, cc_cut(200), cc_cut(3000), 74)
    ramp(2 * STEP, 62 * STEP, cc_res(0.95), cc_res(0.98), 71)
    ramp(64 * STEP, 128 * STEP, cc_cut(3000), cc_cut(250), 74)
    # pads: bars 5-8, B3 / D4 then A3 / D4
    for ch, notes in ((PAD1, [(64, 32, 59), (96, 32, 57)]), (PAD2, [(64, 32, 62), (96, 32, 62)])):
        for s, d, m in notes:
            add(s * STEP, 0x90 | ch, m, 90)
            add((s + d) * STEP - 5, 0x80 | ch, m, 0)
    # fade the intro over its last 1.5 bars, then hand the three cards to the Toccata
    for i in range(1, 37):
        t = INTRO_END - FADE + FADE * i / 36
        v = round(127 * (1 - i / 36))
        for ch in (WIND, PAD1, PAD2):
            add(t, 0xB0 | ch, 11, v)
    add(INTRO_END + 50, 0x80 | WIND, 60, 0)
    for ch in (WIND, PAD1, PAD2):
        add(INTRO_END + 150, 0xC0 | ch, toc["programs"][ch], 0xB0 | ch, 10, toc["pans"][ch])
        add(INTRO_END + 250, 0xB0 | ch, 11, 127)
    # the Toccata
    for t, msg in toc["events"]:
        add(TOC_START + t, *msg)
    first = {ch: min(t for t, m in toc["events"] for k in range(0, len(m), 3)
                     if m[k] & 0xF0 == 0x90 and m[k] & 15 == ch) for ch in (WIND, PAD1, PAD2)}
    for ch, t in first.items():
        assert TOC_START + t > INTRO_END + 300, f"channel {ch} enters at {TOC_START + t} ms, before the handover"
    programs = list(toc["programs"])
    pans = list(toc["pans"])
    programs[WIND], programs[PAD1], programs[PAD2] = WIND_DAC, STRINGS_DAC, STRINGS_DAC
    pans[WIND], pans[PAD1], pans[PAD2] = 64, 42, 86                      # the suite's mix: 0, -0.35, +0.35
    events = [[t, ev[t]] for t in sorted(ev)]
    length = max(t for t, _ in events)
    json.dump(dict(programs=programs, pans=pans, events=events, length_ms=length), open(out, "w"))
    print(f"{out}: {sum(len(m) // 3 for _, m in events)} MIDI messages at {len(events)} times, {length / 1000:.1f} s; "
          f"Toccata from {TOC_START / 1000:.1f} s; first notes of the handed-over cards at "
          + ", ".join(f"ch {c}: {(TOC_START + t) / 1000:.2f} s" for c, t in first.items()))


if __name__ == "__main__":
    main(sys.argv[1] if len(sys.argv) > 1 else "suite_events.json")
