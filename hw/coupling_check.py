"""Where does an aggressor net run close to the audio nets? (backplane bring-up, docs/bringup_backplane.md: SYNC in the
left channel). Parses the tracks of a .kicad_pcb and, per victim net and layer, sums the length of aggressor track
that runs within a given edge gap of it, and reports the smallest gap. Same-layer neighbours only (In1 / In2 are
planes on the backplane); also lists where the aggressor crosses a victim on the other outer layer.

    python hw/coupling_check.py [--pcb hw/backplane/backplane.kicad_pcb] [--aggr SYNC,SYNC_O] [--gap 1.0]
"""
import argparse, math, os, re
from collections import defaultdict

HERE = os.path.dirname(os.path.abspath(__file__))
SEG = re.compile(r"\(segment\s+\(start ([-\d.]+) ([-\d.]+)\)\s+\(end ([-\d.]+) ([-\d.]+)\)\s+\(width ([\d.]+)\)"
                 r"(?:\s+\(locked yes\))?\s+\(layer \"([^\"]+)\"\)\s+\(net \"([^\"]*)\"\)", re.S)


def pt_seg(px, py, ax, ay, bx, by):
    dx, dy = bx - ax, by - ay
    L2 = dx * dx + dy * dy
    t = 0 if L2 == 0 else max(0, min(1, ((px - ax) * dx + (py - ay) * dy) / L2))
    return math.hypot(px - ax - t * dx, py - ay - t * dy)


def seg_cross(a, b):
    (ax, ay, bx, by), (cx, cy, dx, dy) = a, b
    def o(px, py, qx, qy, rx, ry):
        return (qx - px) * (ry - py) - (qy - py) * (rx - px)
    return (o(ax, ay, bx, by, cx, cy) * o(ax, ay, bx, by, dx, dy) < 0 and
            o(cx, cy, dx, dy, ax, ay) * o(cx, cy, dx, dy, bx, by) < 0)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--pcb", default=os.path.join(HERE, "backplane", "backplane.kicad_pcb"))
    ap.add_argument("--aggr", default="SYNC,SYNC_O")
    ap.add_argument("--gap", type=float, default=1.0, help="edge gap (mm) that counts as coupled")
    ap.add_argument("--victims", default=r"AUDIO_[LR]_\d|AUDIO_GND_\d|/mixer/MX[LRG]_\d|/mixer/SUM_|MIX_[LR]|LO_[LR]|"
                                         r"/mixer/LINE_|ADC_[LR]|/mixer/VREF|/mixer/VA_MIX")
    a = ap.parse_args()
    txt = open(a.pcb, encoding="utf-8").read()
    segs = [(float(x1), float(y1), float(x2), float(y2), float(w), lay, net)
            for x1, y1, x2, y2, w, lay, net in SEG.findall(txt)]
    aggr = set(a.aggr.split(","))
    vic = re.compile(a.victims)
    A = [s for s in segs if s[6] in aggr]
    V = [s for s in segs if vic.search(s[6]) and s[6] not in aggr]
    print(f"{len(segs)} track segments; aggressor {sorted(aggr)}: {len(A)} segments, "
          f"{sum(math.hypot(s[2] - s[0], s[3] - s[1]) for s in A):.1f} mm; victims: {len(V)} segments")
    near = defaultdict(lambda: [0.0, 9e9])                  # (victim net, layer) -> [coupled length, min gap]
    cross = defaultdict(int)
    for ax, ay, bx, by, aw, al, an in A:
        L = math.hypot(bx - ax, by - ay)
        n = max(1, int(L / 0.05))
        for vx1, vy1, vx2, vy2, vw, vl, vn in V:
            if vl == al:
                hit = 0
                for i in range(n + 1):
                    px, py = ax + (bx - ax) * i / n, ay + (by - ay) * i / n
                    g = pt_seg(px, py, vx1, vy1, vx2, vy2) - (aw + vw) / 2
                    near[(vn, vl)][1] = min(near[(vn, vl)][1], g)
                    if g <= a.gap:
                        hit += 1
                near[(vn, vl)][0] += L * hit / (n + 1)
            elif {vl, al} == {"F.Cu", "B.Cu"} and seg_cross((ax, ay, bx, by), (vx1, vy1, vx2, vy2)):
                cross[vn] += 1
    rows = sorted(((v[0], k, v[1]) for k, v in near.items() if v[1] <= 3 * a.gap), key=lambda r: -r[0])
    print(f"\nsame layer, aggressor within {a.gap} mm (edge to edge):  victim  layer  coupled length  min gap")
    for length, (vn, vl), g in rows:
        print(f"  {vn:<18} {vl:<6} {length:6.1f} mm   {g:5.2f} mm")
    print("\ncrossings F.Cu / B.Cu (two planes between):", dict(cross) or "none")


if __name__ == "__main__":
    main()
