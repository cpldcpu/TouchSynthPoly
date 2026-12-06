"""Smallest copper distance from an aggressor net to the audio nets, with pads, vias and tracks (KiCad's pcbnew
API; run with KiCad's python: <KiCad 10>/bin/python.exe hw/coupling_pads.py). Companion of coupling_check.py,
which only sees tracks (docs/bringup_backplane.md: SYNC in the left channel).

    python.exe hw/coupling_pads.py [pcb] [--aggr SYNC,SYNC_O] [--within 2.0]
"""
import argparse, os, re
import pcbnew

HERE = os.path.dirname(os.path.abspath(__file__))
VICT = re.compile(r"AUDIO_[LR]_\d|AUDIO_GND_\d|/mixer/MX[LRG]_\d|/mixer/SUM_|MIX_[LR]|LO_[LR]|/mixer/LINE_|ADC_[LR]|"
                  r"/mixer/VREF|/mixer/VA_MIX")


def items(board):
    for t in board.GetTracks():
        yield t, ("via" if t.Type() == pcbnew.PCB_VIA_T else "track"), t.GetNetname()
    for p in board.GetPads():
        yield p, f"pad {p.GetParentFootprint().GetReference()}.{p.GetNumber()}", p.GetNetname()


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("pcb", nargs="?", default=os.path.join(HERE, "backplane", "backplane.kicad_pcb"))
    ap.add_argument("--aggr", default="SYNC,SYNC_O")
    ap.add_argument("--within", type=float, default=2.0, help="report victims closer than this (mm)")
    a = ap.parse_args()
    board = pcbnew.LoadBoard(a.pcb)
    aggr = set(a.aggr.split(","))
    layers = [pcbnew.F_Cu, pcbnew.B_Cu, pcbnew.In1_Cu, pcbnew.In2_Cu]
    A, V = [], []
    for it, kind, net in items(board):
        (A if net in aggr else V if VICT.search(net) else []).append((it, kind, net))
    best = {}
    for lay in layers:
        lname = board.GetLayerName(lay)
        As = [(it.GetEffectiveShape(lay), kind, net) for it, kind, net in A if it.IsOnLayer(lay)]
        for it, kind, net in V:
            if not it.IsOnLayer(lay):
                continue
            vs = it.GetEffectiveShape(lay)
            for ash, akind, anet in As:
                lim = pcbnew.FromMM(a.within)
                if not vs.Collide(ash, lim):
                    continue
                lo, hi = 0, lim                              # bisect the clearance (Collide is a yes / no test)
                while hi - lo > pcbnew.FromMM(0.01):
                    m = (lo + hi) // 2
                    if vs.Collide(ash, m):
                        hi = m
                    else:
                        lo = m
                d = pcbnew.ToMM(hi)
                if net not in best or d < best[net][0]:
                    best[net] = (d, lname, kind, akind, anet)
    print(f"{a.pcb}: aggressor {sorted(aggr)}, {len(A)} items; victims closer than {a.within} mm:")
    for net, (d, lname, kind, akind, anet) in sorted(best.items(), key=lambda kv: kv[1][0]):
        print(f"  {net:<18} {d:5.2f} mm  {lname:<6} {kind:<14} <-> {anet} {akind}")


if __name__ == "__main__":
    main()
