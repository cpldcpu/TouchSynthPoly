#!/usr/bin/env python3
"""FastTracker 2 module (.xm) -> the Mod structure of mod2events.py, so its replayer, analysis and allocation apply.

    python -I xm2mod.py info song.xm            header, instruments (envelopes, sample), notes per instrument

[2026-12-06] Plain struct parser (bounds-checked, nothing in the file is executed), pure Python. What it maps:
  * one sample per instrument (the first; the module's note-to-sample map is reported if it uses more), delta-decoded
    8 / 16-bit data as signed 8-bit bytes (as MOD data), its volume, loop (ping-pong counts as forward), panning;
  * notes -> ProTracker periods: XM note n of sample (relative note r, finetune f / 128 semitone) sounds at
    C-2 (period 428, mod2events' reference) x 2^((n - 49 + r + f / 128) / 12), Amiga frequency mode only (the slides
    then work in the same period units as in MOD; linear-frequency modules are refused for now);
  * key-off (note 97) -> period -1 (play() ends the note there; the card's own envelope releases it);
  * effect memory: XM effects with a zero parameter that repeat the last one (1xx 2xx Axy E1x E2x EAx EBx, also
    3xx 4xy as in MOD) get their parameter filled in per channel, walking the order list in playing order (each
    played pattern instance gets its own copy, so a pattern played in two contexts is resolved in each);
  * volume column: 10-50 set volume -> Cxx, 60-6F / 70-7F volume slide -> Axy, C0-CF panning -> 8xx, when the effect
    column of the cell is free (else dropped and counted);
  * instrument panning: a note with an instrument sets the channel's pan to the sample's (FT2), as 8xx;
  * the instrument volume envelope and fade-out are reported (info), not replayed: the card's envelope stands in.
Returns (mod, extra) with extra = dict(tune (per sample: relative note + finetune, semitones: the written note is
the sounding one, so MIDI note = period_to_semis(period, 60) - tune), pans, speed, tempo, envelopes, warnings, dropped).
"""
import struct, sys
from collections import Counter

HERE = __file__.rsplit("/", 1)[0] if "/" in __file__ else "."
sys.path.insert(0, HERE.replace("\\", "/"))
import mod2events as m2e  # noqa: E402


class XmError(Exception):
    pass


def _u16(b, o):
    return struct.unpack_from("<H", b, o)[0]


def _u32(b, o):
    return struct.unpack_from("<I", b, o)[0]


