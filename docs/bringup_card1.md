# Voice card 1: bring-up

First voice card (rev 0.1, silkscreen 2026-10-20) on the bench, 2026-11-28. This is the start of verification step
V2 ([design.md](design.md) section 6): one card at 5 V, powered and programmed by a WCH-LinkE, played from the SWIO
console, line out L and R on the oscilloscope. The bus, the backplane and the bench controller were not connected.
The same results are in the design report ([report/touchsynth_poly_report.pdf](report/touchsynth_poly_report.pdf),
section Verification).

![Voice card 1 on the bench](figures/card1_photo.jpg)

*Voice card 1 on the bench: the WCH-LinkE on the SWIO header (back left, the power LED lit), the oscilloscope on the
line out L, R, GND (right). The 2 × 8 bus header is not fitted.*

## Summary

| Area | Result | Verdict |
|---|---|---|
| MCU, programming | CH32V006 (62 KB) answers over SWIO, read protection off; flash was blank; card firmware flashed | pass |
| Firmware start-up | standalone on SysTick (no SYNC), control tick 1 kHz, stack 584 B free (712 B after the slimming) | pass |
| Reference and output stage | VCAOUT at rest 2.467 V (design: VREF 2.5 V, −1.3 %), loopback noise 0.6 ADC counts rms | pass |
| Filter: expo converter, ladder, resonance | self-oscillation at 657 / 1643 / 4055 Hz for CV_CUT 1500 / 2000 / 2500 (×2.5 per 500 codes, exponential), 0.72–0.79 Vpp at VCAOUT | pass |
| VCA trim | linear, −1.91 mV per code at VCAOUT (S13: −1.56), ±245 mV over the range, null at code 130 | pass |
| VCA thump | 2.7 mV at the default trim 128 (VCA 0 → full, no signal) | pass |
| DAC path to the line out | 220 Hz DAC saw, filter open: clean, 1.58 Vpp | pass |
| Stereo pan | steers fully both ways; the firmware did not drive PC5, and the first pan firmware steered the wrong way (both fixed, section 5) | pass after the fixes |
| Pan law | R share as targeted (within the scope's floor at the ends); sum of the powers −0.34 … +0.10 dB re centre; centre −2.9 dB re hard pan | pass |
| L/R balance | L 0.25–0.42 dB louder at hard pan (output-path tolerances); at the centre a steering offset of −1.2 mV (pan network tolerances, mostly the 3.3 V LDO against VREF), −0.2 mV after the loopback calibration (section 5) | pass |
| DAC carrier at the line out (P3) | no line near 187.5 kHz above the measurement floor of 0.05 mV rms (< −88 dB re 2 V peak; target ≤ −70 dB) | pass |
| Model comparison | six test tunes: notes, filter sweeps and partials as in the model; the card 4.2–4.7 dB louder (S13 expects +2.5 dB) | pass, level open |
| Supply current, THD, noise, supply rejection, dual PWM, bus | not measured | open |

![Bring-up measurements](figures/card1_bringup.png)

*(a) Line out L and R with the pan pin floating (firmware before the pan): the 220 Hz DAC saw is almost all on the
right. (b) The filter self-oscillating, seen through the audio loopback (VCAOUT, the left output, pan hard left), at
three cutoff codes. (c) Pan law: right share of the output amplitude against the pan setting, measured and target,
and the sum of the powers re centre. (d) VCA trim: the step at VCAOUT when the VCA opens without a signal, against
the trim code (null at code 130), and the slope S13 predicts.*

## 1. Set-up

- **Card:** rev 0.1 as assembled by JLCPCB; the CH32V006F8P7 hand-soldered. Bus header (2 × 8) not fitted; line out
  pins L, R, GND fitted.
- **Assembly options (DNP as designed):** R22 (external clock), R23–R25 (self-test dividers), R28 / R29 (dual-PWM
  low byte), R99 (R channel into the loopback), C17 (NRST filter).
- **Parts lost during soldering, left off (test card):** R17 (100 kΩ pull-up on RX_IN; the firmware enables the
  MCU's own pull-up on that pin) and C16 (1 µF bulk capacitor on +3V3 next to the MCU; C15 100 nF and the regulator's
  output capacitor C5 remain). Fit both on the next cards.
- **Power and programming:** WCH-LinkE (serial DA128F065EED) on the SWIO header, 5 V from the programmer. The supply
  current was not measured.
- **Instruments:** Rigol MSO5074 on the line out: **CH1 on R, CH2 on L** (the leads were crossed; found through the
  loopback, section 5). The card's own loopback ADC (PC4 sees VCAOUT, the left output, through 10k / 15k: one count
  = 1.34 mV at VCAOUT). Two webcams on the lab PC for checks of the bench.
