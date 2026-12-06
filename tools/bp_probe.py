#!/usr/bin/env python3
"""Find which slot nets the scope probes touch: toggle each net at 1 kHz (bp_test `toggle`) and read CH1 / CH2 Vpp."""
import os, pty, select, subprocess, sys, time
from scope import Scope

NETS = sys.argv[1:] or ["SYNC", "BCAST", "RETURN", "SWIO_1", "CLK", "LED_ACT"]
s = Scope()
s.write(":RUN")
for ch in (1, 2):
    s.write(f":CHAN{ch}:SCAL 1"); s.write(f":CHAN{ch}:OFFS -1.6")
s.write(":TRIG:SWE AUTO"); s.write(":TIM:MAIN:SCAL 0.001")
master, slave = pty.openpty()
p = subprocess.Popen(["ch32fun/minichlink/minichlink", "-T"], stdin=slave, stdout=subprocess.PIPE,
                     stderr=subprocess.STDOUT)
os.close(slave)


def drain(t):
    end, out = time.time() + t, b""
    while time.time() < end:
        r, _, _ = select.select([p.stdout], [], [], 0.05)
        if r:
            out += os.read(p.stdout.fileno(), 4096)
    return out.decode("utf-8", "replace")


def vpp(ch):
    v = float(s.query(f":MEAS:ITEM? VPP,CHAN{ch}"))
    return v if v < 1e30 else float("nan")


try:
    drain(3)
    base = (vpp(1), vpp(2))
    print(f"idle            CH1 {base[0]:.3f} V  CH2 {base[1]:.3f} V  (Vpp, scope probe settings x"
          f"{s.query(':CHAN1:PROB?')} / x{s.query(':CHAN2:PROB?')})")
    for n in NETS:
        os.write(master, f"toggle {n} 4000\n".encode())
        drain(2.0)
        a, b = vpp(1), vpp(2)
        r = drain(3.0)
        ok = "toggled" in r
        print(f"{n:<15} CH1 {a:.3f} V  CH2 {b:.3f} V  {'' if ok else '(no reply: ' + r.strip()[:60] + ')'}")
finally:
    p.terminate()
    try:
        p.wait(2)
    except subprocess.TimeoutExpired:
        p.kill()
