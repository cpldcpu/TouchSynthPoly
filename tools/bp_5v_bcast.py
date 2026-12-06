#!/usr/bin/env python3
"""Backplane on the bench (lab PC): CH1 on +5V (a slot's pin 1), CH2 on BCAST (slot pin 10).

    python3 bp_5v_bcast.py

1. +5V: DC level (VAVG, 1 V/div), then ripple and noise (AC, 20 mV/div, 1 ms/div and 1 us/div).
2. BCAST: the firmware's `bcast` (0x55 at 1 Mbaud on USART3) through its own console session; levels, bit time,
   edges; screenshots /tmp/bp_5v.png and /tmp/bp_bcast.png (BMP data, as the scope sends it).
"""
import os, pty, select, subprocess, time
from scope import Scope

s = Scope()


def m(ch, items):
    out = []
    for it in items:
        try:
            v = float(s.query(f":MEAS:ITEM? {it},CHAN{ch}"))
            out.append(f"{it} {v:.5g}" if v < 1e30 else f"{it} -")
        except Exception:
            out.append(f"{it} ?")
    return ", ".join(out)


s.write(":RUN"); s.write(":TRIG:SWE AUTO"); s.write(":TRIG:MODE EDGE")
for ch in (1, 2):
    s.write(f":CHAN{ch}:DISP ON"); s.write(f":CHAN{ch}:PROB 1")
# 1. +5V
s.write(":CHAN1:COUP DC"); s.write(":CHAN1:SCAL 1"); s.write(":CHAN1:OFFS -5"); s.write(":TIM:MAIN:SCAL 0.001")
s.write(":TRIG:EDGE:SOUR CHAN1"); s.write(":TRIG:EDGE:LEV 5")
time.sleep(2.5)
print("+5V DC  :", m(1, ["VAVG", "VMAX", "VMIN"]))
s.write(":CHAN1:COUP AC"); s.write(":CHAN1:OFFS 0"); s.write(":CHAN1:SCAL 0.02"); s.write(":TRIG:EDGE:LEV 0")
for tb in (0.001, 1e-6):
    s.write(f":TIM:MAIN:SCAL {tb}")
    time.sleep(2.5)
    print(f"+5V AC  @{tb:g} s/div:", m(1, ["VPP", "VRMS"]))
open("/tmp/bp_5v.png", "wb").write(s.block(":DISP:DATA? PNG"))
s.write(":CHAN1:COUP DC"); s.write(":CHAN1:SCAL 1"); s.write(":CHAN1:OFFS -5")

# 2. BCAST
s.write(":CHAN2:COUP DC"); s.write(":CHAN2:SCAL 1"); s.write(":CHAN2:OFFS -1.6")
s.write(":TRIG:EDGE:SOUR CHAN2"); s.write(":TRIG:EDGE:LEV 1.6"); s.write(":TIM:MAIN:SCAL 2e-6")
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


try:
    drain(3)
    print("BCAST idle:", m(2, ["VAVG", "VPP"]))
    os.write(master, b"bcast 6000\n")
    drain(2.5)
    print("BCAST 0x55 @2us/div:", m(2, ["FREQ", "VTOP", "VBASE", "VPP", "PWIDth", "NWIDth", "RTIMe", "FTIMe"]))
    open("/tmp/bp_bcast.png", "wb").write(s.block(":DISP:DATA? PNG"))
    print("console:", " | ".join(l for l in drain(5).splitlines() if l.startswith("bcast")))
finally:
    p.terminate()
    try:
        p.wait(2)
    except subprocess.TimeoutExpired:
        p.kill()
