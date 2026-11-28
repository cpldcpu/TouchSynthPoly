# Voice card calibration: strategy and validation

*[2026-11-28] Voice card 1, firmware `firmware/voice/cal.c` (record version 3). Report: section "Calibration"
(`docs/report/calibration.tex`). Data: `docs/results/cal/`; figure: `tools/cal_figures.py` →
`docs/figures/cal_validation.(pdf|png)`.*

Requirement F9 (design.md): each card calibrates itself through its audio loopback. This document describes what
the card calibrates, how, when and where the results go (part 1), and the measurements that show the strategy works
on card 1 (part 2).

## 1. Calibration strategy

### 1.1 What varies from card to card

| Quantity | Source of the spread | Effect without calibration | Calibrated |
|---|---|---|---|
| VCA control feedthrough | offset of the VCA's BC847BS pair (±2.4 mV at the pair input, S13) | a thump when the envelope opens: about ±245 mV at VCAOUT over the trim range, 2.7 mV at the default code 128 on card 1 | **trim** (CV channel 0) |
| Cutoff law (CV_CUT → Hz) | expo pair V_BE, the tail current reference, VREF; the 5 V core's ceiling | the cutoff off by a fixed ratio, the keyboard tracking off by a slope; the tables are still rev 0.1's | **cut** (7 knots) |
| Resonance threshold | ladder gain, the INA and the resonance VCA | patch resonance 200 (the self-oscillation onset by convention) sings or stays dead | **res** (3 points) |
| Pan centre | the pan network: the 3.3 V LDO against VREF | the centre off by −1.2 mV of steering (R share 0.488 instead of 0.5 on card 1) | **pan** (offset) |
| Oscillator pitch | the HSI clock | — | not here: HSITRIM against SYNC (bus.md), digital oscillators |
| Dual-PWM weight | the 1.33 MΩ low-byte resistor | — | not fitted on card 1 (spec.md 3.5) |

### 1.2 Measurement principle

The only analog input is the loopback: PC4 (ADC A2) sees VCAOUT, the left difference amplifier's output, through
10k / 15k (one count = 1.343 mV at VCAOUT). The capture shares its RAM with the DAC ring buffer, so every routine
runs with the DAC stopped and the engine paused (`synth_manual`). Pan is set hard left, so L carries the whole VCA
output.

No external signal is needed. **The filter itself is the test oscillator**: at full resonance the ladder
self-oscillates at its pole frequency, a clean sine of 0.7–0.8 V_pp at VCAOUT. For four equal poles, the −3 dB cutoff
of the non-resonant response lies at √(2^¼ − 1) = 0.435 of the pole frequency, so **K = 2.2985** converts a measured
self-oscillation frequency into the engine's −3 dB cutoff. The frequency is counted from interpolated rising crossings
of the mean, with hysteresis (an eighth of the peak-to-peak) over 25.6 ms at 20 µs. Below 600 Hz the card captures
again over 77 ms at 60 µs. The rms is taken over whole periods.

### 1.3 The four routines

All four run in the order below (`cal` or `cal 15`); each can also run alone (bit mask 1, 2, 4, 8).

1. **VCA trim (1).** With no signal (CV_RES 0, filter open), the step at VCAOUT when the VCA opens (CV_VCA 0 → 4095)
   is linear in the trim code (card 1: −1.95 mV per code). It is measured at codes 64 and 192, the null is
   interpolated, and the residual is measured at the null. The step is **the mean over 100–305 ms after the opening**,
   against a closed-VCA baseline averaged over one mains period (20 ms). The window matters: the opening also has a
   transient of its own, independent of the trim (section 2.4).
2. **Cutoff law (2).** The self-oscillation frequency is measured at CV_CUT 800, 1200 … 3200 (seven knots, 80 ms
   settling each, two readings within 0.5 % or the median of three). Each knot stores (code, −3 dB cutoff in 1/256
   octave above 16 Hz). The engine interpolates linearly in log frequency between knots and extends the first
   segment downward. **Ceiling detection:** a segment that rises less than 40 % of the median segment ends the law,
   and the engine holds the last knot below it instead of driving the filter into the flat region. A check point at
   CV_CUT 2200 is measured against the interpolation and stored (`cut_chk`).
3. **Resonance threshold (4).** CV_RES is bisected to 8 codes for the smallest value that self-oscillates (rms
   > 34 mV) within 150 ms of starting from silence. This runs at CV_CUT 2000 over 1000–4095, then at 1200 and 2800
   over ±640 codes around the first result. The engine maps patch resonance 200 to the threshold, interpolated
   linearly in CV_CUT at the code it has just set (`cal_res_code`).
