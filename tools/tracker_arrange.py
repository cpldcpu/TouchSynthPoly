#!/usr/bin/env python3
"""Tracker module (.xm / .mod) + an arrangement (JSON) -> an event file for bp_play.py (parts mode, one card each).

    python3 tracker_arrange.py arrangement.json [--out song.json] [--start S] [--end S] [--report]

[2026-12-06] The module is replayed by mod2events.play (xm2mod for .xm). The arrangement says, per card, which of the
module's instruments it plays and how (paths in it are relative to the JSON file):

  {"module": "../../../song.xm",
   "cards": [
     {"card": 1, "program": "kick_dac", "pan": 64, "mode": "drums",
      "instruments": {"8": {"note": "follow", "transpose": -30}, "29": {"note": 28, "gate": 0.3}}},
     {"card": 2, "program": "kit_dac", "mode": "drums",
      "instruments": {"17": {"note": 60, "gate": 0.12}, "20": {"note": 100, "gate": 0.03}}},
     {"card": 4, "program": "sqbass_dac", "mode": "mono", "bend_range": 24,
      "instruments": {"9": {"transpose": -24}, "14": {"transpose": -20}}},
     {"card": 5, "program": "chord_dac", "mode": "chords", "instruments": {"12": {"transpose": -20}}},
     {"card": 3, "program": "xmlead_dac", "mode": "echo", "source": 8, "delay": 0.369, "gain": 0.45, "pan": 24}]}

Modes:
  mono    one line: a note takes the card from the one sounding unless that one's instrument comes first in the list
          (priority; "steal": "newest": every new note takes it); a note ends where it stops sounding (cut,
          key-off, next note, or its volume slid to 0); the MIDI note is the written note + transpose (the sounding pitch of the sample: measure it, the
          module's relative note is often 0); the note's volume (slides, set volume) -> CC 11, its pitch movement
          (slides, portamento, vibrato, arpeggio) -> pitch bend within the card's bend_range (CC 108, default 2,
          up to 24 semitones); velocity 100 (the level is in CC 11)
  drums   every hit -> a fixed note ("note": n; on kit_dac the note sets the noise filter) or the written note
          ("follow" + transpose); gate in s (default: the sample's audible length, at most 0.5 s); velocity from the
          volume; of hits within 5 ms the instrument listed first wins
  chords  paraphonic (chord_dac and similar, three oscillators): the notes of the listed instruments that start
          together form a chord; notes under 60 % of the group's loudest volume are dropped (stereo doubles), the
          pitches deduplicated, at most three kept (lowest, highest and the one nearest the middle); the root is the
          NOTE_ON, the two others go as oscillator offsets (CC 103 / 104 = 64 + semitones above the root, folded into
          36) just before it; with "cards": [a, b] successive chords alternate between free cards (release tails ring)
  echo    a copy of another card's notes, bends and CC 11, `delay` s later, CC 11 x `gain`, at its own pan
At the end every card gets program 0 (a later program change re-selects the patch: the oscillator offsets reset) and
CC 11 127, bend 0, bend range 2.
"""
import argparse, json, os, re, sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import mod2events as m2e  # noqa: E402
import xm2mod  # noqa: E402


def preset_numbers():
    s = open(os.path.join(HERE, "..", "firmware", "voice", "tables.h"), encoding="utf-8").read()
    names = re.search(r"#define PRESET_NAMES (.*)", s).group(1)
    return {n: i for i, n in enumerate(re.findall(r'"([^"]+)"', names))}


def audible_end(nt):
    """Where the note stops sounding: its end (cut, key-off, next note; a one-shot's audible length), or earlier where
    its volume reaches 0 and stays there (a volume slide to silence: a looped sound is not keyed off in many modules)."""
    e = nt.t_end if nt.t_end is not None else m2e.note_end_time(nt)
    if not nt.looped:
        e = min(e, m2e.note_end_time(nt))
    if nt.series and nt.series[-1][2] == 0:
        k = len(nt.series) - 1
        while k > 0 and nt.series[k - 1][2] == 0:
            k -= 1
        e = min(e, nt.series[k][0] + 0.01)
    return e


def semis(period):
    return m2e.period_to_semis(period, 60)


class Out:
    def __init__(self):
        self.ev = []                                   # (t, order, ch, [bytes]); order 0 prog, 1 cc, 2 off, 3 on

    def cc(self, t, ch, num, v):
        self.ev.append((t, 1, ch, [0xB0 | ch, num, int(max(0, min(127, round(v))))]))

    def bend(self, t, ch, v):                           # v -1...1
        b = int(max(0, min(16383, round(8192 + v * 8191))))
        self.ev.append((t, 1, ch, [0xE0 | ch, b & 127, b >> 7]))

    def on(self, t, ch, n, v):
        self.ev.append((t, 3, ch, [0x90 | ch, max(0, min(127, n)), int(max(1, min(127, round(v))))]))

    def off(self, t, ch, n):
        self.ev.append((t, 2, ch, [0x80 | ch, max(0, min(127, n)), 0]))


