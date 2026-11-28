"""VCA opening step at VCAOUT (loopback, 400 us samples, 512 ms) at trim 64 / stored / 192: docs/results/cal/trim_step.csv"""
import os, pty, subprocess, time, sys, re
os.chdir(os.path.expanduser("~/Agents/07_TouchSynth")); sys.path.insert(0, ".")
import synthtest as T
m, sl = pty.openpty()
p = subprocess.Popen([T.DEFAULT_MCL, "-T"], stdin=sl, stdout=subprocess.PIPE, stderr=subprocess.STDOUT); os.close(sl)
T.collect(p, 4.0, 1.0)
def cmd(c, w=2.0, i=0.4):
    os.write(m, (c + "\n").encode()); return T.collect(p, w, i)
def vals(out):
    return [int(x, 16) for l in out.splitlines() if not l.startswith(("cap", "ok")) for x in l.split() if len(x) == 3]
stored = int(re.search(r"trim (\d+)", cmd("cal show")).group(1))
cmd("pan 0"); cmd("cv cut 3920"); cmd("cv res 0")
cols = {}
for trim in (64, stored, 192):
    cmd(f"trim {trim}"); cmd("cv vca 0"); time.sleep(1.5)
    b = vals(cmd("capcv 3 0 256 400", 4.0, 0.8))[4:]
    b = sum(b) / len(b)
    v = vals(cmd("capcv 3 4095 1280 400", 6.0, 1.0))
    cols[trim] = [(x - b) * 1.343 for x in v]
    cmd("cv vca 0")
cmd(f"trim {stored}")
p.terminate()
ks = list(cols)
print("t_ms," + ",".join(f"trim{k}_mV" for k in ks))
for i in range(1280):
    print(f"{i * 0.4:.1f}," + ",".join(f"{cols[k][i]:.2f}" for k in ks))
