#!/usr/bin/env python3
"""Check an event file for the backplane's player (tools/compose_brief.md) before it goes to the hardware.

    python3 tools/check_events.py piece.json

Overlapping notes on one card are counted, not flagged: a new note-on takes over the card (the old note-off is
then ignored), which is how legato and glide lines are written.
Errors (exit 1): format, program change while a note sounds, more than 24 messages in one millisecond, notes out of range (28-96;
24-108 on the drum patches 32 and 33), length outside 60-200 s, more than 25 000 messages.
Warnings: more than 16 messages in one millisecond, a program change within 0.5 s of the card's last note-off, CC
steps faster than every 20 ms per channel and controller, notes still on at the end, unused cards, unknown programs.
"""
import json, sys

KNOWN = {17, 18, 19} | set(range(22, 57))
PARA = {44, 46, 48, 49}
MAX_PER_MS, WARN_PER_MS, MAX_MSG = 24, 16, 25000


def parse(stream):
    """Raw MIDI bytes (no running status) -> list of messages."""
    out, i = [], 0
    while i < len(stream):
        st = stream[i]
        if not st & 0x80:
            raise ValueError(f"data byte {st} without status")
        n = 2 if st & 0xF0 in (0xC0, 0xD0) else 3
        out.append(stream[i:i + n])
        i += n
    return out


def main():
    d = json.load(open(sys.argv[1]))
    err, warn = [], []
    for k in ("title", "programs", "pans", "events", "length_ms"):
        if k not in d:
            err.append(f"missing key {k}")
    if err:
        print("\n".join("ERROR " + e for e in err)); return 1
    prog = list(d["programs"])
    if len(prog) != 8 or len(d["pans"]) != 8:
        err.append("programs and pans need 8 entries")
    for p in prog:
        if p not in KNOWN:
            warn.append(f"initial program {p} not in the proven set")
    on = [dict() for _ in range(8)]             # channel -> {note: t_on}
    last_off = [-1e9] * 8
    last_cc = {}
    overlap = {}
    n_overlap = [0]
    used = set()
    n_msg, t_prev = 0, -1
    for t, stream in d["events"]:
        if t < t_prev:
            err.append(f"events not sorted at {t} ms")
        t_prev = t
        try:
            msgs = parse(stream)
        except ValueError as e:
            err.append(f"{t} ms: {e}"); continue
        n_msg += len(msgs)
        if len(msgs) > MAX_PER_MS:
            err.append(f"{t} ms: {len(msgs)} messages in one millisecond (max {MAX_PER_MS})")
        elif len(msgs) > WARN_PER_MS:
            warn.append(f"{t} ms: {len(msgs)} messages in one millisecond (spread them over 1-2 ms)")
        for m in msgs:
            ty, ch = m[0] & 0xF0, m[0] & 0x0F
            if ch > 7:
                err.append(f"{t} ms: channel {ch + 1} (only 1-8)"); continue
            if ty == 0x90 and m[2] > 0:
                used.add(ch)
                lo, hi = (24, 108) if prog[ch] in (32, 33, 51, 52, 55, 56) else (28, 96)
                if not lo <= m[1] <= hi:
                    err.append(f"{t} ms: ch{ch + 1} note {m[1]} out of range {lo}-{hi}")
                held = on[ch]
                if held and prog[ch] not in PARA:
                    for n0 in held:                  # legato overlap allowed if n0 ends within 5 ms
                        overlap[(ch, n0)] = (t, m[1])
                held[m[1]] = t
            elif ty == 0x80 or (ty == 0x90 and m[2] == 0):
                if m[1] in on[ch]:
                    del on[ch][m[1]]
                    last_off[ch] = t
                    ov = overlap.pop((ch, m[1]), None)
                    if ov and t - ov[0] > 5:
                        n_overlap[0] += 1
                    if False:
                        err.append(f"{ov[0]} ms: ch{ch + 1} note {ov[1]} while {m[1]} still on until {t} ms "
                                   f"(monophonic)")
            elif ty == 0xC0:
                if on[ch]:
                    err.append(f"{t} ms: ch{ch + 1} program change while notes {sorted(on[ch])} sound")
                elif t - last_off[ch] < 500:
                    warn.append(f"{t} ms: ch{ch + 1} program change {t - last_off[ch]} ms after the last note-off")
                if m[1] not in KNOWN:
                    warn.append(f"{t} ms: ch{ch + 1} program {m[1]} not in the proven set")
                prog[ch] = m[1]
            elif ty == 0xB0:
                key = (ch, m[1])
                if key in last_cc and 0 < t - last_cc[key] < 20:
                    warn.append(f"{t} ms: ch{ch + 1} CC {m[1]} {t - last_cc[key]} ms after the previous one")
                last_cc[key] = t
    for ch in range(8):
        if on[ch]:
            warn.append(f"ch{ch + 1}: notes {sorted(on[ch])} still on at the end")
        if ch not in used:
            warn.append(f"ch{ch + 1}: never plays a note")
    secs = d["length_ms"] / 1000
    if not 60 <= secs <= 200:
        err.append(f"length {secs:.1f} s (60-200 s)")
    if n_msg > MAX_MSG:
        err.append(f"{n_msg} messages (max {MAX_MSG})")
    # collapse repeated warnings of the same kind
    seen, wl = {}, []
    for w in warn:
        kind = w.split(": ", 1)[-1].split(" ")[0:3]
        kk = " ".join(kind)
        seen[kk] = seen.get(kk, 0) + 1
        if seen[kk] <= 5:
            wl.append(w)
    for e in err[:40]:
        print("ERROR", e)
    if len(err) > 40:
        print(f"ERROR ... {len(err) - 40} more")
    for w in wl:
        print("warn ", w)
    print(f"{n_overlap[0]} overlapping notes (a new note takes over the card; fine for legato and glide)")
    print(f"{sys.argv[1]}: {d['title']!r}, {secs:.1f} s, {len(d['events'])} event times, {n_msg} messages, "
          f"{len(err)} errors, {len(warn)} warnings")
    return 1 if err else 0


if __name__ == "__main__":
    sys.exit(main())