- **Tools:** `minichlink`, `tools/synthtest.py` (console from a script), `tools/scope.py`; the raw logs are in
  `docs/results/card1/` (its README marks the logs taken with the crossed leads), the figure from
  `tools/card1_figures.py`.

## 2. MCU and firmware

`minichlink -i` found the CH32V006 (part type 00-63-06-20, 62 KB flash, read protection disabled); the first 1 KB of
flash read all 0xFF. The card build (`make BOARD=card`) was flashed directly with the LinkE. With no SYNC edge it
runs standalone on SysTick as designed (bus.md section 6). Console: `id` → `touchsynth 0.2 CH32V006 dac single`;
`dac` with a DSP patch: renders without overruns.

## 3. Analog core through the loopback

The loopback (`cap`, `capcv`, `adc`; the DAC must be off, since it shares the capture buffer) sees VCAOUT, the left
difference amplifier's output. The figures below were taken with the pan hard left, so the loopback sees the whole
VCA output (`docs/results/card1/console_loopback_left.txt`).

- **Rest level:** 2.467 V at VCAOUT (design: VREF = 2.5 V). The ADC measures against the 3.3 V LDO (±2 %), so the
  1.3 % is within the tolerances of the CJ431 and the regulator. Noise 0.6 counts rms (0.8 mV).
- **Self-oscillation** (CV_RES 4095, CV_VCA 3236, no input): 657 Hz at CV_CUT 1500, 1643 Hz at 2000, 4055 Hz at
  2500, a factor of 2.50 and 2.47 per 500 codes (1.32 and 1.30 octaves): the expo converter tracks exponentially.
  Amplitude 0.72–0.79 Vpp at VCAOUT, a clean sine.
- **VCA trim and thump:** with no signal, the VCA opened from CV 0 to 4095 at each trim code from 0 to 255 in steps of
  32. The step at VCAOUT falls linearly from +247 mV at code 0 to −239 mV at 255: −1.91 mV per code, crossing zero at
  code 130. S13 predicts −1.56 mV per code (82 mV per mV of pair offset; one code moves the second base by 19 µV through
  680k into 1k), so the trim has 22 % more leverage than simulated and ample range. At the default code 128 the thump
  is 2.7 mV.

## 4. DAC path and line out

Preset `cmp_dac` (one DAC saw, filter open), A3: a clean 220.0 Hz sawtooth of 1.58 Vpp (0.43 V rms), on the right
with the pan pin floating. This exercises the whole digital-to-analog chain: PWM DAC → reconstruction filter → mixer →
ladder → VCA → difference amplifiers → output buffers.

## 5. Stereo pan

