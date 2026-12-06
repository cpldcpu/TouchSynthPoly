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
  pad     [2026-12-06] paraphonic like chords, but following everything that sounds (overlapping chords, long
          pads; 20 ms grid): at most three pitches (new notes first, then the loudest; quieter than 30 % of the
          loudest: dropped), CC 11 from the summed level of all sounding notes (with the XM volume envelopes), a new
          onset re-attacks, a note ending only moves the card (oscillator offsets, root by legato NOTE_ON: CC 68)
  echo    a copy of another card's notes, bends and CC 11, `delay` s later, CC 11 x `gain`, at its own pan
Levels: within a card each instrument is scaled by its sample's loudness (rms of its loop / audible part) re the
card's loudest, times the instrument's "gain"; the card's "gain" sets the balance between cards (CC 11; on drum cards
a constant CC 11, the instruments' levels then go into the velocity through the inverse of the preset's vel_sens law).
Drums: "layer": true plays the instrument's hits as extra strikes with the others (a modal card rings two banks).
Chords: instruments listed first have priority (a group steals a card only from the same or a later instrument).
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


def preset_vel_sens():
    """{preset name: vel_sens 0...1} from tables.h (synth.c: level (32 + 224 (v/127)^2) / 256, blended by vel_sens)."""
    s = open(os.path.join(HERE, "..", "firmware", "voice", "tables.h"), encoding="utf-8").read()
    return {m.group(1): int(m.group(2)) / 255 for m in re.finditer(r"/\* (\S+) \*/.*?\.vel_sens = (\d+)", s)}


def velocity_for(level, vs):
    """The velocity at which a card with vel_sens vs plays at `level` (0...1 of full) - the inverse of synth.c's law;
    below its range: 1."""
    if vs <= 0:
        return 100
    x2 = ((level - 1) / vs + 1 - 32 / 256) * 256 / 224
    return int(max(1, min(127, round(127 * max(0.0, x2) ** 0.5))))


def sample_rms(s):
    """Loudness of a sample's data: rms over its loop (looped) or its audible part (one-shot), 0...1."""
    d = [b - 256 if b > 127 else b for b in s.data]
    if not d:
        return 0.0
    if s.loop_len > 2:
        d = d[s.loop_start:s.loop_start + s.loop_len]
    else:
        q = m2e.quiet_length(s, -30.0) or len(d)
        d = d[:q]
    return (sum(x * x for x in d) / len(d)) ** 0.5 / 128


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


def env_level(extra, i, t_since, tick_dt):
    """The XM volume envelope of instrument i, t_since s into the note (1.0 without one; no sustain / loop)."""
    e = (extra or {}).get("envelopes", {}).get(i)
    if not e:
        return 1.0
    pts, x = e[0]["points"], t_since / tick_dt
    for (x0, y0), (x1, y1) in zip(pts, pts[1:]):
        if x0 <= x <= x1:
            return (y0 + (y1 - y0) * (x - x0) / max(1, x1 - x0)) / 64
    return pts[-1][1] / 64


def vol_at(nt, t):
    v = nt.vol0
    for (tt, per, vol, pan) in nt.series:
        if tt > t:
            break
        v = vol
    return v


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


