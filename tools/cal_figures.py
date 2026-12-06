"""Loopback calibration figures (docs/calibration.md, report chapter "Calibration") from docs/results/cal/ ->
docs/figures/cal_validation.(pdf|png).

  python tools/cal_figures.py

(a) cutoff law of card 1: the dense sweep (cutoff_sweep.csv, self-oscillation / 2.2985 = -3 dB cutoff), the knots of the
    stored record and the law the engine uses (piecewise linear in log frequency, held at the last knot below the
    ceiling), against a straight line through three points;
(b) cutoff error in cent: the validation (cutf <target>, then the self-oscillation measured), and the dense sweep's
    points between the knots against the two laws;
(c) resonance threshold against CV_CUT: the three calibration points, the line the engine interpolates, the threshold
    re-measured between and beyond them, and the single value of the first version;
(d) VCA trim: the opening step at VCAOUT (CV_VCA 0 -> 4095, no signal) at trim 64, the stored code and 192, with
    the window the calibration averages (100 ... 300 ms) and the instant the first version read (40 ms).
Sources: cutoff_sweep.csv, cal_validate.log (cal_validate.py), trim_step.csv (trim_step.py).
"""
import os, re, sys
import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, os.path.join(ROOT, "sim", "lib"))
import plotstyle as ps                                    # noqa: E402

D = os.path.join(ROOT, "docs", "results", "cal")
K = 2.2985


def record(log):
    """The last stored record printed by `cal show`."""
    knots = re.findall(r"cal cut: (\d+) knots, ceiling (\d+) Hz.*?\(code, units\):((?: -?\d+)+)", log)[-1]
    n, top, pairs = int(knots[0]), int(knots[1]), [int(x) for x in knots[2].split()]
    res = re.findall(r"res threshold (\d+) / (\d+) / (\d+)", log)[-1]
    trim = int(re.findall(r"cal trim (\d+)", log)[-1])
    return n, top, np.array(pairs[0::2]), np.array(pairs[1::2]), [int(x) for x in res], trim


def law(u, cc, cu, n):
    """cal.c cal_cut_code: units (1/256 octave above 16 Hz) -> CV_CUT."""
    u = np.atleast_1d(u).astype(float)
    out = np.empty_like(u)
    for i, x in enumerate(u):
        if x >= cu[n - 1]:
            out[i] = cc[n - 1]
            continue
        k = 0
        while k < n - 2 and x >= cu[k + 1]:
            k += 1
        out[i] = cc[k] + (x - cu[k]) * (cc[k + 1] - cc[k]) / (cu[k + 1] - cu[k])
    return out


