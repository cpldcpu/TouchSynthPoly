#!/usr/bin/env python3
"""Bring-up of a newly assembled voice card in a backplane slot (lab PC; docs/card_bringup.md).

The backplane runs bench_ctrl (make BP=1); everything goes through its USB CDC port: the SWIO bridge ('W' slot) for
flashing and the card's console, NRST through the 74HC595 ('N'), the voice bus. Steps, each PASS / FAIL:

  1 chip       SWIO: CH32V006 detected, UID, read protection off
  2 flash      the card firmware (make BOARD=card) written and read back identical (skip: --no-flash)
  3 pins       console `pins`: opens and shorts of the hand-soldered MCU (pintest.c)
  4 rest       loopback at rest (VCAOUT about VREF 2.5 V)
  5 filter     self-oscillation at CV_CUT 1500 / 2000 / 2500: frequency rises about x2.5 per 500 codes, amplitude
  6 pan        self-oscillation level at the loopback (L) at pan 0 against pan 128: steering works
  7 cal        the loopback calibration (`cal`, about 13 s), the record valid (skip: --no-cal)
  8 bus        NRST through the 74HC595, enumeration: HELLO with the UID, STATUS synced, no errors in 5 s
  9 leds       the card's LEDs on / off (look at them; --leds-wait seconds each)

    python3 card_bringup.py <slot> [--bin card.bin] [--no-flash] [--no-cal] [--log docs/results/cards]

Writes <log>/<uid>.log with the whole session. Does not touch the other slots (only 'N' on this slot).
"""
import argparse, os, re, subprocess, sys, time
import serial

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import buslib  # noqa: E402

PORT = "/dev/serial/by-id/usb-TouchSynth_TouchSynth_Poly_7CA5ABCDE6CBBE59-if02"
MCL = os.path.join(HERE, "ch32fun", "minichlink", "minichlink")
log_lines = []


def say(s=""):
    print(s, flush=True)
    log_lines.append(s)


def select(port, slot):
    s = serial.Serial(port, 115200, timeout=1)
    time.sleep(0.2)
    s.reset_input_buffer()
    s.write(b"W" + bytes([slot]))
    ok = s.read(1) == b"+"
    s.close()
    return ok


def mcl_wrapper(port):
    path = "/tmp/mcl_bringup.sh"
    with open(path, "w") as f:
        f.write(f'#!/bin/sh\nexec {MCL} -C ardulink -c {port} "$@"\n')
    os.chmod(path, 0o755)
    return path


def run(cmd, timeout=180):
    p = subprocess.run(cmd, capture_output=True, text=True, timeout=timeout)
    return p.stdout + p.stderr


