# Voice card 1 bring-up data (2026-11-28)

**Scope leads:** CH1 was on the R output and CH2 on L (found through the loopback, which sees L). The logs recorded
before that (`pan_pin_forced.txt`, `pan_firmware_sweep.txt`, `pan_dc_vca_open.txt`, `slim_firmware_check.txt`) print
CH1 as "L" and CH2 as "R": read them swapped. The first pan firmware was calibrated on those leads and steered the
wrong way (pan 0 = right); `console_loopback_rest_dac.txt` and `console_vca_trim_selfosc.txt` were taken with PC5
floating or driven to the right, so the loopback (L) saw only about 3 % of the VCA's output there.

| File | Content |
|---|---|
| `console_loopback_left.txt` | after the fix, pan 0 (L): trim walk 0–255 with the VCA closed and fully open, self-oscillation at CV_CUT 1500 / 2000 / 2500, VCA opening step |
| `console_trim_pan_right_side_check.txt` | the check that found it: pan 128 of the first firmware put the voice on L, the trim then moved VCAOUT by ±250 mV |
| `console_loopback_rest_dac.txt`, `console_vca_trim_selfosc.txt` | first session (PC5 floating): rest level, DAC note, the small trim and self-oscillation figures of the first report draft |
| `pan_law.csv` | after the fix: pan 0–128, rms of L (CH2) and R (CH1), 20 ms/div (200 ms window) |
| `pan_calibration.txt` | the loopback pan calibration (`pancal`) and its check on both outputs: centre steering offset −1.20 mV uncalibrated, −0.21 mV calibrated; the dither in DAC mode |
| `pan_switch_probe_selfosc.txt`, `pan_switch_probe_dac.txt`, `pan_switch_probe_dac_20ms.txt` | pan steps 0 / 64 / 128 / 64 / 0 with the self-oscillating filter (sine, loopback of L after each step) and with a DAC saw at 1 ms/div and at 20 ms/div: the apparent slow level change after a pan step exists only at 1 ms/div (rms over one or two cycles, the scope free-running) |
| `scope_lineout_{L,R}_pc5_floating.csv` | the 220 Hz DAC saw with PC5 floating (named by the real output) |
| `pan_pin_forced.txt`, `pan_firmware_sweep.txt`, `pan_dc_vca_open.txt`, `slim_firmware_check.txt` | logs with the crossed leads (see above) |
| `selfosc.csv`, `trim_walk.csv` | written by `tools/card1_figures.py` from `console_loopback_left.txt` |
| `carrier.csv`, `model_levels.csv` | the carrier and level analysis of the test-tune takes (taken from R, pan hard right in the first firmware) |
