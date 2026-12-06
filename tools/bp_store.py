#!/usr/bin/env python3
"""Store pieces in the backplane's SPI flash and play them from there, without the PC (lab PC; bench_ctrl make BP=1,
firmware/bench_ctrl/flashplay.h has the format and the commands).

    python3 bp_store.py write piece.json SLOT [--auto] [--loop] [--title T]   # a bp_play.py event file -> slot 0-14
    python3 bp_store.py list                                                 # the slots' headers
    python3 bp_store.py play SLOT | stop | status
    python3 bp_store.py erase SLOT
    python3 bp_store.py encode piece.json out.bin                            # the slot image only (no hardware)

`write` erases the slot (two 64 KB blocks), programs it page by page, reads it back and compares. --auto: the
controller plays the piece after power-up (the first slot with the flag); --loop: again and again.
"""
import argparse, json, os, struct, sys, time, zlib

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)

SLOTS, SLOT = 15, 0x20000
PF_POLY, PF_AUTO, PF_LOOP = 1, 2, 4
PORT = "/dev/serial/by-id/usb-TouchSynth_TouchSynth_Poly_7CA5ABCDE6CBBE59-if02"


def leb128(v):
    out = bytearray()
    while True:
        b = v & 0x7F
        v >>= 7
        out.append(b | (0x80 if v else 0))
        if not v:
            return bytes(out)


def encode(d, auto=False, loop=False, title=None):
    recs = bytearray()
    last = 0
    for t_ms, msg in sorted(d["events"], key=lambda e: e[0]):
        t = max(0, int(round(t_ms)))
        msg = bytes(msg)
        for i in range(0, len(msg), 255):                 # long groups: more records, delta 0
            recs += leb128(t - last) + bytes([len(msg[i:i + 255])]) + msg[i:i + 255]
            last = t
    if len(recs) > SLOT - 64:
        raise SystemExit(f"{len(recs)} bytes of records: more than a slot ({SLOT - 64})")
    flags = (PF_POLY if d.get("poly") else 0) | (PF_AUTO if auto else 0) | (PF_LOOP if loop else 0)
    progs = bytes(int(p) & 0x7F for p in d["programs"][:8]).ljust(8, b"\0")
    pans = bytes(int(p) & 0x7F for p in d.get("pans", [64] * 8)[:8]).ljust(8, b"\x40")
    name = (title or d.get("title", "")).encode("ascii", "replace")[:23].ljust(24, b"\0")
    hdr = b"TSP1" + struct.pack("<III", len(recs), int(d.get("length_ms", last)), zlib.crc32(recs)) + \
        bytes([flags]) + progs + pans + b"\0" * 7 + name
    assert len(hdr) == 64
    return hdr + bytes(recs)


class Flash:
    def __init__(self, port):
        import serial
        self.s = serial.Serial(port, 115200, timeout=3)
        self.s.reset_input_buffer()

    def plus(self, what):
        r = self.s.read(1)
        if r != b"+":
            raise SystemExit(f"{what}: got {r!r}")

    def line(self, *b):
        self.s.write(bytes(b))
        return self.s.readline().decode(errors="replace").strip()

    def erase64(self, a):
        self.s.write(b"F\x04" + struct.pack("<I", a))
        self.plus("erase")

    def prog(self, a, data):
        self.s.write(b"F\x02" + struct.pack("<I", a) + bytes([len(data) & 0xFF]) + data)
        self.plus("program")

    def read(self, a, n=256):
        self.s.write(b"F\x03" + struct.pack("<I", a) + bytes([n & 0xFF]))
        r = self.s.read(n)
        if len(r) != n:
            raise SystemExit(f"read at {a:#x}: {len(r)} of {n} bytes")
        return r


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("cmd", choices=["write", "list", "play", "stop", "status", "erase", "encode"])
    ap.add_argument("args", nargs="*")
    ap.add_argument("--auto", action="store_true")
    ap.add_argument("--loop", action="store_true")
    ap.add_argument("--title")
    ap.add_argument("--port", default=PORT)
    a = ap.parse_args()
    if a.cmd == "encode":
        img = encode(json.load(open(a.args[0])), a.auto, a.loop, a.title)
        open(a.args[1], "wb").write(img)
        print(f"{a.args[1]}: {len(img)} bytes")
        return
    f = Flash(a.port)
    if a.cmd == "write":
        img = encode(json.load(open(a.args[0])), a.auto, a.loop, a.title)
        s = int(a.args[1])
        assert 0 <= s < SLOTS
        base = s * SLOT
        t0 = time.time()
        f.erase64(base)
        f.erase64(base + 0x10000)
        t1 = time.time()
        img_p = img + b"\xff" * (-len(img) % 256)
        for o in range(0, len(img_p), 256):
            f.prog(base + o, img_p[o:o + 256])
        t2 = time.time()
        back = b"".join(f.read(base + o) for o in range(0, len(img_p), 256))
        t3 = time.time()
        bad = sum(x != y for x, y in zip(back, img_p))
        print(f"slot {s}: {len(img)} bytes, erase {t1 - t0:.2f} s, program {t2 - t1:.2f} s, read back {t3 - t2:.2f} s, "
              f"{bad} bytes differ")
        if bad:
            raise SystemExit(1)
    elif a.cmd == "erase":
        s = int(a.args[0])
        f.erase64(s * SLOT)
        f.erase64(s * SLOT + 0x10000)
        print(f"slot {s} erased")
    elif a.cmd == "list":
        print(f.line(ord("F"), 0))
        for s in range(SLOTS):
            h = f.read(s * SLOT, 64)
            if h[:4] != b"TSP1":
                continue
            ln, ms, crc = struct.unpack("<III", h[4:16])
            fl = h[16]
            name = h[40:64].split(b"\0")[0].decode(errors="replace")
            tags = ",".join(t for b, t in ((PF_POLY, "poly"), (PF_AUTO, "auto"), (PF_LOOP, "loop")) if fl & b)
            print(f"slot {s:2d}: {name!r} {ms / 1000:.1f} s, {ln} bytes, programs {list(h[17:25])} {tags}")
    elif a.cmd == "play":
        f.s.write(b"F\x05" + bytes([int(a.args[0])]))
        r = f.s.read(1)
        print("playing" if r == b"+" else f"no valid piece in slot {a.args[0]} ({r!r})")
    elif a.cmd == "stop":
        f.s.write(b"F\x05\xff")
        f.plus("stop")
        print("stopped")
    elif a.cmd == "status":
        print(f.line(ord("F"), 6))


if __name__ == "__main__":
    main()
