#!/usr/bin/env python3
"""Play a timed MIDI event file on the backplane's cards and record the line out (lab PC; bench_ctrl make BP=1,
UMC202HD). The file comes from tools/toccata_events.py: per channel k (card k+1, 'V' 8 with V_PARTS) a program and a
pan (CC 10), then [t_ms, [midi bytes]] events.

    python3 bp_play.py events.json [--out /tmp/play.wav] [--start 1.5] [--tail 4] [--port <CDC>]

Events at the same time go to the controller as one 'e' command (up to 20 messages each). Prints the timing error of
the sends, the level of the take and the bus counters afterwards.
"""
import argparse, json, os, subprocess, sys, time, wave
import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import buslib  # noqa: E402


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("events")
    ap.add_argument("--port", default="/dev/serial/by-id/usb-TouchSynth_TouchSynth_Poly_7CA5ABCDE6CBBE59-if02")
    ap.add_argument("--out", default="/tmp/play.wav")
    ap.add_argument("--start", type=float, default=1.5)
    ap.add_argument("--tail", type=float, default=4.0)
    a = ap.parse_args()
    d = json.load(open(a.events))
    b = buslib.Bench(a.port)
    st = b.status()
    print("cards", st["cards"])
    b.voices(8, 1)                                          # V_PARTS: channel k -> card k + 1
    for ch, (pg, pan) in enumerate(zip(d["programs"], d["pans"])):
        b.events(0xC0 | ch, pg)
        b.events(0xB0 | ch, 10, pan)
    time.sleep(0.5)
    if d.get("poly"):                                       # [2026-12-06] then one poly part over the eight cards
        b.voices(8, 0)                                      # (channel 1); each card keeps its program and pan
        b.events(0xC0, d["programs"][0])
        time.sleep(0.3)
    sec = int(a.start + d["length_ms"] / 1000 + a.tail + 1)
    rec = subprocess.Popen(["arecord", "-q", "-B", "2000000", "-F", "50000", "-D", "hw:U192k", "-f", "S32_LE", "-c", "2", "-r", "48000", "-d",
                            str(sec), a.out])
    while not os.path.exists(a.out) or os.path.getsize(a.out) < 44 + 8 * 4800:
        time.sleep(0.002)
    t0 = time.time() - 0.1 + a.start
    late = []
    for t_ms, msg in d["events"]:
        t = t_ms / 1000
        while time.time() - t0 < t - 0.002:
            time.sleep(0.001)
        while time.time() - t0 < t:
            pass
        late.append(time.time() - t0 - t)
        for i in range(0, len(msg), 60):                    # 20 messages per 'e'
            b.events(*msg[i:i + 60])
    rec.wait()
    st = b.status()
    states = []                                            # each card's patch after the piece (COUNTERS)
    for k in range(1, 9):
        b.s.write(b"W" + bytes([k]))
        b._plus()
        c = b.counters() or {}
        states.append(f"{k}:p{c.get('preset')}/s{c.get('slot')}")
    b.s.write(b"W\x01")
    b._plus()
    print("cards after the piece (preset / slot):", " ".join(states))
    for ch in range(8):
        b.events(0xB0 | ch, 10, 64)
    b.voices(1, 0)
    late = np.array(late) * 1000
    print(f"sends: {len(late)}, late by {np.median(late):.1f} ms median, {late.max():.1f} ms max")
    print("controller after:", {k: st[k] for k in ("cards", "tx_over", "fifo_late", "rx_crc", "rx_framing")})
    w = wave.open(a.out)
    x = np.frombuffer(w.readframes(w.getnframes()), dtype="<i4").reshape(-1, 2) / 2.0 ** 31
    r = np.sqrt(np.mean((x - x.mean(0)) ** 2, 0))
    db = lambda v: 20 * np.log10(max(v, 1e-9))
    print(f"{a.out}: {len(x) / 48000:.1f} s, rms {db(r[0]):.1f} / {db(r[1]):.1f} dBFS, peak "
          f"{db(np.abs(x).max()):.1f} dBFS, {int((np.abs(x) > 0.999).sum())} clipped samples")


if __name__ == "__main__":
    main()
