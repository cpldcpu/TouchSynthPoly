# Loopback calibration, voice card 1 (2026-11-28)

See `docs/calibration.md`. Card 1 at programmer power, firmware `make BOARD=card` with `cal.c` record version 3.

| File | Contents | Made by |
|---|---|---|
| `cal_validate.log` | three calibrations, the cutoff law at 16 targets, resonance thresholds and margins, trim step, record after a reset, pan centre on the scope (CH2 = L, CH1 = R: the leads are crossed) | `tools/cal_validate.py 3` (lab PC) |
| `cal_validate_v2.log` | the same for the first version (record version 2: trim read at 40 ms, one resonance threshold, no hysteresis); its cutoff section is valid, the trim section used `adc 2` after 0.3 s | first `cal_validate.py` |
| `trim_step.csv` | VCAOUT step when the VCA opens (no signal), 400 µs samples over 512 ms, at trim 64 / 132 (stored) / 192 | `tools/trim_step.py` (lab PC) |
| `cutoff_sweep.csv` | self-oscillation frequency at CV_CUT 600 … 3600 (loopback `freq`), earlier session the same day | console |

Figure: `python tools/cal_figures.py` → `docs/figures/cal_validation.(pdf|png)`.