def parse_xm(data):
    if len(data) < 80 or data[:17] != b"Extended Module: ":
        raise XmError("not an XM file")
    title = data[17:37].split(b"\0")[0].decode("latin-1").strip()
    hs = _u32(data, 60)
    songlen, restart, nch, npat, ninst, flags, speed, tempo = struct.unpack_from("<8H", data, 64)
    if not (1 <= nch <= 64 and npat <= 256 and ninst <= 128 and songlen <= 256):
        raise XmError("header out of range")
    if flags & 1:
        raise XmError("linear frequency table: not supported yet (Amiga only)")
    orders = list(data[80:80 + songlen])
    o = 60 + hs
    patterns = []
    for p in range(npat):
        hl = _u32(data, o)
        rows, ps = _u16(data, o + 5), _u16(data, o + 7)
        d = data[o + hl:o + hl + ps]
        if len(d) < ps or not 1 <= rows <= 256:
            raise XmError("pattern %d truncated or bad row count" % p)
        o += hl + ps
        cells = [[(0, 0, 0, 0, 0)] * nch for _ in range(rows)]
        i = 0
        if ps:
            for r in range(rows):
                row = []
                for c in range(nch):
                    if i >= len(d):
                        raise XmError("pattern %d: packed data short" % p)
                    x = d[i]
                    if x & 0x80:
                        i += 1
                        v = [0] * 5
                        for k in range(5):
                            if x & (1 << k):
                                v[k] = d[i]
                                i += 1
                    else:
                        v = list(d[i:i + 5])
                        i += 5
                    row.append(tuple(v))
                cells[r] = row
        patterns.append(cells)
    insts = []
    for n in range(ninst):
        isz = _u32(data, o)
        name = data[o + 4:o + 26].split(b"\0")[0].decode("latin-1").strip()
        ns = _u16(data, o + 27)
        so = o + isz
        info = dict(name=name, samples=[], env=None, fade=0, nmap=None)
        if ns:
            shs = _u32(data, o + 29)
            info["nmap"] = list(data[o + 33:o + 33 + 96])
            env_pts = [(_u16(data, o + 129 + 4 * k), _u16(data, o + 131 + 4 * k)) for k in range(12)]
            nvp, vsus, vls, vle = data[o + 225], data[o + 227], data[o + 228], data[o + 229]
            vtype = data[o + 233]
            info["fade"] = _u16(data, o + 239)
            if vtype & 1:
                info["env"] = dict(points=env_pts[:nvp], sustain=vsus if vtype & 2 else None,
                                   loop=(vls, vle) if vtype & 4 else None)
            hdrs = []
            for k in range(ns):
                h = data[so:so + 40]
                ln, ls, ll = struct.unpack_from("<3I", h, 0)
                vol, fine, typ, pan, rel = h[12], struct.unpack_from("b", h, 13)[0], h[14], h[15], \
                    struct.unpack_from("b", h, 16)[0]
                hdrs.append(dict(len=ln, ls=ls, ll=ll, vol=min(vol, 64), fine=fine, typ=typ, pan=pan, rel=rel,
                                 name=h[18:40].split(b"\0")[0].decode("latin-1").strip()))
                so += shs
            for h in hdrs:
                raw = data[so:so + h["len"]]
                so += h["len"]
                if h["typ"] & 16:                             # 16-bit delta -> 8-bit
                    vals, acc = [], 0
                    for k in range(0, len(raw) - 1, 2):
                        acc = (acc + struct.unpack_from("<h", raw, k)[0]) & 0xFFFF
                        vals.append(((acc - 65536 if acc > 32767 else acc) >> 8) & 255)
                    h["data"] = bytes(vals)
                    h["ls"] //= 2
                    h["ll"] //= 2
                else:
                    vals, acc = bytearray(len(raw)), 0
                    for k, v in enumerate(raw):
                        acc = (acc + v) & 255
                        vals[k] = acc
                    h["data"] = bytes(vals)
                if h["typ"] & 3 == 0:
                    h["ll"] = 0
                info["samples"].append(h)
        insts.append(info)
        o = so
    return dict(title=title, nch=nch, orders=orders, restart=restart, patterns=patterns, insts=insts, speed=speed,
                tempo=tempo)


MEMO = {0x1, 0x2, 0xA}                                    # XM: a zero parameter repeats the last one
MEMO_E = {0x1, 0x2, 0xA, 0xB}