def main():
    log = open(os.path.join(D, "cal_validate.log"), encoding="utf-8").read()
    n, top, cc, cu, (tl, tm, th), trim = record(log)
    sw = np.genfromtxt(os.path.join(D, "cutoff_sweep.csv"), delimiter=",", skip_header=3, names=True)
    code, fc = sw["cv_cut"], sw["f_osc_hz"] / K
    f, ax = ps.fig(2, 2, aspect=0.85, gridspec_kw={"hspace": 0.42, "wspace": 0.36})
    ax = ax.ravel()

    # (a) the law
    ax[0].semilogy(code, fc, "o", ms=3, color=ps.C[0], label="sweep (self-osc. / 2.30)")
    fk = 16 * 2 ** (cu / 256)
    ax[0].semilogy(cc[:n], fk[:n], "s", ms=5, mfc="none", color=ps.C[1], label=f"knots in force ({n})")
    ax[0].semilogy(cc[n:], fk[n:], "x", ms=5, color=ps.C[1], label="knot at the ceiling")
    uu = np.linspace(cu[0] - 200, cu[n - 1] + 150, 300)
    ax[0].semilogy(law(uu, cc, cu, n), 16 * 2 ** (uu / 256), color=ps.C[1], lw=0.8, label="engine law")
    p3 = np.array([800, 1600, 2400])
    a3, b3 = np.polyfit(p3, np.log2(np.interp(p3, code, fc)), 1)
    xs = np.linspace(500, 3700, 50)
    ax[0].semilogy(xs, 2 ** (a3 * xs + b3), "--", color=ps.C[2], lw=0.8, label="line through 800/1600/2400")
    ax[0].axhline(top / K, color="0.6", lw=0.6, ls=":")
    ax[0].text(520, top / K * 1.12, f"ceiling {top / K / 1000:.1f} kHz (self-osc. {top / 1000:.1f} kHz)", fontsize=6.5,
               color="0.35")
    ax[0].set(xlabel="CV_CUT code", ylabel="−3 dB cutoff [Hz]", xlim=(450, 3750), ylim=(8, 12000))
    ax[0].legend(loc="lower right", fontsize=6.0)

    # (b) errors
    v = re.findall(r"cut\s+(\d+) Hz: code\s+(\d+):\s+([\d.]+) Hz /\s+([\d.]+) Hz:\s+([-+\d.]+) cent", log)
    tgt = np.array([float(x[0]) for x in v])
    err = np.array([float(x[4]) for x in v])
    ok = tgt <= top / K * 0.78
    ax[1].semilogx(tgt[ok], err[ok], "o", ms=3.5, color=ps.C[1], label="validation: engine law (cutf)")
    ax[1].semilogx(tgt[~ok], np.clip(err[~ok], -60, 60), "v", ms=3.5, mfc="none", color=ps.C[1],
                   label="above the ceiling (clipped)")
    mid = ~np.isin(code, cc) & (code <= cc[n - 1])
    uc = 256 * np.log2(fc / 16)
    e_pw = (law(uc[mid], cc, cu, n) - code[mid])
    # a code error -> cent: through the local slope of the sweep
    slope = np.gradient(np.log2(fc), code) * 1200                      # cent per code
    ax[1].semilogx(fc[mid], -e_pw * slope[mid], "s", ms=3.5, mfc="none", color=ps.C[0],
                   label="sweep between knots: engine law")
    e3 = 1200 * (np.log2(fc) - (a3 * code + b3))
    sel = code <= 2800
    ax[1].semilogx(fc[sel], np.clip(e3[sel], -60, 60), "^", ms=3.5, mfc="none", color=ps.C[2],
                   label="sweep: three-point line")
    ax[1].axhline(0, color="0.5", lw=0.5)
    ax[1].axhspan(-10, 10, color="0.92", zorder=0)
    ax[1].set(xlabel="−3 dB cutoff [Hz]", ylabel="error [cent]", ylim=(-65, 65))
    ax[1].legend(loc="lower left", fontsize=6.0)

    # (c) resonance threshold
    pts = np.array([1200, 2000, 2800])
    thr = np.array([tl, tm, th])
    xs = np.array([800, 1200, 2000, 2800, 3200])
    it = np.interp(xs, pts, thr, left=None, right=None)
    it[0] = tl + (800 - 1200) * (tm - tl) / 800
    it[-1] = th + (3200 - 2800) * (th - tm) / 800
    ax[2].plot(xs, it, color=ps.C[1], lw=0.8, label="engine: linear through 3 points")
    ax[2].fill_between(xs, it * 0.95, it * 1.05, color=ps.C[1], alpha=0.12, lw=0, label="±5 %: silent / oscillates")
    ax[2].plot(pts, thr, "s", ms=5, mfc="none", color=ps.C[1], label="calibration")
    rv = re.findall(r"resthr: CV_RES (\d+) at CV_CUT (\d+)", log)
    ax[2].plot([int(x[1]) for x in rv], [int(x[0]) for x in rv], "o", ms=3.5, color=ps.C[0],
               label="re-measured (resthr)")
    ax[2].axhline(tm, color=ps.C[2], ls="--", lw=0.8, label="one value (first version)")
    ax[2].set(xlabel="CV_CUT code", ylabel="CV_RES at self-oscillation onset")
    ax[2].legend(loc="lower left", fontsize=6.5)

    # (d) trim step
    ts = np.genfromtxt(os.path.join(D, "trim_step.csv"), delimiter=",", names=True)
    t = ts["t_ms"]
    w = 9                                                            # 3.6 ms running mean (hum, ADC noise)
    for name, col in zip(ts.dtype.names[1:], (ps.C[0], ps.C[1], ps.C[2])):
        y = np.convolve(ts[name], np.ones(w) / w, mode="same")
        lab = name.replace("trim", "trim ").replace("_mV", "") + (" (stored)" if name == f"trim{trim}_mV" else "")
        ax[3].plot(t[w:-w], y[w:-w], color=col, lw=0.8, label=lab)
    ax[3].axvspan(100, 305, color="0.92", zorder=0)
    ax[3].axvline(40, color="0.5", ls=":", lw=0.7)
    ax[3].text(43, 60, "40 ms", fontsize=6.5, color="0.35")
    ax[3].text(150, 60, "averaged", fontsize=6.5, color="0.35")
    ax[3].axhline(0, color="0.5", lw=0.5)
    ax[3].set(xlabel="time after the VCA opens [ms]", ylabel="VCAOUT step [mV]", xlim=(0, 510))
    ax[3].legend(loc="center right", fontsize=6.5)

    ps.label_panels(ax)
    print(ps.save(f, "cal_validation"))


if __name__ == "__main__":
    main()