def arrange(cfg, base, start=None, end=None, solo=None):
    path = os.path.join(base, cfg["module"])
    if path.lower().endswith(".xm"):
        mod, extra, notes, ticks, stats = xm2mod.play_xm(path)
    else:
        mod = m2e.load_mod(path)
        notes, ticks, stats = m2e.play(mod)
        extra = {}
    tick_dt = 2.5 / ticks[0][5] if ticks and len(ticks[0]) > 5 else 0.02
    pn = preset_numbers()
    vsens = preset_vel_sens()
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
        # levels: each instrument by its sample's loudness (re the loudest of the card), x its own "gain", x the
        # card's "gain" (the balance between cards: tracker_calibrate)
        rms = {i: sample_rms(mod.samples[i - 1]) for i in inst}
        top = max(rms.values()) or 1.0
        g_card = c.get("gain", 1.0)
        fac = {i: rms[i] / top * inst[i].get("gain", 1.0) for i in inst}
        cand = sorted((nt for i in inst for nt in by_inst.get(i, []) if nt.vol0 > 0 or any(x[2] for x in nt.series)),
                      key=lambda nt: (nt.t_on, prio[nt.sample]))
        kept = skipped = 0
        if c["mode"] == "drums":
            hits, layers = [], []
            for nt in cand:
                d = inst[nt.sample]
                if d.get("layer"):                       # an extra strike with the others (modal: its own bank)
                    layers.append((nt.t_on + 0.002, nt))
                    continue
                if hits and abs(hits[-1][0] - nt.t_on) < 0.005:
                    if prio[nt.sample] >= prio[hits[-1][1].sample]:
                        skipped += 1
                        continue
                    hits.pop()
                    skipped += 1
                hits.append((nt.t_on, nt))
            vs = vsens.get(c["program"], 0.0) if isinstance(c["program"], str) else 0.0
            out.cc(-0.04, ch, 11, 127 * min(1.0, g_card))
            for k, (t, nt) in enumerate(sorted(hits + layers, key=lambda e: e[0])):
                d = inst[nt.sample]
                n = int(round(semis(nt.period0) + d.get("transpose", 0))) if d.get("note", "follow") == "follow" \
                    else int(d["note"])
                gate = d.get("gate", min(0.5, max(0.03, m2e.note_end_time(nt) - nt.t_on)))
                nxt = [h[0] for h in hits if h[0] > t + 0.003]
                if nxt and not d.get("layer"):
                    gate = min(gate, nxt[0] - t - 0.002)
                out.on(t, ch, n, velocity_for(min(1.0, nt.vol0 / 64 * fac[nt.sample]), vs))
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
                curves(out, ch, nt, n, nt.t_on, t1, tr, br, gain=fac[nt.sample] * g_card)
                out.on(nt.t_on, ch, n, 100)
                out.off(t1 - (0.003 if nxt is not None else 0.0), ch, n)
        elif c["mode"] == "chords":
            cards = [x - 1 for x in c.get("cards", [c["card"]])]
            busy = {x: -1.0 for x in cards}
            bprio = {x: 0 for x in cards}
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
                gp = min(prio[nt.sample] for nt in g)
                free = [x for x in cards if busy[x] <= t0]
                if free:
                    card = min(free, key=lambda x: busy[x])
                else:                                    # steal only from a group of the same or a later instrument
                    ok = [x for x in cards if bprio[x] >= gp]
                    if not ok:
                        skipped += 1
                        continue
                    card = min(ok, key=lambda x: busy[x])
                busy[card] = e
                bprio[card] = gp
                out.cc(t0 - 0.002, card, 103, 64 + offs[0])
                out.cc(t0 - 0.002, card, 104, 64 + offs[1])
                curves(out, card, lead_nt, ps[-1], t0, e, tr, c.get("bend_range", 2),
                       gain=fac[lead_nt.sample] * g_card)
                out.on(t0, card, root, 100)
                out.off(e, card, root)
                kept += 1
        elif c["mode"] == "pad":
            DT = 0.02
            ends = {id(nt): audible_end(nt) for nt in cand}
            live = [nt for nt in cand if ends[id(nt)] > nt.t_on + 0.005]
            skipped += len(cand) - len(live)
            if not live:
                report[c["card"]] = (c.get("name", c["mode"]), 0, skipped)
                continue
            out.cc(min(nt.t_on for nt in live) - 0.03, ch, 68, 127)
            t = min(nt.t_on for nt in live)
            t_stop = max(ends.values())
            held, cur_offs, last_v, last_tv = None, None, None, -1.0
            onsets = sorted({round(nt.t_on, 4) for nt in live})
            oi = 0
            while t < t_stop + DT:
                new_onset = False
                while oi < len(onsets) and onsets[oi] <= t + 1e-6:
                    if onsets[oi] > t - DT:
                        new_onset = True
                    oi += 1
                snd = []
                for nt in live:
                    if nt.t_on <= t + 1e-6 and t < ends[id(nt)]:
                        lv = vol_at(nt, t) * env_level(extra, nt.sample, t - nt.t_on, tick_dt) * fac[nt.sample]
                        if lv > 0:
                            snd.append((nt.t_on > t - DT - 1e-6, lv, nt))
                level = sum(x[1] ** 2 for x in snd) ** 0.5
                if snd:
                    lmax = max(x[1] for x in snd)
                    snd = [x for x in snd if x[1] >= 0.3 * lmax]
                    snd.sort(key=lambda x: (not x[0], -x[1]))
                    pitches = []
                    for _, _, nt in snd:
                        p = int(round(semis(nt.period0) + inst[nt.sample].get("transpose", 0)))
                        if p not in pitches:
                            pitches.append(p)
                        if len(pitches) == 3:
                            break
                    ps = sorted(pitches)
                    root = ps[0]
                    offs = [((p - root - 1) % 36) + 1 if p - root > 36 else p - root for p in ps[1:]]
                    while len(offs) < 2:
                        offs.append(offs[-1] if offs else 0)
                    if offs != cur_offs or root != held or new_onset:
                        if offs != cur_offs:
                            out.cc(t - 0.002, ch, 103, 64 + offs[0])
                            out.cc(t - 0.002, ch, 104, 64 + offs[1])
                            cur_offs = offs
                        if new_onset or root != held:
                            if held is not None and new_onset:
                                out.off(t - 0.001, ch, held)    # a new attack (not legato)
                            elif held is not None and root != held:
                                out.off(t + 0.004, ch, held)    # legato: after the new NOTE_ON (ignored then)
                            out.on(t, ch, root, 100)
                            if held is None or new_onset:
                                kept += 1
                            held = root
                elif held is not None:
                    out.off(t, ch, held)
                    held, cur_offs = None, None
                v = min(127, level * 2 * g_card)
                if last_v is None or (abs(v - last_v) >= 2 and t - last_tv >= 0.012) or (v == 0 and last_v != 0):
                    out.cc(t - 0.003, ch, 11, v)
                    last_v, last_tv = v, t
                t += DT
            if held is not None:
                out.off(t, ch, held)
            out.cc(t + 0.01, ch, 68, 0)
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
    ev = [(t - t_lo, o, ch, m) for (t, o, ch, m) in out.ev if t_lo - 0.01 <= t <= t_hi or t < 0]
    ev = [(max(t, -0.04) if t < 0 else t, o, ch, m) for (t, o, ch, m) in ev]
    if solo is not None:                                # one card alone (tracker_calibrate)
        ev = [e for e in ev if e[2] == solo - 1]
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
    ap.add_argument("--solo", type=int, help="only this card's notes (the others set up, silent)")
    a = ap.parse_args()
    cfg = json.load(open(a.arrangement))
    d, rep = arrange(cfg, os.path.dirname(os.path.abspath(a.arrangement)), a.start, a.end, a.solo)
    json.dump(d, open(a.out, "w"))
    for card in sorted(rep):
        name, kept, skipped = rep[card]
        print(f"card {card}: {name:14s} {kept:5d} notes / chords / copies, {skipped:4d} dropped")
    n_msg = sum(1 for _, m in d["events"] for b in m if b & 0x80)
    span = d["length_ms"] / 1000
    print(f"{a.out}: {len(d['events'])} event times, {n_msg} messages ({n_msg / max(span, 1):.0f} / s), {span:.1f} s")


if __name__ == "__main__":
    main()