def to_mod(x):
    nch, insts = x["nch"], x["insts"]
    used = sorted({c[1] for p in x["patterns"] for r in p for c in r if c[1]})
    nsmp = max([0] + used)
    warnings, dropped = [], Counter()
    samples = []
    for i in range(nsmp):
        info = insts[i] if i < len(insts) else dict(name="", samples=[])
        if info["samples"]:
            if len(set(info["nmap"] or [0])) > 1:
                warnings.append("instrument %d maps notes to %d samples: the first is used"
                                % (i + 1, len(set(info["nmap"]))))
            h = info["samples"][0]
            samples.append(m2e.Sample(info["name"] or h["name"], len(h["data"]), 0, h["vol"], h["ls"], h["ll"],
                                      h["data"]))
        else:
            samples.append(m2e.Sample(info["name"], 0, 0, 0, 0, 0, b""))
    # walk the order list in playing order: one resolved copy of the pattern per order position
    last_inst = [0] * nch
    mem = [dict() for _ in range(nch)]
    pats, orders = [], []
    for pos, pn in enumerate(x["orders"]):
        if pn >= len(x["patterns"]):
            break
        out = []
        for row in x["patterns"][pn]:
            cells = []
            for c, (note, ins, vol, fx, prm) in enumerate(row):
                if ins:
                    last_inst[c] = ins
                # effect memory
                if fx in MEMO:
                    if prm:
                        mem[c][fx] = prm
                    else:
                        prm = mem[c].get(fx, 0)
                elif fx == 0xE and (prm >> 4) in MEMO_E:
                    sub = prm >> 4
                    if prm & 15:
                        mem[c]["E%X" % sub] = prm & 15
                    else:
                        prm = (sub << 4) | mem[c].get("E%X" % sub, 0)
                per = 0
                inst = last_inst[c]
                if note == 97:
                    per = -1
                elif 1 <= note <= 96 and inst and inst <= len(insts) and insts[inst - 1]["samples"]:
                    h = insts[inst - 1]["samples"][0]
                    semis = note - 49 + h["rel"] + h["fine"] / 128.0
                    per = m2e.C2_PERIOD * 2.0 ** (-semis / 12.0)
                # volume column
                if vol:
                    vfx = None
                    if 0x10 <= vol <= 0x50:
                        vfx = (0xC, vol - 0x10)
                    elif 0x60 <= vol <= 0x6F:
                        vfx = (0xA, vol & 15)
                    elif 0x70 <= vol <= 0x7F:
                        vfx = (0xA, (vol & 15) << 4)
                    elif 0xC0 <= vol <= 0xCF:
                        vfx = (0x8, (vol & 15) * 17)
                    else:
                        dropped["vol %X" % (vol >> 4)] += 1
                    if vfx:
                        if fx == 0 and prm == 0 or fx == 8 and vfx[0] == 8:
                            fx, prm = vfx
                        else:
                            dropped["vol column under effect %X" % fx] += 1
                if ins and per > 0 and fx == 0 and prm == 0:  # FT2: the instrument's pan with the note (if the
                    fx, prm = 8, insts[inst - 1]["samples"][0]["pan"]   # cell has no effect or volume column left)
                if fx not in (0x0, 0x1, 0x2, 0x3, 0x4, 0x5, 0x6, 0x7, 0x8, 0x9, 0xA, 0xB, 0xC, 0xD, 0xE, 0xF):
                    dropped["effect %X" % fx] += 1
                    fx, prm = 0, 0
                cells.append((per, ins, fx, prm))
            out.append(cells)
        pats.append(out)
        orders.append(pos)
    mod = m2e.Mod(x["title"], "XM", nch, len(orders), 0, orders, pats, samples, warnings)
    envs = {i + 1: (insts[i]["env"], insts[i]["fade"]) for i in range(len(insts)) if insts[i].get("env")}
    tune = {i + 1: insts[i]["samples"][0]["rel"] + insts[i]["samples"][0]["fine"] / 128.0
            for i in range(min(nsmp, len(insts))) if insts[i]["samples"]}
    return mod, dict(tune=tune, pans=[128] * nch, speed=x["speed"], tempo=x["tempo"], envelopes=envs, warnings=warnings,
                     dropped=dropped)


def load_xm(path):
    with open(path, "rb") as f:
        mod, extra = to_mod(parse_xm(f.read(64 * 1024 * 1024)))
    m2e.PMIN, m2e.PMAX = 1, 1 << 20                    # XM notes go below MOD's 12-bit period field
    return mod, extra


def play_xm(path, **kw):
    mod, extra = load_xm(path)
    notes, ticks, stats = m2e.play(mod, pans=extra["pans"], speed0=extra["speed"], tempo0=extra["tempo"], **kw)
    return mod, extra, notes, ticks, stats


def main():
    if len(sys.argv) < 3 or sys.argv[1] != "info":
        print(__doc__)
        return
    mod, extra, notes, ticks, stats = play_xm(sys.argv[2])
    print(f"'{mod.title}': {mod.channels} channels, {mod.song_length} positions, "
          f"{ticks[-1][0] if ticks else 0:.1f} s, stop: {stats['stop']}")
    for w in extra["warnings"]:
        print("warning:", w)
    if extra["dropped"]:
        print("dropped:", dict(extra["dropped"]))
    cnt = Counter(nt.sample for nt in notes)
    for i, s in enumerate(mod.samples, 1):
        if not cnt[i]:
            continue
        env = extra["envelopes"].get(i)
        es = ""
        if env:
            e, fade = env
            es = f" env {e['points']} sus {e['sustain']} fade {fade}"
        print(f"{i:2d} {s.name[:20]:20s} {cnt[i]:5d} notes, {s.length:6d} B, vol {s.volume}, "
              f"loop {s.loop_start}+{s.loop_len}{es}")


if __name__ == "__main__":
    main()
