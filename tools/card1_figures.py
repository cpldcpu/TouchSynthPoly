"""Voice card 1 bring-up figures (2026-11-28) from docs/results/card1/ -> docs/figures/card1_bringup.(pdf|png).

  python tools/card1_figures.py

(a) line out L and R with the pan pin PC5 floating (firmware before the pan): the 220 Hz DAC saw almost all right;
(b) the filter self-oscillating, seen through the audio loopback (VCAOUT = L, pan 0), at three CV_CUT codes;
(c) pan law: R share of the output amplitude against the console's pan setting, measured and from the tables
    (firmware/voice/gen_tables.py: exponential current steering, VT 25.85 mV);
(d) VCA trim: the step at VCAOUT when the VCA opens (CV_VCA 0 -> 4095, no signal) against the trim code, with the
    slope S13 predicts (82 mV per mV of pair offset; one trim code = 3.3 V / 255 through 680k into 1k).
Sources: console_loopback_left.txt (after the pan fix), pan_law.csv, scope_lineout_*_pc5_floating.csv.
"""
import os, re, sys
import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, os.path.join(ROOT, "sim", "lib"))
import plotstyle as ps                                    # noqa: E402

D = os.path.join(ROOT, "docs", "results", "card1")
ADC_MV = 3300 / 4095 / 0.6                                 # one loopback ADC count in mV at VCAOUT (10k / 15k)
SCOPE_FLOOR_MV = 21.0                                      # scope rms reading with no signal at 0.5 V/div


def console_blocks(path):
    """Console log -> list of (command, reply lines)."""
    out = []
    for b in re.split(r"\n> ", "\n" + open(path, encoding="utf-8").read()):
        lines = b.strip("\n").splitlines()
        if lines:
            out.append((lines[0].strip(), lines[1:]))
    return out


def captures(path):
    """The `cap` / `capcv` replies: (command, sample period s, samples in mV at VCAOUT)."""
    res = []
    for cmd, lines in console_blocks(path):
        head = [l for l in lines if re.match(r"cap \d+ \d+ \d+", l)]
        if not head:
            continue
        n, _, el = map(int, head[0].split()[1:])
        v = [int(x, 16) for l in lines if re.fullmatch(r"[0-9a-f]{3}( [0-9a-f]{3})*", l) for x in l.split()]
        res.append((cmd, el / n * 1e-6, np.array(v) * ADC_MV))
    return res


def f0(v, dt):
    x = (v - v.mean()) * np.hanning(len(v))
    f = np.abs(np.fft.rfft(x))
    k = f[1:].argmax() + 1
    a, b, c = np.log(f[k - 1:k + 2])
    return (k + 0.5 * (a - c) / (a - 2 * b + c)) / (len(v) * dt)


