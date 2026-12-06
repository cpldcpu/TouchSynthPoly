#!/usr/bin/env python3
"""Minimal Standard MIDI File reader (format 0/1): notes with absolute times in seconds, tempo map applied.

    notes, ccs = smf.read(path)
    notes: list of (t_on, t_off, note, velocity, track, channel), sorted by t_on
    ccs:   list of (t, controller, value, track, channel)
    python3 smf.py FILE   -> a summary (tracks, length, polyphony)
"""
import struct, sys


def _vlq(b, i):
    v = 0
    while True:
        c = b[i]; i += 1
        v = (v << 7) | (c & 0x7F)
        if not c & 0x80:
            return v, i


def read(path, beats=False):
    """beats=True: each note gets a 7th field, its start in quarter notes from the file's start."""
    b = open(path, "rb").read()
    assert b[:4] == b"MThd", "not a MIDI file"
    hl = struct.unpack(">I", b[4:8])[0]
    fmt, ntrk, div = struct.unpack(">HHH", b[8:14])
    assert not div & 0x8000, "SMPTE time division not supported"
    i = 8 + hl
    events, tempos = [], [(0, 500000)]                     # (tick, ...), tempo in us per quarter
    for trk in range(ntrk):
        assert b[i:i + 4] == b"MTrk"
        ln = struct.unpack(">I", b[i + 4:i + 8])[0]
        j, end, tick, rs = i + 8, i + 8 + ln, 0, 0
        while j < end:
            d, j = _vlq(b, j)
            tick += d
            st = b[j]
            if st & 0x80:
                j += 1
            else:
                st = rs                                    # running status
            if st == 0xFF:
                ty = b[j]; ln2, j = _vlq(b, j + 1)
                if ty == 0x51:
                    tempos.append((tick, int.from_bytes(b[j:j + 3], "big")))
                j += ln2
                continue
            if st in (0xF0, 0xF7):
                ln2, j = _vlq(b, j)
                j += ln2
                continue
            rs = st
            n = 1 if st & 0xF0 in (0xC0, 0xD0) else 2
            events.append((tick, trk, st, b[j:j + n]))
            j += n
        i = end
    tempos.sort()

    def sec(tick):
        t, last_tick, us = 0.0, 0, 500000
        for tk, tp in tempos:
            if tk >= tick:
                break
            t += (tk - last_tick) * us / div / 1e6
            last_tick, us = tk, tp
        return t + (tick - last_tick) * us / div / 1e6

    notes, ccs, open_ = [], [], {}
    for tick, trk, st, d in sorted(events, key=lambda e: e[0]):
        ty, ch = st & 0xF0, st & 0x0F
        t = sec(tick)
        if ty == 0x90 and d[1]:
            open_.setdefault((trk, ch, d[0]), []).append((t, d[1], tick))
        elif ty in (0x80, 0x90):
            q = open_.get((trk, ch, d[0]))
            if q:
                t0, v, q0 = q.pop(0)
                notes.append((t0, t, d[0], v, trk, ch) + ((q0 / div,) if beats else ()))
        elif ty == 0xB0:
            ccs.append((t, d[0], d[1], trk, ch))
    notes.sort()
    return notes, ccs


def polyphony(notes):
    ev = sorted([(n[0], 1) for n in notes] + [(n[1], -1) for n in notes], key=lambda e: (e[0], e[1]))
    cur = peak = 0
    for _, d in ev:
        cur += d
        peak = max(peak, cur)
    return peak


if __name__ == "__main__":
    notes, ccs = read(sys.argv[1])
    print(f"{len(notes)} notes, {notes[-1][1]:.1f} s, peak polyphony {polyphony(notes)}, "
          f"notes {min(n[2] for n in notes)}-{max(n[2] for n in notes)}")
    for trk in sorted({n[4] for n in notes}):
        tn = [n for n in notes if n[4] == trk]
        print(f"  track {trk}: {len(tn)} notes, channels {sorted({n[5] for n in tn})}, polyphony {polyphony(tn)}")
    print("controllers:", sorted({(c[1]) for c in ccs}))
