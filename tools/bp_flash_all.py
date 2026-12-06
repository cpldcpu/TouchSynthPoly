#!/usr/bin/env python3
"""Flash the card firmware into every slot through the backplane and re-enumerate (lab PC; bench_ctrl make BP=1).

    python3 bp_flash_all.py card.bin [--slots 1-8] [--port <CDC>]

Per slot: 'W' slot (SWIO bridge), minichlink -w ... flash -b, read back, compare. Then 'n' (all slots) and the
status line: every card enumerated again. The calibration record lives outside the image and survives.
"""
import argparse, os, sys, time

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import buslib  # noqa: E402
from card_bringup import PORT, select, mcl_wrapper, run  # noqa: E402


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("bin")
    ap.add_argument("--slots", default="1-8")
    ap.add_argument("--port", default=PORT)
    a = ap.parse_args()
    lo, hi = (int(x) for x in a.slots.split("-")) if "-" in a.slots else (int(a.slots), int(a.slots))
    mcl = mcl_wrapper(a.port)
    img = open(a.bin, "rb").read()
    bad = []
    for slot in range(lo, hi + 1):
        t = time.time()
        if not select(a.port, slot):
            sys.exit("no backplane on " + a.port)
        ok = False
        for attempt in range(2):
            run([mcl, "-w", a.bin, "flash", "-b"], timeout=240)
            run([mcl, "-r", "/tmp/flash_all_rb.bin", "flash", str(len(img)), "-b"], timeout=120)
            ok = os.path.exists("/tmp/flash_all_rb.bin") and open("/tmp/flash_all_rb.bin", "rb").read() == img
            if ok:
                break
        print(f"slot {slot}: {'PASS' if ok else 'FAIL'} ({len(img)} B, {time.time() - t:.1f} s)", flush=True)
        if not ok:
            bad.append(slot)
    select(a.port, 1)
    b = buslib.Bench(a.port)
    b.enumerate()
    time.sleep(5)
    st = b.status()
    print("after 'n': cards", st["cards"], "hellos", st.get("hellos"), "rx_crc", st.get("rx_crc"))
    if bad or st["cards"] != 255:
        sys.exit(f"FAIL: slots {bad}, cards {st['cards']}")
    print("RESULT PASS")


if __name__ == "__main__":
    main()