**PC5 not driven:** one output carried only about 3 % of the other. The voice firmware never configured PC5 (TIM2
CH1): the pan stage (S13) was added to the card after the firmware, so the pin floated and the 24k / 3k divider put
PAN_B about 89 mV above VREF. That steers about 97 % of the current to the R steering pair, whose bases sit on PAN_B
(the L pair's on VREF). Driving PC5 from the console steered the voice fully to either side.

**Fix:** TIM2 CH1 drives PC5 on the DAC's carrier, and TIM2 keeps running for the pan alone while no DAC patch plays.
The duty per pan position comes from a table (`gen_tables.py` → `pan_duty`, from the network in `hw/voice.py` and the
exponential current-steering law, VT 25.85 mV): centre at 48.4 % duty. A second table scales the VCA level for
constant power (`pan_gain`: 1 at the centre, 0.707 at hard pan, spec 3.1). Pan reaches the card as bus CTRL 6
(0 left, 8192 centre, 16383 right; the bench controller maps MIDI CC 10 onto it) and from the console as
`pan <0…128>`.

**Direction:** the first version set the direction from the scope, assuming CH1 was L; it steered the wrong way. The
loopback showed it: with `pan 0` VCAOUT (L by the schematic, pad 1 of J3 under the "L" silkscreen) carried almost
nothing, and the VCA trim seemed to have almost no effect (15 mV over the range), because only the residue reached L.
With `pan 128` the trim moved VCAOUT by ±250 mV. PC5 high steers right, as the schematic says; the table was reversed
(`gen_tables.py`), and the scope leads were found crossed (CH1 on R).

**Pan law** (`docs/results/card1/pan_law.csv`, figure (c); corrected firmware, L from CH2 and R from CH1): pan 0 to
128 in steps of 8, a 220 Hz DAC saw, the rms of L and R read from the scope after each step, the scope's floor of
about 21 mV rms subtracted. The right share of the amplitude, R / (L + R), follows the target k / 128 within 0.024;
the sum of the powers stays within −0.34 … +0.10 dB of the centre; the centre lies 2.7 dB (L) and 3.1 dB (R) below
the hard positions (constant power: 3.0 dB); at each hard end the other side shows only the scope's floor. Hard left
336 mV, hard right 327 mV rms. The sweep was read with a 200 ms window (20 ms/div, 44 periods): at 1 ms/div the
scope's rms covers only one or two periods of the saw and depends on where the window starts (below).

**Apparent level drift after a pan step (resolved: measurement):** the first logs showed one output sinking by about
10 % over 2–3 s after a pan step (357 → 319 mV rms). Stepping the pan 0 / 64 / 128 / 64 / 0 and logging both outputs
every quarter second (`docs/results/card1/pan_switch_*.txt`) separated it:
- with the self-oscillating filter (a sine, DAC off) both outputs hold within 1 % after every step;
- with the DAC saw at 1 ms/div the readings jump by up to 10 %, on either channel;
- with the same saw at 20 ms/div every level holds to 0.1 mV over 6 s.

At 1 ms/div the scope's rms covers only 1.1–2.2 periods of a 110–220 Hz saw, so it depends on where the window
starts. The trigger sat on one channel; when the pan moved the voice away from it, the scope free-ran and each reading
took a random window. The card does not change its level after a pan step. (The pan law above was re-measured at
20 ms/div; the first sweep at 1 ms/div had the same scatter.)

**L/R balance (two causes):**
- **Output paths:** at hard pan, where the steering plays no part, L is 0.25 dB (saw) to 0.31 dB (sine) louder than R.
  Each path's gain is set by two 4.7 kΩ loads and a 10k / 30k difference amplifier (1 % parts), which allows up to
  about 4 % (0.35 dB) between the paths: within tolerance.
- **Steering offset at the centre:** with that gain difference taken out, the centre still leans left: R share 0.488,
  i.e. PAN_B 1.2 mV below VREF. The loopback alone gives the same (L at the centre against L at hard left, manual mode:
  R share 0.488, −1.25 mV), so a card can measure its own pan centre without seeing R. The offset comes from the pan
  network mixing two references: the PWM swing and the 24k pull-up come from the 3.3 V LDO, the steering pairs sit on
  VREF (CJ431). The centre moves 0.145 mV per mV of +3V3 (±2 % → ±9.5 mV) and −0.19 mV per mV of VREF (±1 % →
  ±4.8 mV); 1 % resistors add up to 0.9 mV each, plus the steering pairs' V_BE match. This card's −1.2 mV is small;
  others may sit up to about ±10 mV off (R share 0.5 ± 0.1, about ±1.7 dB at the centre).
- **Hardware remedy (next revision):** reference the pan network to VREF only (RPC to VREF, with the values
  rebalanced so the span stays centred), so that only the PWM swing still depends on the LDO: about ±3 mV instead of
  ±10 mV.

**Pan centre calibration (firmware, implemented):**
- **Dither:** one compare step of the pan PWM is 2.3 mV on PAN_B, too coarse. DMA1 channel 7 now rewrites TIM2 CH1's
  compare once per carrier period (TIM2 CH4 as a compare-only request at arr / 4) from a 32-period sigma-delta
  pattern, so the duty averages to 1/32 of a step (0.07 mV). The pattern repeats at 5.9 kHz, far above PAN_B's 66 Hz
  pole. It runs with the DAC on and off; the pan table is now in 1/4096 of the duty. (The dual-PWM option uses CH4
  for its low byte; there the pan stays undithered.) Cost: 1.4 KB flash, 68 B RAM; the DAC renders unchanged.
- **Calibration** (console `pancal`, DAC off): the filter self-oscillates (CV_CUT 2000, about 1.6 kHz), the loopback
  measures L at hard left, at the centre and at hard left again (rms over whole periods), and the steering offset
  4 VT (r − 0.5) is corrected in duty units (`PAN_CAL_K` = 1428 per unit of share, from `gen_tables.py`); three passes
  at most, `panoff` shows or sets the result. About 0.5 s, audible.
- **Result** (`docs/results/card1/pan_calibration.txt`): converged in two passes to an offset of 15 units
  (+1.08 mV). Checked on both outputs with the scope (sine, output gains taken out): the centre steering offset went
  from −1.20 mV to −0.21 mV, R share 0.488 → 0.498.
- **Open:** the offset lives in RAM; storing it (with the other calibrations, F9) and a bus CALIBRATE request are
  still to do.

## 6. Firmware changes made during the bring-up

| Change | Files |
|---|---|
| Stereo pan: TIM2 CH1 on PC5 (high = right), pan tables, constant-power VCA gain, bus CTRL 6, console `pan`, `status` shows it; bench controller: CC 10 → CTRL 6. Pan dither (DMA1 ch7 on TIM2 CC4) and the loopback centre calibration (`pancal`, `panoff`) | `hw.c`, `hw.h`, `board.h`, `synth.c`, `synth.h`, `console.c`, `gen_tables.py`, `tables.h`, `bench_ctrl.c`; bus.md, midi.md |
| Card build without board 1's tunes and DCO path (`HAS_TUNES`, `HAS_DCO` in `board.h`): 56.7 KB → 24.5 KB flash; console `tune`, `dco`, `wave` only on board 1; the console's `sync` without 64-bit division | `board.h`, `synth.c`, `console.c` |
| `make BOARD=card TUNES=1`: card build with the tunes, for recording the test tunes | `Makefile`, `board.h` |
| `scope.py record`: `SCALE` (V/div) for the card's louder line out; a single shot that reaches WAIT late is forced again | `tools/scope.py` |
| `s9_hw.py`: `--tag`, `--label`, `--gain`, `--extra` for the card's takes | `sim/s9_osc/s9_hw.py` |

## 7. Recordings against the model

The card was built with the tunes again (`make BOARD=card TUNES=1`) and played the test tunes that the behavioural
model renders: the three-oscillator tests `moog_bass`, `moog_lead`, `moog_open` and the DAC compare tunes
`cmp_scale_dac`, `acid_dac`, `ode_dac`. Each take was recorded from CH1, that is the right output with the pan hard
right (`pan 0` of the first, reversed pan firmware), as raw 8-bit scope samples at 1–2 MSa/s
(`SCALE=0.3 scope.py record`), then decimated, aligned to the model render and scaled by √2 to undo the
constant-power pan law (`sim/s9_osc/s9_hw.py --tag card1 --gain 1.4142`).

![Card 1 against the model](figures/s9_card1.png)

*Test tunes on card 1 (left) and in the behavioural model (right).*

| Take | card 1 | model |
|---|---|---|
| moog_bass | [card1_moog_bass.mp3](audio/s9_osc/card1_moog_bass.mp3) | [model_moog_bass.mp3](audio/s9_osc/model_moog_bass.mp3) |
| moog_lead | [card1_moog_lead.mp3](audio/s9_osc/card1_moog_lead.mp3) | [model_moog_lead.mp3](audio/s9_osc/model_moog_lead.mp3) |
| moog_open | [card1_moog_open.mp3](audio/s9_osc/card1_moog_open.mp3) | [model_moog_open.mp3](audio/s9_osc/model_moog_open.mp3) |
| cmp_scale_dac | [card1_cmp_scale_dac.mp3](audio/s9_osc/card1_cmp_scale_dac.mp3) | [model_cmp_scale_dac.mp3](audio/s9_osc/model_cmp_scale_dac.mp3) |
| acid_dac | [card1_acid_dac.mp3](audio/s9_osc/card1_acid_dac.mp3) | [model_acid_dac.mp3](audio/s9_osc/model_acid_dac.mp3) |
| ode_dac | [card1_ode_dac.mp3](audio/s9_osc/card1_ode_dac.mp3) | [model_ode_dac.mp3](audio/s9_osc/model_ode_dac.mp3) |

The audio files share one level scale (2 V = 0 dBFS).

- **Agreement:** every take has the model's notes, filter sweeps, envelopes and partials.
- **Level:** the card is 4.2–4.7 dB louder than the model in rms in all six takes (`docs/results/card1/model_levels.csv`).
  The model is calibrated to board 1's line out; S13 expects the card's output at hard pan (without the firmware's
  0.707) 2.5 dB above that mono reference. The remaining ~1.9 dB is open: the firmware's CV laws, the VCA law included,
  are still rev 0.1's calibration (firmware README), which the loopback calibration (F9) is to replace. (R is the
  quieter output; L would be 0.5 dB louder still.)
