#!/usr/bin/env python3
"""NRST through the 74HC595 (lab PC): CH1 on slot <k> pin 12. Walks a single 1 (and a single 0) through the 8 bits
(bp_test `sr <hex> 1`) and reads CH1's mean, with the outputs off (OE_N high) as reference.

    python3 bp_nrst.py [slot]
"""
import os, pty, select, subprocess, sys, time
from scope import Scope

slot = int(sys.argv[1]) if len(sys.argv) > 1 else 1
s = Scope()
s.write(":RUN"); s.write(":TRIG:SWE AUTO")
s.write(":CHAN1:DISP ON"); s.write(":CHAN1:PROB 1"); s.write(":CHAN1:COUP DC")
s.write(":CHAN1:SCAL 1"); s.write(":CHAN1:OFFS -1.6"); s.write(":TIM:MAIN:SCAL 0.001")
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


def level(cmd):
    os.write(master, (cmd + "\n").encode())
    r = drain(1.8)
    v = float(s.query(":MEAS:ITEM? VAVG,CHAN1"))
    return v, "ok" in r


try:
    drain(3)
    v, ok = level("sr 0 0")
    print(f"outputs off (OE_N high)      CH1 {v:6.3f} V")
    hits = []
    for b in range(8):
        v, ok = level(f"sr {1 << b:#04x} 1")
        hits.append(v > 1.6)
        print(f"sr {1 << b:#04x} (Q{'ABCDEFGH'[b]} high)        CH1 {v:6.3f} V{'  <-' if v > 1.6 else ''}")
    for b in range(8):
        v, ok = level(f"sr {0xFF ^ (1 << b):#04x} 1")
        print(f"sr {0xFF ^ (1 << b):#04x} (Q{'ABCDEFGH'[b]} low, rest high) CH1 {v:6.3f} V{'  <-' if v < 1.6 else ''}")
    v, ok = level("sr 0 0")
    print(f"outputs off again            CH1 {v:6.3f} V")
    q = [i for i, h in enumerate(hits) if h]
    print(f"slot {slot} NRST follows: {', '.join('Q' + 'ABCDEFGH'[i] for i in q) or 'nothing'}")
finally:
    p.terminate()
    try:
        p.wait(2)
    except subprocess.TimeoutExpired:
        p.kill()