def console(mcl, *cmds, wait=6, idle=1.5):
    out = run([sys.executable, os.path.join(HERE, "synthtest.py"), "--mcl", mcl, "--wait", str(wait), "--idle",
               str(idle), *cmds], timeout=60 + 30 * len(cmds))
    for l in out.splitlines():
        log_lines.append("    " + l)
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("slot", type=int)
    ap.add_argument("--port", default=PORT)
    ap.add_argument("--bin", default=os.path.join(HERE, "card_pins.bin"))
    ap.add_argument("--no-flash", action="store_true")
    ap.add_argument("--no-cal", action="store_true")
    ap.add_argument("--leds-wait", type=float, default=0)
    ap.add_argument("--log", default=os.path.join(HERE, "cards"))
    a = ap.parse_args()
    res = {}
    mcl = mcl_wrapper(a.port)
    say(f"card bring-up, slot {a.slot}, {time.strftime('%Y-%m-%d %H:%M')}")
    if not select(a.port, a.slot):
        sys.exit("no backplane on " + a.port)

    # 1 chip
    out = run([mcl, "-i", "-b"], timeout=30)
    u1 = re.search(r"UNIID1: ([0-9a-f]{8})", out)
    u2 = re.search(r"UNIID2: ([0-9a-f]{8})", out)
    uid = f"{u1.group(1)}-{u2.group(1)}" if u1 and u2 else None
    rp = re.search(r"Read protection: (\w+)", out)
    res["chip"] = bool(uid) and (rp is None or rp.group(1) == "disabled")
    say(f"1 chip    {'PASS' if res['chip'] else 'FAIL'}  uid {uid}, read protection {rp.group(1) if rp else '?'}")
    if not uid:
        say(out.strip()[-400:])
        sys.exit(1)

    # 2 flash
    if a.no_flash:
        say("2 flash   skipped")
    else:
        t0 = time.time()
        w = run([mcl, "-w", a.bin, "flash", "-b"], timeout=240)
        n = os.path.getsize(a.bin)
        run([mcl, "-r", "/tmp/bringup_rb.bin", "flash", str(n), "-b"], timeout=120)
        same = open(a.bin, "rb").read() == open("/tmp/bringup_rb.bin", "rb").read()
        res["flash"] = "Image written" in w and same
        say(f"2 flash   {'PASS' if res['flash'] else 'FAIL'}  {os.path.basename(a.bin)} {n} B, "
            f"{time.time() - t0:.1f} s, read back {'identical' if same else 'DIFFERENT'}")

    # 3 pins
    out = console(mcl, "id", "pins", wait=25, idle=3)
    m = re.search(r"pins: (\d+) load errors, (\d+) shorts: (\w+)", out)
    res["pins"] = bool(m) and m.group(3) == "PASS"
    say(f"3 pins    {'PASS' if res['pins'] else 'FAIL'}  " + (m.group(0) if m else "no result"))
    for l in out.splitlines():
        if re.search(r"OPEN|STUCK|SHORT|TOO |LOADED|rises|FAIL", l) and not l.startswith("pins:"):
            say("          " + l.strip())

    # 4 rest, 5 filter, 6 pan (manual CVs, no DAC)
    out = console(mcl, "preset 0", "adc 2", "cv res 4095", "cv vca 3236",
                  "cv cut 1500", "wait 300", "freq", "cv cut 2000", "wait 300", "freq", "cv cut 2500", "wait 300",
                  "freq", "cv cut 2000", "pan 0", "wait 400", "freq", "pan 128", "wait 400", "freq", "pan 64",
                  "cv vca 0", "auto", wait=5)
    rest = re.search(r"adc 2 mean (\d+)", out)
    rv = int(rest.group(1)) * 1.343e-3 if rest else 0
    res["rest"] = 2.3 < rv < 2.7
    say(f"4 rest    {'PASS' if res['rest'] else 'FAIL'}  VCAOUT {rv:.3f} V (VREF 2.5 V)")
    fr = [(float(f), float(r)) for f, r in re.findall(r"freq ([\d.]+) Hz, (-?\d+) mV rms", out)]
    if len(fr) >= 5:
        f15, f20, f25, pl, pr = fr[0], fr[1], fr[2], fr[3], fr[4]
        r1, r2 = f20[0] / max(f15[0], 1), f25[0] / max(f20[0], 1)
        amp = min(f15[1], f20[1], f25[1])
        res["filter"] = 1.8 < r1 < 3.5 and 1.8 < r2 < 3.5 and amp > 100
        say(f"5 filter  {'PASS' if res['filter'] else 'FAIL'}  self-oscillation {f15[0]:.0f} / {f20[0]:.0f} / "
            f"{f25[0]:.0f} Hz at CV_CUT 1500 / 2000 / 2500 (x{r1:.2f}, x{r2:.2f} per 500 codes), "
            f"{f15[1]:.0f} / {f20[1]:.0f} / {f25[1]:.0f} mV rms")
        res["pan"] = pl[1] > 1.5 * max(pr[1], 1) and pl[1] > 100
        say(f"6 pan     {'PASS' if res['pan'] else 'FAIL'}  loopback (L) {pl[1]:.0f} mV rms at pan 0 (left), "
            f"{pr[1]:.0f} mV rms at pan 128 (right)")
    else:
        res["filter"] = res["pan"] = False
        say("5 filter  FAIL  no self-oscillation readings")
        say("6 pan     FAIL  (needs the self-oscillation)")

    # 7 cal
    if a.no_cal:
        say("7 cal     skipped")
    else:
        out = console(mcl, "cal", wait=40, idle=20)        # about 13 s, partly silent (the bisection)
        out += console(mcl, "cal show", wait=5)
        v = re.search(r"cal valid ([0-9a-f]+)", out)
        res["cal"] = bool(v) and v.group(1) == "f"
        say(f"7 cal     {'PASS' if res['cal'] else 'FAIL'}  record valid {v.group(1) if v else '?'} "
            f"(f = trim, cutoff, resonance, pan)")
        for l in out.splitlines():
            if l.startswith(("cal trim", "cal cut")):
                say("          " + l.strip())

    # 8 bus: reset through the 595, enumeration of this slot
    b = buslib.Bench(a.port)
    b.s.write(b"W" + bytes([a.slot]))
    b._plus()
    for tries in range(1, 4):                              # right after a console session the first reset can be
        b.s.write(b"N\x0a")                                # lost (the debug link still holds the card): retry
        b._plus()
        time.sleep(1.0)
        st = b.status()
        on = (int(st["cards"]) >> (a.slot - 1)) & 1
        if on:
            break
    if not on:                                             # seen once after the calibration (2026-11-28): the card
        console(mcl, "id", wait=3)                         # did not boot after NRST until a fresh console session
        b.s.write(b"W" + bytes([a.slot]))
        b._plus()
        b.s.write(b"N\x0a")
        b._plus()
        for _ in range(10):                                # 'N' also walks the unknown slots (about 0.4 s each)
            time.sleep(0.5)
            st = b.status()
            if st["enum"] == 3:
                break
        on = (int(st["cards"]) >> (a.slot - 1)) & 1
        tries += 1
    log_lines.append(f"    enumerated after {tries} reset(s)")
    time.sleep(0.5)                                        # CONFIG and the patch go out first

    def retry(f, n=4):
        for _ in range(n):
            try:
                v = f()
            except (IOError, KeyError, TypeError):
                v = None
            if v:
                return v
            time.sleep(0.3)
        return None
    h = retry(b.hello) if on else None
    s = retry(b.card_status) if on else None
    c0 = retry(b.counters) if on else None
    time.sleep(5)
    c1 = retry(b.counters) if on else None
    bad = {k: c1[k] - c0[k] for k in ("crc", "framing", "slips", "glitches", "late_ticks", "underruns")
           if c1 and c1[k] != c0[k]} if on else {}
    res["bus"] = bool(on and h and h["uid"] == uid and s and s["state"] == "synced" and not bad)
    say(f"8 bus     {'PASS' if res['bus'] else 'FAIL'}  enumerated {bool(on)}, HELLO uid "
        f"{h['uid'] if h else None}, state {s['state'] if s else None}, hsitrim {s['hsitrim'] if s else None}, "
        f"errors in 5 s {bad or 'none'}")

    # 9 leds (by eye)
    if a.leds_wait:
        console(mcl, "leds 3", f"wait {int(a.leds_wait * 1000)}", "leds 0", wait=a.leds_wait + 3)
        say(f"9 leds    LOOK  both LEDs on for {a.leds_wait:.0f} s, then off")
    else:
        say("9 leds    skipped (--leds-wait 3 to switch them on for a look)")
    fails = [k for k, v in res.items() if not v]
    say(f"card {uid}: {'PASS' if not fails else 'FAIL: ' + ', '.join(fails)}")
    os.makedirs(a.log, exist_ok=True)
    path = os.path.join(a.log, f"{uid}.log")
    with open(path, "a") as f:
        f.write("\n".join(log_lines) + "\n\n")
    print("log:", path)
    if a.leds_wait:                                        # a console session restarts the card: enumerate it again,
        b.close()                                          # on a fresh port (the console shared it meanwhile; the old
        try:                                               # handle lost its '+' three times on 2026-11-29)
            b = buslib.Bench(a.port)
            b.s.write(b"W" + bytes([a.slot]))
            b._plus()
            b.s.write(b"N\x0a")
            b._plus()
        except IOError as e:
            print("re-enumeration after the LED check failed:", e, "- run 'N' for this slot by hand")


if __name__ == "__main__":
    main()