- **Highs:** above about 12 kHz the card's harmonics are somewhat weaker than the model's (most visible in `moog_lead`).
- **Floor:** the light background in the card's spectrograms is the scope's 8-bit quantisation (12 mV per step at
  0.3 V/div), not the card; in real rests the takes are at 3.0–3.4 mV rms. The higher figures for `moog_lead` and
  `acid_dac` in the CSV fall on note tails (these tunes have hardly any rests).

**DAC carrier at the line out (P3)** (`docs/results/card1/carrier.csv`): in the raw takes, in the loudest and the
quietest second of four takes, no line stands out near 187.5 kHz; the largest bin in 180–195 kHz falls at a different
frequency each time, at 0.03–0.05 mV rms, which is the measurement floor. The carrier is therefore below about
0.05 mV rms: below −88 dB re 2 V peak, and 67–76 dB below the note playing at the same time. The target is −70 dB re
full scale (S11: −74 dB, re a full-scale DAC sine), and board 1 had 5.8 mV of carrier crosstalk.

## 8. Open points

- **Not yet measured (V2):** supply current (and against the budget, design 4.1), THD at full drive (P5), noise
  (P4), supply rejection (P7), the MCP6002 input transition at the VCA, loopback calibration of cutoff, resonance and
  trim for the 5 V core (F9), dual PWM against single.
- **Line-out level:** 1.9 dB above what S13 and the model predict together; check after the CV calibration (F9).
- **Highs:** the card's harmonics above about 12 kHz are somewhat weaker than the model's.
- **Trim leverage:** 22 % above S13 (VCA gain or pair parameters); harmless, but the calibration should measure it.
- **Self-oscillation level:** compare with S10 at the filter output (LPF test point).
- **Pan centre calibration:** implemented (`pancal`, dithered pan PWM); *[2026-11-28]* now part of the full loopback
  calibration, stored in flash and requested over the bus (calibration.md)
  over the bus; next revision: the pan network referenced to VREF only.
- **L/R output gains:** 0.25–0.31 dB apart (tolerance); a per-card balance would need R measured outside the card.
- **Bus:** not tested on this card (no bus header, no controller connected).
- **Next cards:** fit R17 and C16.
