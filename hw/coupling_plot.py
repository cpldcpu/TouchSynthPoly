"""Layout plot for the SYNC-in-the-left-channel search (docs/bringup_backplane.md): the aggressor's tracks and vias, the
left and right audio paths, and the filled zones per copper layer (plane splits under the aggressor).

    <KiCad 10>/bin/python.exe hw/coupling_plot.py dump [pcb] [--aggr SYNC,SYNC_O]   # geometry -> hw/coupling_plot.json
    python hw/coupling_plot.py plot                                                    # -> docs/figures/bp_sync_layout.png

(KiCad's python has pcbnew but no matplotlib.)
"""
import argparse, json, os, re

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
JS = os.path.join(HERE, "coupling_plot.json")
LEFT = re.compile(r"AUDIO_L_\d|/mixer/MXL_\d|/mixer/SUM_L|^MIX_L$|^LO_L$|/mixer/LINE_L|^ADC_L$")
RIGHT = re.compile(r"AUDIO_R_\d|/mixer/MXR_\d|/mixer/SUM_R|^MIX_R$|^LO_R$|/mixer/LINE_R|^ADC_R$")
LAYERS = ["F.Cu", "In1.Cu", "In2.Cu", "B.Cu"]


def kind(net, aggr):
    return "aggr" if net in aggr else "left" if LEFT.search(net) else "right" if RIGHT.search(net) else None


def dump(pcb, aggr):
    import pcbnew
    b = pcbnew.LoadBoard(pcb)
    mm = pcbnew.ToMM
    out = {L: {"zones": [], "tracks": [], "pads": [], "vias": []} for L in LAYERS}
    for name in LAYERS:
        lay = b.GetLayerID(name)
        d = out[name]
        for z in b.Zones():
            if not z.IsOnLayer(lay):
                continue
            poly = z.GetFilledPolysList(lay)
            for i in range(poly.OutlineCount()):
                o = poly.Outline(i)
                holes = []
                for h in range(poly.HoleCount(i)):
                    ho = poly.Hole(i, h)
                    holes.append([(mm(ho.CPoint(j).x), mm(ho.CPoint(j).y)) for j in range(ho.PointCount())])
                d["zones"].append({"net": z.GetNetname() or "(none)",
                                   "pts": [(mm(o.CPoint(j).x), mm(o.CPoint(j).y)) for j in range(o.PointCount())],
                                   "holes": holes})
        for t in b.GetTracks():
            k = kind(t.GetNetname(), aggr)
            if not k or not t.IsOnLayer(lay):
                continue
            if t.Type() == pcbnew.PCB_VIA_T:
                c = t.GetPosition()
                d["vias"].append((k, mm(c.x), mm(c.y)))
            else:
                s, e = t.GetStart(), t.GetEnd()
                d["tracks"].append((k, mm(s.x), mm(s.y), mm(e.x), mm(e.y)))
        for p in b.GetPads():
            k = kind(p.GetNetname(), aggr)
            if k and p.IsOnLayer(lay):
                c = p.GetPosition()
                d["pads"].append((k, mm(c.x), mm(c.y), p.GetParentFootprint().GetReference()))
    json.dump(out, open(JS, "w"))
    print(JS, {L: (len(out[L]["zones"]), len(out[L]["tracks"])) for L in LAYERS})


def plot():
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    from matplotlib.patches import Polygon
    d = json.load(open(JS))
    col = {"aggr": "#d62728", "left": "#1f5fbf", "right": "#2ca02c"}
    pal = ["#cfe3f7", "#f7e0c8", "#d9f0d3", "#eadcf2", "#f2f2c4", "#e0e0e0", "#f5d0d0"]
    zc = {}
    f, axs = plt.subplots(2, 2, figsize=(14, 14))
    for ax, L in zip(axs.ravel(), LAYERS):
        for z in d[L]["zones"]:
            c = zc.setdefault(z["net"], pal[len(zc) % len(pal)])
            ax.add_patch(Polygon(z["pts"], closed=True, fc=c, ec="#999999", lw=0.3))
            for h in z["holes"]:
                if len(h) > 2:
                    ax.add_patch(Polygon(h, closed=True, fc="white", ec="none"))
        for k, x1, y1, x2, y2 in d[L]["tracks"]:
            ax.plot([x1, x2], [y1, y2], color=col[k], lw=1.8 if k == "aggr" else 1.0, zorder=3)
        for k, x, y, ref in d[L]["pads"]:
            ax.plot(x, y, "s", ms=2.5, color=col[k], zorder=4)
        for k, x, y in d[L]["vias"]:
            ax.plot(x, y, "o", ms=4, mfc="none", color=col[k], zorder=4)
        ax.set_title(L)
        ax.set_aspect("equal")
        ax.autoscale()
        ax.invert_yaxis()
    hs = [plt.Line2D([], [], color=c, lw=2, label=n) for n, c in
          (("SYNC / SYNC_O", col["aggr"]), ("left audio path", col["left"]), ("right audio path", col["right"]))]
    hs += [plt.Rectangle((0, 0), 1, 1, fc=c, label=f"zone {n}") for n, c in zc.items()]
    f.legend(handles=hs, loc="lower center", ncol=5, fontsize=9)
    f.tight_layout(rect=(0, 0.04, 1, 1))
    out = os.path.join(ROOT, "docs", "figures", "bp_sync_layout.png")
    f.savefig(out, dpi=110)
    print(out, "zones:", list(zc))


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("mode", choices=("dump", "plot"))
    ap.add_argument("pcb", nargs="?", default=os.path.join(HERE, "backplane", "backplane.kicad_pcb"))
    ap.add_argument("--aggr", default="SYNC,SYNC_O")
    a = ap.parse_args()
    dump(a.pcb, set(a.aggr.split(","))) if a.mode == "dump" else plot()
