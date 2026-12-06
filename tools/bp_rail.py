#!/usr/bin/env python3
"""+5V at a card on scope CH1: DC level, then AC ripple at three time bases (lab PC).
Usage: bp_rail.py TAG  -> prints measurements, saves /tmp/bp_rail_TAG_<tb>.png"""
import sys, time
from scope import Scope

tag = sys.argv[1] if len(sys.argv) > 1 else "idle"
s = Scope()
print("CH1 probe", s.query(":CHAN1:PROB?"), "bwl", s.query(":CHAN1:BWL?"))
s.write(":RUN")
s.write(":CHAN1:DISP ON")
s.write(":TRIG:MODE EDGE"); s.write(":TRIG:SWE AUTO"); s.write(":TRIG:EDGE:SOUR CHAN1")


def meas(items):
    out = []
    for it in items:
        try:
            out.append(f"{it} {float(s.query(f':MEAS:ITEM? {it},CHAN1')):.5g}")
        except Exception:
            out.append(f"{it} ?")
    return ", ".join(out)


# DC level
s.write(":CHAN1:COUP DC"); s.write(":CHAN1:SCAL 1"); s.write(":CHAN1:OFFS -4")
s.write(":TIM:MAIN:SCAL 0.001")
time.sleep(2.5)
print(f"[{tag}] DC 1ms/div:", meas(["VAVG", "VMAX", "VMIN"]))

# AC ripple, 20 MHz bandwidth limit
s.write(":CHAN1:BWL 20M")
s.write(":CHAN1:COUP AC"); s.write(":CHAN1:OFFS 0"); s.write(":CHAN1:SCAL 0.01")
s.write(":TRIG:EDGE:LEV 0")
s.write(":TIM:MAIN:SCAL 0.02")
time.sleep(10)                                             # AC coupling settles from the 4.8 V step
for tb, name in ((0.0002, "200us"), (0.000002, "2us"), (0.02, "20ms")):
    s.write(f":TIM:MAIN:SCAL {tb}")
    time.sleep(1.0)
    s.write(":MEAS:STAT:RES")
    time.sleep(4.0 if tb < 0.01 else 6.0)
    print(f"[{tag}] AC {name}/div:", meas(["VPP", "VRMS", "VMAX", "VMIN", "VAVG"]))
    open(f"/tmp/bp_rail_{tag}_{name}.png", "wb").write(s.block(":DISP:DATA? PNG"))
s.write(":CHAN1:BWL OFF")