4. **Pan centre (8).** The rms at the centre is compared with the rms at hard left (twice, averaged), and the R share
   is converted into a duty offset with `PAN_CAL_K` (1428 units per unit share). This repeats up to three times until
   the correction is within ±2 units (1/4096 duty; the pan PWM is dithered to 1/32 step, spec.md).

### 1.4 When it runs, how long it takes, what is heard

- **Triggers:**
  - The console `cal [mask]`, which runs and stores.
  - The bus **CALIBRATE** (0x31, timed, payload: the mask; 0 or missing means all). The main loop runs it and stores
    it. Meanwhile STATUS shows *busy* (flag bit 2); after a complete run it shows *calibrated* (bit 1).
  - **It does not run at power-up.** The stored record is loaded and applied instead. The controller decides when to
    calibrate (after warm-up, on request, after a temperature change), because calibration is audible.
- **Duration:** 12.9–13.0 s for all four on card 1, about half of it (by estimate) in the resonance bisections (3 × about 10 steps
  of 190 ms). By estimate from the step counts, the trim takes about 1.4 s, the cutoff law about 1.7 s and the pan
  about 0.5 s.
- **Audibility:** the routines drive the filter into self-oscillation and open the VCA. **The voice sounds** (tones
  from 180 Hz to 9 kHz, at about the level of a note) **on its line out**. The backplane has no per-slot mute, so the
  controller should calibrate only while the instrument is silent (start-up with the master volume down, or on user
  request).
- **No external loopback is needed.** The only external dependency is the supply: the cutoff ceiling depends on the
  analog rail (section 2.2), so calibrate at the operating supply (backplane, not the programmer).

### 1.5 Storage and use

The record (`cal_t`, 56 bytes, `firmware/voice/cal.h`) lives in the last 256-byte flash page, 0x0800F700. It is
written with the V006's fast page erase and program and verified after writing. The write is refused if the program
image reaches the page (the TUNES build ends at 0xDA1C). At start-up `cal_init` checks the magic (0xCA1B), the
version (3) and a 16-bit checksum (rotate-left-and-add from 0x5A5A). A blank or older record means defaults: trim
128, pan offset 0, rev 0.1's cutoff table and `RES_THR_CODE`.

| Field | Type | Meaning |
|---|---|---|
| magic, version, valid | u16, u8, u8 | 0xCA1B, 3, the routines in force (bit mask) |
| trim, trim_res | u8, i8 | trim code; residual step after the trim, 0.1 mV |
| pan | i16 | pan centre offset, 1/4096 duty |
| res_thr | u16 | resonance threshold at CV_CUT 2000 |
| cut_n, pad, cut_chk, cut_top | u8, u8, i16, u16 | knots in force; check point error (0.1 cent); highest self-oscillation frequency (Hz) |
| cut_u[7], cut_c[7] | i16, u16 | knots: −3 dB cutoff (1/256 octave above 16 Hz), CV_CUT code |
| res_lo, res_hi | u16, u16 | resonance threshold at CV_CUT 1200 and 2800 |
| spare, ms, runs, sum | u16 ×4 | —, duration of the last run, runs since the first write, checksum |

The bus **CAL_DATA** (0x82) reply carries block 0 followed by the record (57 of the 64 bytes the card's TX buffer
allows). The controller can keep it by chip ID (bus.md).

### 1.6 What the strategy does not cover

- **The R channel.** The loopback sees L only. The pan calibration assumes equal L and R gain after the steering;
  card 1's R is 0.42 dB quieter at hard pan (output-path tolerances), which the centre calibration does not see. Fitting
  the option **R99** (10k, R into the loopback, L + R summed at PC4) would let the card also measure R at hard right
  and calibrate the L/R gain.
- **Temperature drift** of the expo converter (about 0.33 %/K of the octave scale for an uncompensated pair):
  recalibrate warm, or on request.
- **The cutoff ceiling** itself (section 2.2) is a hardware limit; calibration only stops the engine from running
  into it.

## 2. Validation of the calibration strategy

`tools/cal_validate.py` runs on the lab PC (console through minichlink, the scope for the pan). It runs three full
calibrations, then checks each result **with a measurement independent of the one that produced it**:

- the cutoff law at 16 target cutoffs;
- the resonance threshold at cutoffs between and beyond the calibration points, plus the 95 % / 105 % margins;
- the trim step at three VCA levels, in steady state;
- persistence across a reset;
- the pan centre on the scope, L and R.