def main():
    f, ax = ps.fig(2, 2, aspect=0.75)
    ax = ax.ravel()

    # (a) line out, PC5 floating
    for ch, name, c in ((1, "L", ps.C[0]), (2, "R", ps.C[1])):
        d = np.genfromtxt(os.path.join(D, f"scope_lineout_{name}_pc5_floating.csv"), delimiter=",", skip_header=1)
        ax[0].plot(d[:, 0] * 1e3, d[:, 1] * 1e3, color=c, lw=0.7, label=f"line out {name}")
    ax[0].set(xlabel="time [ms]", ylabel="voltage [mV]")
    ax[0].legend(loc="lower right")

    # (b) self-oscillation through the loopback
    src = os.path.join(D, "console_loopback_left.txt")
    caps = captures(src)
    rows = []
    sel = [c for c in caps if c[0].startswith("cap 1024 20")]
    cuts = [1500, 2000, 2500]                               # the order of the session (console_loopback_left.txt)
    for (cmd, dt, v), cc, col in sorted(zip(sel, cuts, ps.C), key=lambda t: t[1]):
        fr = f0(v, dt)
        rows.append((cc, fr, float(np.ptp(v[1:])), float(np.std(v))))
        t = np.arange(len(v)) * dt * 1e3
        ax[1].plot(t[1:120], v[1:120] - np.median(v), color=col, lw=0.8, label=f"{cc}: {fr:.0f} Hz")
    ax[1].set(xlabel="time [ms]", ylabel="VCAOUT − mean [mV]", ylim=(-450, 1000))
    ax[1].legend(loc="upper right", ncol=1, title="CV_CUT", fontsize=6.5, title_fontsize=6.5, handlelength=1.2)
    ps.save_csv("card1/selfosc", ["cv_cut_code", "f0_hz", "vpp_vcaout_mv", "vrms_vcaout_mv"], rows)

    # (c) pan law
    p = os.path.join(D, "pan_law.csv")
    if os.path.exists(p):
        d = np.genfromtxt(p, delimiter=",", names=True)
        L = np.sqrt(np.maximum(d["l_rms_mv"] ** 2 - SCOPE_FLOOR_MV ** 2, 0))
        R = np.sqrt(np.maximum(d["r_rms_mv"] ** 2 - SCOPE_FLOOR_MV ** 2, 0))
        ax[2].plot(d["pan"], R / (L + R), "o", color=ps.C[0], label="measured R / (L + R)")
        k = np.arange(129)
        ax[2].plot(k, k / 128, color=ps.C[1], lw=0.8, label="target (table)")
        a2 = ax[2].twinx()
        a2.grid(False)
        a2.plot(d["pan"], 20 * np.log10(np.sqrt(L ** 2 + R ** 2) / np.sqrt(L ** 2 + R ** 2)[len(L) // 2]), "s",
                ms=2.5, color=ps.C[2], label="power sum re centre")
        a2.set_ylabel("power sum re centre [dB]", color=ps.C[2])
        a2.set_ylim(-3, 3)
        ax[2].set(xlabel="pan (0 left, 64 centre, 128 right)", ylabel="R share of the amplitude")
        ax[2].legend(loc="upper left")

    # (d) trim walk
    walk = {}                                               # trim code -> {vca code: VCAOUT mV}
    t_cur, vca = None, None
    for cmd, lines in console_blocks(src):
        m = re.match(r"trim (\d+)", cmd)
        if m:
            t_cur = int(m.group(1))
        m = re.match(r"cv vca (\d+)", cmd)
        if m:
            vca = int(m.group(1))
        if cmd.startswith("adc 2") and t_cur is not None:
            mm = re.search(r"mean (\d+)", " ".join(lines))
            if mm:
                walk.setdefault(t_cur, {})[vca] = int(mm.group(1)) * ADC_MV
    rows = [(t, w[0], w[4095], w[4095] - w[0]) for t, w in sorted(walk.items()) if 0 in w and 4095 in w]
    tr, step = np.array([r[0] for r in rows]), np.array([r[3] for r in rows])
    k, c0 = np.polyfit(tr, step, 1)
    ax[3].plot(tr, step, "o", color=ps.C[0], label=f"measured, {k:.2f} mV/code")
    s13 = 82.0 * (3300 / 255) * 1e3 / 681e3                 # mV per code: 82 mV/mV x the base step per code
    ax[3].plot(tr, -s13 * (tr + c0 / k), color=ps.C[1], lw=0.8, label=f"S13, {-s13:.2f} mV/code")
    ax[3].axhline(0, color="k", lw=0.5)
    ax[3].set(xlabel="trim code", ylabel="VCA opening step at VCAOUT [mV]")
    ax[3].legend(loc="upper right", fontsize=6.5)
    print(f"trim: {k:.3f} mV/code, null at code {-c0 / k:.1f}; S13 {-s13:.3f} mV/code")
    ps.save_csv("card1/trim_walk", ["trim_code", "vcaout_closed_mv", "vcaout_open_mv", "step_mv"], rows)

    ps.label_panels(ax)
    f.tight_layout()
    print(ps.save(f, "card1_bringup"))


if __name__ == "__main__":
    main()
