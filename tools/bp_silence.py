#!/usr/bin/env python3
"""4 s of the backplane's line out (UMC202HD), the 1-5 kHz lines per channel; no bench port needed (lab PC).
For the ground-loop tests of docs/bringup_backplane.md (USB-C unplugged, scope grounds off, cables swapped).

    python3 bp_silence.py <label>
"""
import os, sys
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from bp_hum import rec, analyse  # noqa: E402

label = sys.argv[1] if len(sys.argv) > 1 else "silence"
path = "/tmp/sil_" + "".join(c if c.isalnum() else "_" for c in label) + ".wav"
rec(path, 4).wait()
analyse(label, path)