Logs: `docs/results/cal/cal_validate.log` (final version) and `cal_validate_v2.log` (the first version, whose findings
led to the changes in 2.6). Card 1 at programmer power, 2026-11-28.

![calibration validation](figures/cal_validation.png)

*(a) Cutoff law: dense sweep, knots, the engine's law, and a straight line through three points. (b) Cutoff error in
cent. (c) Resonance threshold against CV_CUT. (d) The VCA opening step at three trim codes, with the averaging
window.*

### 2.1 Repeatability (three runs)

| Result | Run 1 | Run 2 | Run 3 |
|---|---|---|---|
| Trim code (residual) | 132 (−1.1 mV) | 132 (−1.2 mV) | 132 (−1.1 mV) |
| Knots in force, ceiling | 6, 8945 Hz | 6, 8944 Hz | 6, 8951 Hz |
| Knots (1/256 octave) | 590 861 1133 1404 1671 1931 | identical | identical |
| Check point CV_CUT 2200 | +3.5 cent | +3.6 cent | +3.8 cent |
| Resonance threshold 1200 / 2000 / 2800 | 2586 / 2459 / 2251 | 2592 / 2465 / 2252 | 2587 / 2465 / 2252 |
| Pan offset | 16 | 16 | 15 |
| Duration | 12951 ms | 12964 ms | 12946 ms |

The knots repeat to the unit (1/256 octave = 4.7 cent), the thresholds to 6 codes (less than one bisection step),
and the pan to 1 unit (0.07 % of the R share).

### 2.2 Cutoff law

The −3 dB cutoff was set through the stored law (`cutf <Hz>`). The self-oscillation was then measured and compared
with K × target (Figure (b), filled dots):

| Target | 50 | 70 | 100 | 150 | 200 | 300 | 400 | 600 | 800 | 1200 | 1600 | 2000 | 2500 | 3000 Hz |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| Error, cent | +11.6 | +5.4 | −1.1 | +3.1 | +2.3 | +2.1 | +2.4 | +2.5 | +1.5 | +5.5 | +3.8 | +5.3 | +7.8 | −8.7 |

- From 70 Hz to 3 kHz (5.4 octaves) the law holds to **±9 cent**, and to ±6 cent up to 2 kHz.
- One CV_CUT code is 3.2 cent, so this is within three codes. The capture itself repeats to about 1 cent.
- 50 Hz lies below the first knot (the extended first segment) and is +11.6 cent off.
- The errors lean positive by 2–5 cent: the law is a chord between knots on a slightly concave curve.
- **Above 3 kHz the engine holds** CV_CUT 2800 (the last knot below the ceiling), so 3.5 and 5 kHz come out at
  2.98 kHz, as intended.

The dense sweep from an earlier session (16 codes, 600–3600) shows why the law needs knots and a ceiling (Figure (a),
(b)):

- **The curve bends.** A straight line through 800 / 1600 / 2400 is within 10 cent up to 2400, then −23 cent at 2600
  and −53 cent at 2800 as the expo current approaches the ceiling. The first firmware version (a line through three
  points) missed the law by 24 cent at its check point.
- **The ceiling.** Above CV_CUT 3000 the self-oscillation stays at 8.85–9.09 kHz (about 3.9 kHz −3 dB). The scope
  confirmed this at CV_RES 4095 and 2700, so it is the filter, not the loopback's 50 kHz sampling. The likely cause is
  the analog rail at programmer power: 5 V through a B5819W gives about 4.4 V, and S10 predicts expo saturation below
  4.3 V. **To check: VA at its test point, and the ceiling again on the backplane's 5 V.**
- **The piecewise law** reproduces the sweep's points between the knots to −1 … −10 cent. This includes the drift
  between the two sessions; the largest error is in the bend at 2600.

### 2.3 Resonance threshold

Re-measured with `resthr` between and beyond the calibration points, against the engine's interpolation (Figure (c)):

| CV_CUT | 1000 | 1200 | 1600 | 2000 | 2400 | 2800 | 3000 |
|---|---|---|---|---|---|---|---|
| Measured threshold | 2646 | (2587) | 2525 | (2465) | 2380 | (2252) | 2187 |
| Interpolated | 2618 | — | 2526 | — | 2358 | — | 2199 |
| Difference | +1.1 % | | 0.0 % | | +0.9 % | | −0.5 % |
| At 95 % of the interpolation | silent | silent | silent | silent | silent | silent | silent |
| At 105 % | oscillates | oscillates | oscillates | oscillates | oscillates | oscillates | oscillates |

