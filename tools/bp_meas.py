#!/usr/bin/env python3
"""bp_meas.py <timebase s/div> <trigger channel> <png name>: measure CH1 / CH2 on the Rigol, save a screenshot."""
import sys, time
from scope import Scope

tb, trig, png = float(sys.argv[1]), int(sys.argv[2]), sys.argv[3]
s = Scope()
s.write(":RUN")
for ch in (1, 2):
    s.write(f":CHAN{ch}:DISP ON"); s.write(f":CHAN{ch}:COUP DC")
    s.write(f":CHAN{ch}:SCAL 1"); s.write(f":CHAN{ch}:OFFS -1.6")
s.write(":TRIG:MODE EDGE"); s.write(":TRIG:SWE AUTO"); s.write(f":TRIG:EDGE:SOUR CHAN{trig}")
s.write(":TRIG:EDGE:LEV 1.6"); s.write(f":TIM:MAIN:SCAL {tb}")
time.sleep(3)
for ch in (1, 2):
    r = []
    for it in ("FREQ", "VPP", "VTOP", "VBASE", "PDUTy", "RTIMe", "FTIMe"):
        try:
            v = float(s.query(f":MEAS:ITEM? {it},CHAN{ch}"))
            r.append(f"{it} {v:.6g}" if v < 1e30 else f"{it} -")
        except Exception:
            r.append(f"{it} ?")
    print(f"CH{ch} (probe x{s.query(f':CHAN{ch}:PROB?')}):", ", ".join(r))
open(f"/tmp/{png}", "wb").write(s.block(":DISP:DATA? PNG"))
