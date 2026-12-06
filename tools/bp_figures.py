"""Backplane bring-up figure (docs/bringup_backplane.md, report section "Backplane: bring-up") from
docs/results/backplane/ -> docs/figures/bp_bringup.(pdf|png).

  python tools/bp_figures.py

(a) clock: arrival time of the console's `tick k` lines (one per 144e6 SysTick cycles) on the lab PC (NTP) minus k
    seconds, on the HSI PLL and on the crystal (bp_tick.py -v; ticks 0 and 1 dropped, offset at tick 2);
(b) the activity LED (PB2) with `led 1` and `led 0` (C200 close-up camera);
(c) pin test: level of every test net with the internal pull-up (pu) and pull-down (pd) of the V203, against the
    design, and the couplings the drive test found (bp_test pins).
Sources: tick_hsi.txt, tick_hse.txt, bp_test.log, led_on.png, led_off.png.
"""
import os, re, sys
import numpy as np
import matplotlib.image as mpimg

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, os.path.join(ROOT, "sim", "lib"))
import plotstyle as ps                                    # noqa: E402
import matplotlib.pyplot as plt                           # noqa: E402

D = os.path.join(ROOT, "docs", "results", "backplane")


def ticks(name):
    txt = open(os.path.join(D, name), encoding="utf-8").read()
    pts = np.array([[int(a), float(b)] for a, b in re.findall(r"^\s+(\d+)\s+([\d.]+)$", txt, re.M)])
    ppm = int(re.search(r"core clock ([+-]\d+) ppm", txt).group(1))
    pts = pts[pts[:, 0] >= 2]
    k, t = pts[:, 0], pts[:, 1]
    d = (t - t[0]) - (k - k[0])
    slope = np.median(np.diff(d) / np.diff(k))
    good = np.abs(d - slope * (k - k[0])) < 0.05          # a line that arrived late (debug link stall)
    return k[good], d[good], ppm, int((~good).sum())


def pins(log):
    rows = re.findall(r"^(\S+)\s+(P[A-C]\d+)\s+([01])\s+([01])\s+([01x])([01x]) (ok|FAIL)$", log, re.M)
    coup = re.findall(r"^  drive (\S+) ([01]) -> (\S+) ([01])", log, re.M)
    return rows, coup


def main():
    log = open(os.path.join(D, "bp_test.log"), encoding="utf-8").read()
    f = plt.figure(figsize=(ps.FULL, ps.FULL * 0.86))
    gs = f.add_gridspec(2, 2, height_ratios=[1, 1.05], width_ratios=[1.35, 1], hspace=0.62, wspace=0.28,
                        bottom=0.25, top=0.95, left=0.12, right=0.98)
    ax = [f.add_subplot(gs[0, 0]), f.add_subplot(gs[1, :]), f.add_subplot(gs[0, 1])]

    # (a) clock against the lab PC
    for name, lab, col in (("tick_hsi.txt", "HSI PLL (boot clock)", ps.C[1]), ("tick_hse.txt", "8 MHz crystal (HSE PLL)", ps.C[0])):
        k, d, ppm, late = ticks(name)
        ax[0].plot(k, 1e3 * d, "o-", ms=2.5, lw=0.8, color=col, label=f"{lab}: {ppm:+d} ppm")
        nlate = late
    ax[0].set_xlabel("tick k (s of V203 time)")
    ax[0].set_ylabel("arrival − k s (ms)")
    ax[0].set_ylim(-260, 30)
    ax[0].text(0.98, 0.80, "one late console line per run left out", transform=ax[0].transAxes, ha="right",
               va="top", fontsize=6.5, color="#666666")
    ax[0].legend(loc="lower left", fontsize=7, frameon=False)
    ax[0].set_title("core clock against the lab PC (NTP)", fontsize=8)

    # (b) pin levels
    rows, coup = pins(log)
    n = len(rows)
    for i, (net, pin, pu, pd, ea, eb, ok) in enumerate(rows):
        for j, (v, e) in enumerate(((pu, ea), (pd, eb))):
            y = 1 - j
            ax[1].add_patch(plt.Rectangle((i - 0.42, y - 0.4), 0.84, 0.8, color=ps.C[0] if v == "1" else "#e8e8e8",
                                          lw=0))
            if e != "x" and e != v:
                ax[1].add_patch(plt.Rectangle((i - 0.46, y - 0.44), 0.92, 0.88, fill=False, ec=ps.C[1], lw=1.6))
            if e == "x":
                ax[1].text(i, y, "–", ha="center", va="center", fontsize=7, color="white")
    ax[1].set_xlim(-0.6, n - 0.4)
    ax[1].set_ylim(-0.6, 1.6)
    ax[1].set_yticks([1, 0], ["int. pull-up", "int. pull-down"], fontsize=7)
    ax[1].set_xticks(range(n), [f"{r[0]} ({r[1]})" for r in rows], rotation=90, fontsize=6)
    for s in ax[1].spines.values():
        s.set_visible(False)
    ax[1].tick_params(length=0)
    ax[1].grid(False)
    groups = [(0, 7, "SWIO 1–8 (1 k pull-ups)"), (8, 11, "pull-ups"), (12, 14, "pull-downs"),
              (15, 26, "floating nets"), (27, 30, "USB D−/D+")]
    for a, b, t in groups:
        ax[1].annotate("", (a - 0.4, 1.5), (b + 0.4, 1.5), arrowprops=dict(arrowstyle="-", lw=0.6, color="#666666"))
        ax[1].text((a + b) / 2, 1.58, t, ha="center", va="bottom", fontsize=6.5, color="#191919")
    pairs = sorted({f"{a}={b}" if a < c else f"{c}={a}" for a, b, c, _ in coup})
    cp = "; ".join(sorted({f"{a} {b} → {c}" for a, b, c, _ in coup}))
    ax[1].set_title("pin test: blue = reads 1, grey = reads 0, orange frame = differs from the design, – = no "
                    "expectation", fontsize=7.5, pad=16)
    f.text(0.5, 0.005, "drive test, couplings found: " + cp, ha="center", va="bottom", fontsize=6.5, color="#191919")

    # (c) LED
    ax[2].axis("off")
    on, off = mpimg.imread(os.path.join(D, "led_on.png")), mpimg.imread(os.path.join(D, "led_off.png"))
    gap = np.ones((on.shape[0], 8, on.shape[2]), dtype=on.dtype)
    ax[2].imshow(np.hstack([on, gap, off]))
    ax[2].set_title("activity LED (PB2): led 1 | led 0", fontsize=8)
    ax[2].text(0.02, -0.06, "upper LED: ACT (yellow), lower: PWR (red, +3V3)", transform=ax[2].transAxes, fontsize=6.5,
               va="top")

    ps.label_panels([ax[0], ax[2], ax[1]])
    print(ps.save(f, "bp_bringup"))


if __name__ == "__main__":
    main()