- The threshold falls by 17 % from CV_CUT 1000 to 3000.
- The first version stored one value, measured at 2000. With it, the filter already **sang at 95 % at CV_CUT 2800**
  (102 mV rms).
- With three points the interpolation is within 1.1 % from 1000 to 3000. Patch resonance 190 stays silent and 210
  oscillates everywhere in that range.

### 2.4 VCA trim

At the stored trim the opening step was measured as the calibration sees it (100–300 ms) and in steady state
(400–500 ms):

| VCA 0 → | 1000 | 2000 | 4095 |
|---|---|---|---|
| Mean 100–300 ms | −0.3 mV | −0.5 mV | −0.6 mV |
| Mean 400–500 ms | −0.5 mV | −1.4 mV | −3.0 mV |
| Largest in the first 100 ms | −8.9 mV | −11.7 mV | −15.8 mV |

- **Before the fix** (first version, which read the step 40 ms after the opening), the steady state was **+2.7 /
  +5.4 / +10.7 mV**.
- **Figure (d) explains why.** The trim lever (the difference between trim 64 and 192) settles within 10 ms and stays
  flat. The opening itself has a trim-independent transient: about +15 mV at 10 ms, −6 mV at 40 ms, +9 mV at 150 ms,
  then a slow settling of a few mV. A reading at 40 ms nulls the dip of that transient, which leaves the steady state
  about 12 mV high (6–7 codes).
- Averaging over 100–300 ms moved the null from 125 to 132 and brought the steady state to within 3 mV.
- **What the trim cannot remove** is the remaining transient of 9–16 mV in the first tens of milliseconds. It scales
  with the VCA level and lies under the attack of a note, which masks it. Its origin is open: candidates are the
  CV_VCA PWM filter's step response and the second-order trim network.

### 2.5 Persistence and the pan centre

- **Persistence.** After a reset (a new console session), `cal show` printed the record of the last run unchanged:
  runs 5, checksum valid. `status` showed the trim (132) and the pan offset (15) applied at start-up.
- **Pan centre (scope, L and R rms at the centre and at the hard positions):**
  - with the stored offset 15: R share 0.4980, a steering offset of −0.21 mV;
  - with the offset removed: 0.4884, −1.20 mV.
- The calibration removes 83 % of the centre error. The rest is the L/R gain difference (+0.42 dB, see 1.6).

### 2.6 What the validation changed

The first complete version (`cal_validate_v2.log`) passed its own checks but failed four of the independent ones:

| Finding | Change |
|---|---|
| One knot read 242 Hz instead of 181 Hz (one run in three; crossing noise with only 4.6 periods in the window) | crossings with hysteresis; below 600 Hz a 77 ms capture; two readings within 0.5 % or the median of three |
| Trim null at the 40 ms dip of the opening transient: +10.7 mV in steady state | step averaged over 100–305 ms, baseline over one mains period |
| One resonance threshold: oscillation at 95 % above CV_CUT 2800 | three points (1200 / 2000 / 2800), interpolated at the CV_CUT in use |
| 50 Hz target: no frequency (too few periods) | the slow capture (above) |

These changes cost 7 s of calibration time (5.6–5.9 s before, 12.9–13.0 s now), almost all of it in the two
additional threshold bisections.

### 2.7 Bus path (not yet tested)

CALIBRATE, STATUS busy / calibrated and CAL_DATA are implemented. `tools/bustest.py cal` checks them, including the
record's checksum (`buslib.Bench.cal_data`). The test needs the V203 bench controller connected and the card built
with `make BOARD=card BUS_TX_PP=1`. The Python record parser and checksum were checked against the record read from
card 1's flash (`peek`). Open questions for that test: whether the flash page write (a few ms with the core stalled)
costs a tick or a frame slip, and how long the controller has to poll.

### 2.8 Verdict

On card 1 the loopback calibration is **repeatable** and **independently confirmed** for all four quantities:

| Quantity | Result |
|---|---|
| Cutoff | ±9 cent, 70 Hz–3 kHz |
| Resonance onset | within ±5 % at all cutoffs |
| VCA thump | ≤ 3 mV in steady state (2.7–10.7 mV before) |
| Pan centre | −0.2 mV steering offset (−1.2 mV before) |

The cost is 13 s of audible test tones, which the controller must schedule while the instrument is silent.

Open:
- the cutoff ceiling at programmer power (measure VA);
- the bus test;
- the L/R gain (R99);
- the opening transient;
- calibration on the backplane supply and warm.