def curves(out, ch, nt, n_midi, t0, t1, tr, bend_range, expression=True, gain=1.0):
    """CC 11 from the note's volume, pitch bend from its pitch, over [t0, t1)."""
    last_v, last_b, last_tv, last_tb = None, 0.0, -1.0, -1.0
    for (t, per, vol, pan) in nt.series:
        if t >= t1:
            break
        t = max(t, t0)
        if expression:
            v = min(127, vol * 2 * gain)
            if last_v is None or (abs(v - last_v) >= 2 and t - last_tv >= 0.012) or (v == 0 and last_v != 0):
                out.cc(t if last_v is not None else t0 - 0.001, ch, 11, v)
                last_v, last_tv = v, t
        b = (semis(per) + tr - n_midi) / bend_range
        b = max(-1.0, min(1.0, b))
        if abs(b - last_b) * bend_range >= 0.04 and t - last_tb >= 0.010:
            out.bend(t, ch, b)
            last_b, last_tb = b, t
    if last_b != 0.0:
        out.bend(t1 - 0.001, ch, 0.0)
    return last_v


def arrange(cfg, base, start=None, end=None):
    path = os.path.join(base, cfg["module"])
    if path.lower().endswith(".xm"):
        mod, extra, notes, ticks, stats = xm2mod.play_xm(path)
    else:
        mod = m2e.load_mod(path)
        notes, ticks, stats = m2e.play(mod)
    pn = preset_numbers()
    out = Out()
    report = {}
    by_inst = {}
    for nt in notes:
        by_inst.setdefault(nt.sample, []).append(nt)
    for c in cfg["cards"]:
        if c["mode"] == "echo":
            continue
        ch = c["card"] - 1
        br = c.get("bend_range", 2)
        inst = {int(k): v for k, v in c["instruments"].items()}
        prio = {i: k for k, i in enumerate(inst)}
        cand = sorted((nt for i in inst for nt in by_inst.get(i, []) if nt.vol0 > 0 or any(x[2] for x in nt.series)),
                      key=lambda nt: (nt.t_on, prio[nt.sample]))
        kept = skipped = 0
        if c["mode"] == "drums":
            hits = []
            for nt in cand:
                d = inst[nt.sample]
                if hits and abs(hits[-1][0] - nt.t_on) < 0.005:
                    if prio[nt.sample] >= prio[hits[-1][1].sample]:
                        skipped += 1
                        continue
                    hits.pop()
                    skipped += 1
                hits.append((nt.t_on, nt))
            for k, (t, nt) in enumerate(hits):
                d = inst[nt.sample]
                n = int(round(semis(nt.period0) + d.get("transpose", 0))) if d.get("note", "follow") == "follow" \
                    else int(d["note"])
                gate = d.get("gate", min(0.5, max(0.03, m2e.note_end_time(nt) - nt.t_on)))
                if k + 1 < len(hits):
                    gate = min(gate, hits[k + 1][0] - t - 0.002)
                out.on(t, ch, n, max(8, nt.vol0 * 2))
                out.off(t + max(0.01, gate), ch, n)
                kept += 1
        elif c["mode"] == "mono":
            cur = None                                   # (note, end, midi)
            newest = c.get("steal") == "newest"          # every new note takes the card (one melodic line)
            if newest:
                prio = {i: 0 for i in inst}
            for k, nt in enumerate(cand):
                e = audible_end(nt)
                if e <= nt.t_on + 0.005:
                    skipped += 1
                    continue
                if cur and cur[1] > nt.t_on + 0.002 and prio[cur[0].sample] < prio[nt.sample]:
                    skipped += 1
                    continue
                tr = inst[nt.sample].get("transpose", 0)
                n = int(round(semis(nt.period0) + tr))
                cur = (nt, e, n, tr)
                kept += 1
                # the end: its own, or the next accepted note of this card
                nxt = next((m.t_on for m in cand[k + 1:] if m.t_on > nt.t_on + 0.002 and
                            (m.t_on < e) and prio[m.sample] <= prio[nt.sample]), None)
                t1 = min(e, nxt) if nxt is not None else e
                curves(out, ch, nt, n, nt.t_on, t1, tr, br)
                out.on(nt.t_on, ch, n, 100)
                out.off(t1 - (0.003 if nxt is not None else 0.0), ch, n)
        elif c["mode"] == "chords":
            cards = [x - 1 for x in c.get("cards", [c["card"]])]
            busy = {x: -1.0 for x in cards}
            groups, g = [], []
            for nt in cand:
                if g and nt.t_on - g[0].t_on > 0.005:
                    groups.append(g)
                    g = []
                g.append(nt)
            if g:
                groups.append(g)
            peak = lambda nt: max([nt.vol0] + [x[2] for x in nt.series])
            for g in groups:
                vmax = max(peak(nt) for nt in g)
                g = [nt for nt in g if peak(nt) >= 0.6 * vmax]
                if not g or vmax == 0:
                    continue
                pitches = {}
                for nt in g:
                    tr = inst[nt.sample].get("transpose", 0)
                    p = int(round(semis(nt.period0) + tr))
                    if p not in pitches or peak(nt) > peak(pitches[p][0]):
                        pitches[p] = (nt, tr)
                ps = sorted(pitches)
                if len(ps) > 3:
                    mid = min(ps[1:-1], key=lambda p: abs(p - (ps[0] + ps[-1]) / 2))
                    skipped += len(ps) - 3
                    ps = [ps[0], mid, ps[-1]]
                root = ps[0]
                offs = [((p - root - 1) % 36) + 1 if p - root > 36 else p - root for p in ps[1:]]
                while len(offs) < 2:
                    offs.append(offs[-1] if offs else 0)
                lead_nt, tr = pitches[ps[-1]]
                t0 = g[0].t_on
                e = max(audible_end(nt) for nt in g)
                free = [x for x in cards if busy[x] <= t0]
                card = min(free, key=lambda x: busy[x]) if free else min(cards, key=lambda x: busy[x])
                busy[card] = e
                out.cc(t0 - 0.002, card, 103, 64 + offs[0])
                out.cc(t0 - 0.002, card, 104, 64 + offs[1])
                curves(out, card, lead_nt, ps[-1], t0, e, tr, c.get("bend_range", 2))
                out.on(t0, card, root, 100)
                out.off(e, card, root)
                kept += 1
        report[c["card"]] = (c.get("name", c["mode"]), kept, skipped)
    # echoes: copies of a card's notes, bends and CC 11
    for c in cfg["cards"]:
        if c["mode"] != "echo":
            continue
        src, ch, dly, gain = c["source"] - 1, c["card"] - 1, c["delay"], c.get("gain", 0.4)
        copies = []
        for (t, o, sch, m) in out.ev:
            if sch != src:
                continue
            m2 = list(m)
            m2[0] = (m[0] & 0xF0) | ch
            if m[0] & 0xF0 == 0xB0:
                if m[1] != 11:
                    continue
                m2[2] = int(round(m[2] * gain))
            copies.append((t + dly, o, ch, m2))
        out.ev += copies
        report[c["card"]] = ("echo of %d" % c["source"], len(copies), 0)
    # excerpt, setup and the end
    t_lo = start if start is not None else 0.0
    t_hi = end if end is not None else max(t for t, *_ in out.ev)
    ev = [(t - t_lo, o, ch, m) for (t, o, ch, m) in out.ev if t_lo - 0.01 <= t <= t_hi]
    held = {}
    for (t, o, ch, m) in sorted(ev, key=lambda e: (e[0], e[1])):    # notes cut by the excerpt's end: off
        if m[0] & 0xF0 == 0x90:
            held[(ch, m[1])] = True
        elif m[0] & 0xF0 == 0x80:
            held.pop((ch, m[1]), None)
    T = t_hi - t_lo
    for (ch, n) in held:
        ev.append((T, 2, ch, [0x80 | ch, n, 0]))
    for c in cfg["cards"]:
        ch = c["card"] - 1
        ev.append((-0.05, 1, ch, [0xB0 | ch, 108, c.get("bend_range", 2)]))
        ev.append((-0.05, 1, ch, [0xB0 | ch, 11, 127]))
        ev.append((T + 0.2, 0, ch, [0xC0 | ch, 0]))
        ev.append((T + 0.21, 1, ch, [0xB0 | ch, 11, 127]))
        ev.append((T + 0.21, 1, ch, [0xB0 | ch, 108, 2]))
        ev.append((T + 0.21, 1, ch, [0xE0 | ch, 0, 64]))
    shift = 0.1
    by_ms = {}
    for (t, o, ch, m) in sorted(ev, key=lambda e: (e[0], e[1])):
        by_ms.setdefault(int(round((t + shift) * 1000)), []).append((o, m))
    events = [[ms, sum((m for _, m in sorted(by_ms[ms], key=lambda e: e[0])), [])] for ms in sorted(by_ms)]
    programs, pans = [0] * 8, [64] * 8
    for c in cfg["cards"]:
        p = c["program"]
        programs[c["card"] - 1] = pn[p] if isinstance(p, str) else int(p)
        pans[c["card"] - 1] = c.get("pan", 64)
    d = dict(title=cfg.get("title", mod.title), poly=False, programs=programs, pans=pans, events=events,
             length_ms=events[-1][0])
    return d, report


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("arrangement")
    ap.add_argument("--out", default="arranged.json")
    ap.add_argument("--start", type=float)
    ap.add_argument("--end", type=float)
    a = ap.parse_args()
    cfg = json.load(open(a.arrangement))
    d, rep = arrange(cfg, os.path.dirname(os.path.abspath(a.arrangement)), a.start, a.end)
    json.dump(d, open(a.out, "w"))
    for card in sorted(rep):
        name, kept, skipped = rep[card]
        print(f"card {card}: {name:14s} {kept:5d} notes / chords / copies, {skipped:4d} dropped")
    n_msg = sum(1 for _, m in d["events"] for b in m if b & 0x80)
    span = d["length_ms"] / 1000
    print(f"{a.out}: {len(d['events'])} event times, {n_msg} messages ({n_msg / max(span, 1):.0f} / s), {span:.1f} s")


if __name__ == "__main__":
    main()
