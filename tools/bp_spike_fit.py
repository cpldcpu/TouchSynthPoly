#!/usr/bin/env python3
"""Peak, 1/e decay time and area of the SYNC spike in bp_spike.py's CSV files (lab PC).

    python3 bp_spike_fit.py /tmp/spike_<tag>_pos_5000ns.csv [...]
"""
import csv, sys

for path in sys.argv[1:]:
    r = list(csv.reader(open(path)))[1:]
    t = [float(a) for a, b in r]
    v = [float(b) for a, b in r]
    pre = [y for x, y in zip(t, v) if x < -1e-6]
    base = sum(pre) / len(pre)
    k = max(range(len(v)), key=lambda i: abs(v[i] - base) if t[i] > 0.3e-6 else 0)   # past the edge's ringing
    pk = v[k] - base
    j = next((i for i in range(k, len(v)) if abs(v[i] - base) < abs(pk) / 2.718), None)
    dt = t[1] - t[0]
    area = sum(y - base for x, y in zip(t, v) if 0 <= x) * dt
    print(f"{path}: peak {1e3 * pk:+.0f} mV at {1e6 * t[k]:.2f} us, 1/e after "
          f"{(1e6 * (t[j] - t[k])) if j else float('nan'):.2f} us, area {1e6 * area:+.3f} uV s")
