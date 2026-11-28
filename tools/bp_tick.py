#!/usr/bin/env python3
"""Absolute clock check of the backplane V203 (firmware/bp_test): host timestamps of the console's `tick` lines.

    python3 bp_tick.py [--clk] [--seconds 30] [--mcl ch32fun/minichlink/minichlink]

The firmware prints `tick k` when its SysTick has counted k * 144e6 cycles. A straight-line fit of the host arrival
times against k gives the core clock's error against the lab PC's clock (NTP-disciplined: far better than 10 ppm).
The console latency (the host polls the debug link) scatters single lines by a few ms; over 30 s the slope is good to
about 100 ppm. --clk switches the V203 to the crystal first (command clk); without it the HSI PLL is measured.
"""
import argparse, os, pty, select, subprocess, sys, time

HERE = os.path.dirname(os.path.abspath(__file__))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--clk", action="store_true", help="switch to the HSE first")
    ap.add_argument("--seconds", type=int, default=30)
    ap.add_argument("-v", action="store_true", help="print the arrival times")
    ap.add_argument("--mcl", default=os.path.join(HERE, "ch32fun", "minichlink", "minichlink"))
    a = ap.parse_args()
    master, slave = pty.openpty()
    proc = subprocess.Popen([a.mcl, "-T"], stdin=slave, stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
    os.close(slave)
    buf, pts = b"", []

    def pump(until, stop=None):
        nonlocal buf
        while time.time() < until:
            r, _, _ = select.select([proc.stdout], [], [], 0.01)
            if not r:
                continue
            chunk = os.read(proc.stdout.fileno(), 4096)
            if not chunk:
                return
            now = time.time()
            buf += chunk
            while b"\n" in buf:
                ln, buf = buf.split(b"\n", 1)
                s = ln.decode("utf-8", "replace").strip()
                if s.startswith("tick "):
                    pts.append((int(s.split()[1]), now))
                elif s and not s.startswith("tick"):
                    print(s, flush=True)
                if stop and stop in s:
                    return

    try:
        pump(time.time() + 3)
        if a.clk:
            os.write(master, b"clk\n")
            pump(time.time() + 5, "ok")
        os.write(master, f"tick {a.seconds}\n".encode())
        pump(time.time() + a.seconds + 5, "ok")
    finally:
        proc.terminate()
        try:
            proc.wait(2)
        except subprocess.TimeoutExpired:
            proc.kill()
    if len(pts) < 5:
        sys.exit(f"bp_tick: only {len(pts)} tick lines")
    if a.v:
        for k, t in pts:
            print(f"  {k:3d} {t - pts[0][1]:9.3f}")
    # Theil-Sen: the median of the pairwise slopes of points at least 10 ticks apart. A console line now and then
    # arrives up to 0.9 s late (the debug link stalls); a least-squares fit followed it, the median ignores it.
    n = len(pts)
    sl = sorted((t2 - t1) / (k2 - k1) for i, (k1, t1) in enumerate(pts) for k2, t2 in pts[i + 1:] if k2 - k1 >= 10)
    slope = sl[len(sl) // 2]
    off = sorted(t - slope * k for k, t in pts)[n // 2]
    res = [t - slope * k - off for k, t in pts]
    late = sum(abs(r) > 0.05 for r in res)
    print(f"ticks {n}, host seconds per tick {slope:.6f}: core clock {(1 / slope - 1) * 1e6:+.0f} ppm "
          f"({late} late lines; median |residual| {1e3 * sorted(map(abs, res))[n // 2]:.1f} ms)")


if __name__ == "__main__":
    main()
