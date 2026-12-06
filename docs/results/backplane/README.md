# Backplane bring-up, part 1 (2026-11-28)

See `docs/bringup_backplane.md`. Backplane rev 0.1, 3.3 V from the WCH-LinkE on J5 only, test firmware
`firmware/bp_test` (console over SWD).

| File | Contents | Made by |
|---|---|---|
| `bp_test.log` | one full run: `id adc pins usbc fid "fread 0 32" fscan ftest clk id` | `tools/synthtest.py` (lab PC) |
| `bp_clock.log` | 3 × (HSI PLL, then `clk` and the HSE PLL): HSE start-up, HSE / HSI ratio, core clock against the lab PC | `tools/bp_tick.py [--clk]` |
| `tick_hsi.txt`, `tick_hse.txt` | arrival times of the `tick k` lines (s, from tick 0) and the fit, for the figure | `tools/bp_tick.py -v [--clk]` |
| `led_on.png`, `led_off.png` | the activity LED with `led 1` / `led 0` (C200 close-up camera, crop) | `fswebcam` |

Figure: `python tools/bp_figures.py` → `docs/figures/bp_bringup.(pdf|png)`; photo `docs/figures/bp_photo.jpg`.
| `bp_test_5v.log` | the test set on the 5 V lab supply (LinkE 3.3 V off): `id adc pins usbc fid ftest clk adc` | `tools/synthtest.py` |
| `scope_sync_clk.png`, `scope_clk24.png` | SYNC (CH1, slot 1 pin 9) at 200 µs/div and CLK (CH2, pin 15) at 20 ns/div, on the crystal, 1× probes | `tools/bp_meas.py` on the lab PC (`tools/bp_probe.py` found the probes) |
| `usb_device.log` | USB device port: `usbtest.py enum` and the identity request of `usbtest.py midi`, control over the CDC port | `usbtest.py` (lab PC), bench_ctrl `make USB=usbd` |
| `bustest_slot1.log` | one card in slot 1: `bustest.py enum notes patch ctrl crc repair late config sync counters --port <CDC>` | `bustest.py` (lab PC) |
| `usbtest_slot1.log` | one card in slot 1: `usbtest.py midi flood latency cdc --port <CDC>` | `usbtest.py` (lab PC) |
| `bp_audio_first.flac` | first recording through the mixer (UMC202HD, 48 kHz, 32 bit, PAD probably in): slot 1 A3, slot 2 E4 (silent: card 2), both | `tools/bp_audio.py` (lab PC) |
| `bp_audio_nopad.flac` | the same with the PAD released, timeline aligned: slot 1 A3 at −44 dBFS, the 1 kHz SYNC line in the silences | `tools/bp_audio.py` |
| `hum_sync.flac`, `hum_syncgap.flac` | 4 s of silence with SYNC running / inside a SYNC gap | `tools/bp_hum.py` |
| `bp_audio_swapped.flac` | cards swapped (card 1 in slot 2, card 2 in slot 1), SYNC 2 µs: slot 2 E4 at the same level as slot 1 gave, card 2 silent in slot 1 | `tools/bp_audio.py` |
| `bp_audio_2voice.flac` | two voices: card 2 in slot 1 (A3), card 1 in slot 2 (E4), each alone and together, SYNC 2 µs | `tools/bp_audio.py` |
Recordings: FLAC (lossless, 24 bit in the UMC202HD's 32-bit frames, checked bit-exact against the original WAV); the scripts on the lab PC write WAV.
