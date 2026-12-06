"""Validation of the voice card's loopback calibration (docs/calibration.md), run on the lab PC next to the bench:

  python3 cal_validate.py [runs]          (console through minichlink -T, as synthtest.py; the scope for the pan)

1. repeatability: `runs` full calibrations (cal), the records compared;
2. cutoff law: -3 dB cutoffs 50 ... 3500 Hz set through the calibrated law (cutf), the self-oscillation frequency
   measured through the loopback (freq) against 2.2985 x the target;
3. resonance threshold: resthr at CV_CUT 1200 / 2000 / 2800; at 95 % and 105 % of the stored threshold whether the
   filter oscillates (freq rms) at those cutoffs;
4. VCA trim: the opening step (VCA 0 -> 1000 / 2000 / 4095, no signal) with the stored trim;
5. persistence: a new console session (the card resets) shows the same record and the trim and pan applied;
6. pan centre: L and R on the scope (CH2 L, CH1 R, 200 ms window) at the centre and the hard positions, the steering
   offset with the stored calibration and with it removed (panoff 0).
"""
import math, os, pty, re, subprocess, sys, time
import synthtest as T, scope

K = 2.2985
RUNS = int(sys.argv[1]) if len(sys.argv) > 1 else 3


class Console:
    def __init__(self):
        m, sl = pty.openpty()
        self.m = m
        self.p = subprocess.Popen([T.DEFAULT_MCL, "-T"], stdin=sl, stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
        os.close(sl)
        T.collect(self.p, 4.0, 1.0)

    def cmd(self, c, wait=2.0, idle=0.4):
        os.write(self.m, (c + "\n").encode())
        return T.collect(self.p, wait, idle)

    def until(self, c, pat, timeout=40.0):            # long commands: read until pat (cal is silent for seconds)
        os.write(self.m, (c + "\n").encode())
        out, t0 = "", time.time()
        while pat not in out and time.time() - t0 < timeout:
            out += T.collect(self.p, 1.0, 0.5)
        return out + T.collect(self.p, 1.0, 0.3)

    def close(self):
        self.p.terminate()
        time.sleep(1.0)


def num(pat, text, cast=float):
    m = re.search(pat, text)
    return cast(m.group(1)) if m else None


def adc_mean(con):
    return num(r"mean (\d+)", con.cmd("adc 2"), int)


print("# cal_validate", time.strftime("%Y-%m-%d %H:%M"), flush=True)
con = Console()

# 1. repeatability
recs = []
for i in range(RUNS):
    out = con.until("cal", "cal save")
    show = con.cmd("cal show")
    print(f"## run {i}\n{out.strip()}\n{show.strip()}", flush=True)
    recs.append(show)

# 2. cutoff law
print("## cutoff law: target -3 dB cutoff, CV_CUT, self-oscillation measured / expected, error", flush=True)
con.cmd("pan 0"); con.cmd("cv res 4095"); con.cmd("cv vca 3236")
for ft in (50, 70, 100, 150, 200, 300, 400, 600, 800, 1200, 1600, 2000, 2500, 3000, 3500, 5000):
    r = con.cmd(f"cutf {ft}")
    code = num(r"CV_CUT (\d+)", r, int)
    time.sleep(0.25)
    f = num(r"freq ([\d.]+) Hz", con.cmd("freq"))
    if not f:
        print(f"cut {ft:5d} Hz: code {code}: no frequency", flush=True)
        continue
    err = 1200 * math.log2(f / (K * ft))
    print(f"cut {ft:5d} Hz: code {code:4d}: {f:8.1f} Hz / {K * ft:8.1f} Hz: {err:+6.1f} cent", flush=True)

# 3. resonance threshold: the stored three points, interpolated linearly in CV_CUT as the engine does (cal_res_code)
print("## resonance threshold", flush=True)
m = re.search(r"res threshold (\d+) / (\d+) / (\d+)", con.cmd("cal show"))
tl, tm, th = (int(x) for x in m.groups())


def thr_at(c):
    a, ta, tb = (1200, tl, tm) if c < 2000 else (2000, tm, th)
    return ta + (c - a) * (tb - ta) / 800


for cc in (1000, 1600, 2400, 3000):
    print(con.until(f"resthr {cc}", "resthr:", 10.0).strip(), f"(interpolated {thr_at(cc):.0f})", flush=True)
con.cmd("pan 0"); con.cmd("cv vca 3236")
for cc in (1000, 1200, 1600, 2000, 2400, 2800, 3000):
    for fr in (0.95, 1.05):
        r = int(thr_at(cc) * fr)
        con.cmd(f"cv cut {cc}"); con.cmd("cv res 0"); time.sleep(0.05)
        con.cmd(f"cv res {r}"); time.sleep(0.3)
        a = num(r"Hz, (-?\d+) mV rms", con.cmd("freq"), int)
        print(f"CV_CUT {cc}, CV_RES {r} ({fr:.2f} x threshold {thr_at(cc):.0f}): {a} mV rms "
              f"({'oscillates' if a and a > 34 else 'silent'})", flush=True)

# 4. VCA trim: the step as cal.c measures it (mean 100 ... 300 ms) and in steady state (400 ... 500 ms)
print("## VCA trim: opening step at VCAOUT with the stored trim", flush=True)


def vals(out):
    return [int(x, 16) for l in out.splitlines() if not l.startswith(("cap", "ok")) for x in l.split() if len(x) == 3]


con.cmd("cv res 0"); con.cmd("cv cut 3920"); con.cmd("pan 0")
for vca in (1000, 2000, 4095):
    con.cmd("cv vca 0"); time.sleep(1.0)
    b = vals(con.cmd("capcv 3 0 256 400", 4.0, 0.8))[4:]
    b = sum(b) / len(b)
    v = vals(con.cmd(f"capcv 3 {vca} 1280 400", 6.0, 1.0))
    w = sum(v[250:750]) / 500 - b
    s = sum(v[1000:1250]) / 250 - b
    pk = max(v[:250], key=lambda x: abs(x - b)) - b
    print(f"VCA 0 -> {vca}: 100-300 ms {w * 1.343:+.1f} mV, 400-500 ms {s * 1.343:+.1f} mV, "
          f"largest in the first 100 ms {pk * 1.343:+.1f} mV", flush=True)
con.cmd("cv vca 0")
con.close()

# 5. persistence
con = Console()
print("## after a reset\n" + con.cmd("cal show").strip() + "\n" + con.cmd("status").strip(), flush=True)

# 6. pan centre on the scope
s = scope.Scope()
for c in (":CHAN1:SCAL 0.2", ":CHAN2:SCAL 0.2", ":CHAN1:OFFS 0", ":CHAN2:OFFS 0", ":TIM:SCAL 0.02",
          ":TRIG:EDGE:SOUR CHAN2", ":TRIG:SWE AUTO", ":RUN"):
    s.write(c)


def lr():
    L = R = 0.0
    for _ in range(4):
        L += float(s.query(":MEAS:ITEM? VRMS,CHAN2"))
        R += float(s.query(":MEAS:ITEM? VRMS,CHAN1"))
        time.sleep(0.25)
    return L / 4 * 1e3, R / 4 * 1e3


con.cmd("cv cut 2000"); con.cmd("cv res 4095"); con.cmd("cv vca 3236")
stored = num(r"pan offset (-?\d+)", con.cmd("cal show"), int)
print("## pan centre (scope)", flush=True)
for off in (stored, 0):
    con.cmd(f"panoff {off}")
    m = {}
    for pan in (0, 128, 64):
        con.cmd(f"pan {pan}"); time.sleep(1.0); m[pan] = lr()
    g = m[0][0] / m[128][1]
    lc, rc = m[64]
    sh = rc * g / (lc + rc * g)
    print(f"offset {off:4d}: R share {sh:.4f}, steering offset {25.85 * math.log(sh / (1 - sh)):+.2f} mV "
          f"(gain L/R {20 * math.log10(g):+.2f} dB)", flush=True)
con.cmd(f"panoff {stored}")
con.close()
print("# done", time.strftime("%H:%M"), flush=True)
