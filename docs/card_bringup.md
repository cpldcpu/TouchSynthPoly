# Voice card bring-up on the backplane

How a newly assembled voice card is taken from blank to calibrated and running on the bus, in a slot of the
backplane, without a programmer on the card. Written 2026-11-28 after the first two cards: card 1 was brought up on
its own with a WCH-LinkE ([bringup_card1.md](bringup_card1.md)), card 2 went straight into the backplane and stayed
silent. Its PWM_VCA pin (MCU pin 20) was not soldered, which this procedure finds in its third step.

## Set-up

- **Backplane:** running the bench controller's backplane build (`firmware/bench_ctrl`, `make BP=1`), USB-C to the
  lab PC, 5 V from USB-C or the lab supply. Everything goes through the backplane's CDC port:
  - the SWIO bridge (`W` slot selects the slot's SWIO line, then `minichlink -C ardulink -c <CDC>`);
  - NRST through the 74HC595 (`N`);
  - the voice bus.
- **Insert the card with the power off.** Hot-plugging is not supported (backplane.md 2).
- **The other slots may hold cards.** They keep running, except that `N` also re-enumerates slots whose card is
  unknown.

## The procedure: `tools/card_bringup.py <slot>`

| Step | What | Pass |
|---|---|---|
| 0 | supply current before and after inserting the card (supply display) | about +12 mA per idle card |
| 1 chip | `minichlink -i` through the bridge: CH32V006 detected, UID, read protection | UID read, read protection off |
| 2 flash | the card firmware (`firmware/voice`, `make BOARD=card`) written through the bridge, read back | identical (35–38 KB in about 5 s) |
| 3 pins | console `pins` (`firmware/voice/pintest.c`): each MCU pin against its own load | 0 load errors, 0 shorts |
| 4 rest | loopback at rest (`adc 2`) | VCAOUT 2.3–2.7 V (VREF 2.5 V) |
| 5 filter | self-oscillation at CV_CUT 1500 / 2000 / 2500 (CV_RES 4095, CV_VCA 3236, `freq`) | ×1.8–3.5 per 500 codes, > 100 mV rms |
| 6 pan | self-oscillation level at the loopback (L) at pan 0 and pan 128 | left > 1.5 × right |
| 7 cal | the loopback calibration (`cal`, about 13 s), then `cal show` | record valid `f` (trim, cutoff, resonance, pan) |
| 8 bus | reset through the 74HC595 and enumeration of the slot (`N`), HELLO, STATUS, COUNTERS over 5 s | HELLO with the chip's UID, synced, no errors |
| 9 leds | console `leds 3`, then `leds 0` (`--leds-wait 3`) | both LEDs light, by eye or camera |
| 10 audio | a note through the mixer to the line out (`tools/bp_audio.py`, UMC202HD) | the note's frequency, level within about 1 dB of a known card in the same slot |

The script runs steps 1 to 9 and writes `cards/<uid>.log` (copied to `docs/results/cards/`). The options:
- `--no-flash` and `--no-cal` skip those steps for a card that already has its firmware or its record.
- `--bin` selects another firmware image.

Steps 0 and 10 need the supply's display and the audio interface. The calibration is kept on the card by its UID
(bus.md 6; the 64-bit UID from UNIID1 / UNIID2, UNIID3 reads ffffffff on the V006).

### The pin test (step 3)

For a hand-soldered TSSOP-20 a pin may be open or bridged to a neighbour. `pins` checks each pin against what
hw/voice.py puts on it:

| Check | Pins | Pass |
|---|---|---|
| **rise:** driven low, released on the internal pull-up (about 35 k), the time until it reads high | | |
| … unfitted options | PA1, PA2, PC1, PD2 | below 5 µs |
| … RC loads: PWM_CUT 1 k + 100 nF | PC7 | 0.3–20 ms (2.6 ms measured) |
| … RC loads: PWM_TRIM 10 k + 1 µF | PC6 | 3–300 ms (34 ms measured) |
| … DC loads to GND: the CV networks of PWM_RES (22 k to GND) and PWM_VCA (13 k to GND) | PC0, PD3 | never rise (they hold the pin below the threshold) |
| **bus:** TX_OUT against the backplane's 1 k pull-up | PD5 | still reads 1 with the internal pull-down |
| **adc:** the loopback PC4 with the internal pull-up and pull-down | PC4 | moves by about 400 counts (open: about 4000) |
| **short:** every testable pin driven 0 / 1 eight times, every other pin read | all testable pins | no pin follows another |

Not testable this way, so checked functionally:
- the LEDs (PD0, PC3): an LED does not hold the pin below the V006's threshold, so a fitted LED looks open; step 9.
- PWM_DAC (PC2): 11 k + 330 pF rises within the 3 µs measurement floor; step 10.
- PWM_PAN (PC5): 27 k to a 2.4 V node; step 6.
- SYNC_IN (PD4) and RX_IN (PD6): driven by the backplane; step 8.
- SWIO (PD1): the test runs over it.

### Rules for the bus during bring-up

- A console session or a flash over SWIO restarts the card **unaddressed**. The controller then drops that slot from
  its card list (on the first SWIO register write).
- `N` re-enumerates the selected slot **and every slot not in the card list**, one at a time. This way two
  unaddressed cards are never out of reset together. If they were, both would take the same ASSIGN, both would
  answer HELLO on the shared open-drain return line, and both would end up at the same address. That happened once
  on 2026-11-28, before this rule; the controller counted rx_crc 27 and rx_framing 79.
- `n` re-enumerates all slots from reset (power-up sequence, about 3.5 s with 6 empty slots).

## Results

Logs: [results/cards/](results/cards/) (one per UID, appended per run).

| Card | UID | Slot | Result | Notes |
|---|---|---|---|---|
| card 1 | fa97abcd-6286bc22 | 2 | **PASS** (steps 1, 3–6, 8; 2 and 7 earlier) | VCAOUT 2.468 V; self-oscillation 656 / 1641 / 4044 Hz; pan 257 / 4 mV rms; calibration record from 2026-11-28 kept through reflashing |
| card 2, first test | fa91abcd-6280bc22 | 1 | **FAIL: pins** | pin 20 PD3 (PWM_VCA) **open**: rises in 3 µs instead of being held low; the VCA never opens, so no line out and no loopback signal |
| card 2, after reflowing pin 20 | fa91abcd-6280bc22 | 1 | **PASS** (all steps) | flashed through the backplane (38 KB, 8.1 s, identical); VCAOUT 2.497 V; self-oscillation 633 / 1581 / 3886 Hz (×2.50, ×2.46); pan 254 / 2 mV rms; calibration valid: trim 132 (card 1: 132), pan offset 58 (card 1: 15), resonance threshold 2616 / 2459 / 2246 (card 1: 2587 / 2465 / 2252), 7 cutoff knots, ceiling 9050 Hz |
| card 3 | fa9aabcd-6289bc22 | 3 | **PASS** (all steps) | blank, flashed through the backplane; VCAOUT 2.506 V; 642 / 1605 / 3953 Hz; pan 260 / 2 mV rms; calibrated |
| card 4 | fa90abcd-627fbc22 | 4 | **PASS** (all steps) | VCAOUT 2.518 V; 635 / 1578 / 3860 Hz; pan 258 / 2 mV rms; calibrated |
| card 5 | fa96abcd-6285bc22 | 5 | **FAIL: pins** | **pin 10 PC0 (PWM_RES) open** (rises in 3 µs instead of being held low by its 22 k path to GND): no resonance CV, so no self-oscillation, and the filter and pan steps fail with it; calibration got only the trim (valid 1) |
| card 6 | fa95abcd-6284bc22 | 6 | **PASS** (all steps) | VCAOUT 2.483 V; 655 / 1639 / 4047 Hz; pan 258 / 2 mV rms; calibrated |
| card 7 | fa94abcd-6283bc22 | 7 | **FAIL: pins** | **pin 20 PD3 (PWM_VCA) open**, as on card 2; the VCA never opens; not calibrated (valid 0) |
| card 8 | fa99abcd-6288bc22 | 8 | **PASS** (all steps) | VCAOUT 2.537 V; 630 / 1560 / 3806 Hz; pan 256 / 2 mV rms; calibrated |
| card 5, after reflowing pin 10 | fa96abcd-6285bc22 | 5 | **PASS** (all steps) | VCAOUT 2.514 V; 638 / 1585 / 3885 Hz; pan 254 / 2 mV rms; calibrated |
| card 7, after reflowing pin 20 | fa94abcd-6283bc22 | 7 | **FAIL: pins (short)** | pin 20 now fine; new **bridge between pins 11 and 12** (PC1 PWM_LO, PC2 PWM_DAC; PC2 follows PC1 8 of 8), probably from the rework; harmless in the single-DAC build (PC1 an unused input), to be removed; all other steps pass: 647 / 1618 / 3998 Hz, pan 259 / 2 mV rms, calibrated |
| card 7, after removing the bridge | fa94abcd-6283bc22 | 7 | **PASS** (steps 1, 3–6, 8; calibrated before) | 0 load errors, 0 shorts; 632 / 1574 / 3881 Hz; pan 257 / 2 mV rms |

**All eight cards pass** (2026-11-29 00:30): three of them after reworking one corner pin each, one of these with a bridge from the rework found and removed.

**Eight cards, 2026-11-29 00:05–00:16** (slots 3–8 blank, one after the other,
[bringup_slots3-8.txt](results/cards/bringup_slots3-8.txt)):
- **Six pass and two need a pin reflowed.** The faults are all on corner pins of the TSSOP-20: pin 20 on cards 2 and
  7, pin 10 on card 5. Pins 1, 10, 11 and 20 deserve a second look when hand-soldering.
- **All eight are on the bus at once:** `cards 255`, all synced, no CRC or framing errors; the six good ones
  calibrated (STATUS flags 3).
- **Spread of the good cards** (self-oscillation at CV_CUT 2000): 1560–1641 Hz, ±2.5 %. Rest level 2.47–2.54 V.
  The calibration takes the spread out.
- Flashing the 38 KB image takes 7–9 s per card through the backplane.
- For cards 3, 4 and 6 the script's last action, the re-enumeration after the LED check, lost its '+', and their
  logs were not written; the step results are in the console output above. The script now writes the log first and
  re-enumerates on a fresh port.

**Two voices** (card 2 in slot 1 plays A3, card 1 in slot 2 plays E4, through the mixer to the line out, UMC202HD,
[bp_audio_2voice.flac](results/backplane/bp_audio_2voice.flac)): A3 −43.9 dBFS, E4 −43.6 dBFS (the two cards within
0.3 dB), both together −40.8 dBFS (+3 dB as for two equal unrelated tones); silence −95 / −88 dBFS.

**Open:**
- In the first full run of card 2, step 8 failed right after the calibration, and the backplane controller restarted
  once (frame counter at 52 s). The card did not answer the ASSIGN until a fresh console session had run, and with
  that it passed at SYNC 500, 20 and 2 µs. It looks like a debug module state left by a console session. Step 8 now
  falls back to a console session and one more reset; the controller restart is unexplained.
- Card 2's pan offset (58) is much larger than card 1's (15): its pan network's tolerances, to look at in the audio
  test of L / R balance.

**Enumeration misses (2026-11-29, 00:30–00:45):**
1. **Window too short (fixed).** After power-ups, slots 1 and 4 were missing. A card measures 100 SYNC periods per
   HSI trim round and does up to 4 rounds (firmware/voice/bus.c) before it listens, so a card that needs 2–4 rounds
   starts listening after 300–500 ms. The controller sent ASSIGN only until 420 ms after a slot's release. Now until
   1000 ms (bench_ctrl). Since then slot 4 enumerated every time.
2. **Card 2 stuck after an aborted console session.** Twice a console session on card 2 was cut off: during its first calibration
   run, and by the backplane's power cycle at 00:31:45. Afterwards the card ran
   but never saw SYNC (bus state 0, no trim, 0 bytes received) and missed every enumeration, also across NRST resets.
   PD4 did toggle with SYNC (port D read over the console). After one clean console session it enumerated 8 of 8, at
   500, 20 and 2 µs. Likely the V006's debug module state, which NRST does not reset. If a card hangs like this, run a
   short console session on its slot (`synthtest.py ... id`), then `N`.
3. The backplane's USB drop at 00:31:45 was most likely a power cycle by the user. It cut off the console session on
   card 2, which then hung as in 2.
4. **Open:** the controller restart during card 2's first calibration run (frame counter at 52 s, no USB drop
   logged; the frame counter is 16 bits, so this "restart" may also have been a misread wrap). Not seen since; to
   watch.

**Eight voices** (2026-11-29 00:40, all eight cards, SYNC 2 µs, UMC202HD at minimum gain, `tools/bp_8voice.py`;
[bp_8voice.flac](results/backplane/bp_8voice.flac), listening copy normalized by +15.6 dB:
[audio/backplane/bp_8voice.mp3](audio/backplane/bp_8voice.mp3)):
- **Roll call:** each card alone plays one note of C3…C4 (lead_dac). Every slot plays its note at the right pitch, at
  −43.5 to −42.7 dBFS: the eight cards within 0.8 dB.
- **Chords:** Cmaj9, Am9, Fmaj9, G13 with eight notes each, spread by the controller's poly allocation over the eight
  cards (moog_open): −28.6 to −29.2 dBFS rms, peak −16.6 dBFS, no clipping.
- **Arpeggio:** eight notes building up to a held chord, −29.5 dBFS rms.
- **Bus:** clean throughout (tx_over 0, fifo_late 0, rx_crc 0, rx_framing 0), no dropouts in the take.
- **Interface gain raised afterwards** (2026-11-29 ~00:50; LINE, PAD off, 48 V off): +4.8 dB (input 1) and +4.1 dB
  (input 2) over minimum, from the same take: roll call −38.2 / −39.3 dBFS rms, eight voices −23.8 to −25.3 dBFS
  rms, peak −11.0 dBFS. All earlier levels in this document and in bringup_backplane.md are at minimum gain.

**Toccata BWV 565 on eight cards** (2026-11-29 00:48, the Space Toccata's main part from sim/behav/pieces.py,
[audio/backplane/toccata_8cards.mp3](audio/backplane/toccata_8cards.mp3), normalized +15.6 dB):
- **Played live, one card per track.** Board 1 had recorded the tracks one by one and mixed them afterwards. Here
  `tools/toccata_events.py` exports the nine tracks as timed MIDI, and `tools/bp_play.py` plays them through the
  backplane's CDC port while recording.
- **Tracks:** m1–m3, m6–m8 and the pedal one per card; m5 folded into m4 (4 overlapping notes shortened).
- **Sound:** the manuals on moog_toccata, the pedal on moog_bass, panned as in the suite's mix (CC 10). The organ and
  pedal presets of the original need the DCO, which the card does not have, and the cutoff automation is left out.
- **Result:** 1932 MIDI messages in 1160 sends, none late; 124 s; rms −34 / −35 dBFS, peak −16.6 dBFS, no clipping,
  no dropouts; the bus clean afterwards (tx_over, fifo_late, rx_crc, rx_framing all 0).

**The Space Toccata suite on eight cards** (2026-11-29 ~01:10,
[audio/backplane/suite_8cards.mp3](audio/backplane/suite_8cards.mp3), normalized +15 dB): the Aerosphere intro fading
into the Toccata, as `01_TouchSynth/tools/suite.py` had mixed it from board 1's single-part takes, now in one take
(`tools/suite_events.py`, `tools/bp_play.py`):
- **The wind needed a noise voice on the card.** The card has no noise pin (board 1 had an LFSR on one), so the DAC
  renderer gained a third patch kind, `DSP_NOISE` (firmware/voice/dsp.c): white noise, one xorshift32 value per
  187.5 kHz carrier period, around mid-scale through the same encoder as the oscillators; free-running, so the
  analog filter and the VCA with its 3 s release shape it.
- **New presets** (appended, the others keep their numbers): `wind_dac` (25, the wind on that noise) and
  `strings_dac` (26, the string pad on a DAC saw and a slightly detuned pulse); the model (sim/behav/dsp.py) knows
  the noise kind too. All eight cards flashed through the backplane (38.7 KB each, calibration records kept).
- **The intro:** the wind on card 8 (the pedal's card), its filter sweeps as CC 74 / 71 every 100 ms (200 → 3000 Hz
  at resonance 0.95 → 0.98, then down to 250 Hz); the pads on cards 5 and 6 (their Toccata tracks start 2 s in).
  The intro fades over its last 1.5 bars (CC 11), the Toccata enters 1 s before the end of the fade, then the three
  cards get their Toccata program, pan and full expression.
- **Levels** of the good take: wind alone −46 dBFS rms (the spectral centroid follows the sweep: 0.6 → 6.6 kHz), wind
  and pads −35, the Toccata −34; 1350 sends on time, bus clean, no clipping, no dropouts.
- **Bug found by the first take: stale patch-slot tables.** It was the first piece after all eight cards had been
  reflashed and restarted, and its Toccata part was up to 10 dB quieter and duller than the Toccata alone. The
  controller tracks which preset sits in which of a card's four patch slots and on a program change only sends
  PATCH_SELECT when it believes the preset is there. The backplane build cleared only slot 1's poly table when a
  card restarted, so some cards selected empty slots until the slot refresh came round. Now every enumerated card's
  part table and the poly table are cleared. Checked: a roll call on lead_dac, `n`, roll calls on moog_toccata and
  lead_dac load the presets into fresh slots, all cards right (within 1.3 dB). Ruled out on the way: the pan law
  (constant within 1.1 dB from hard left to hard right on two cards), the card's PATCH_PRESET handling (it only fills
  the slot table), the expression controllers, the new firmware (the Toccata alone sounds as before, within 0.5 dB).

### +5V at a card (2026-12-06)

Backplane on USB-C power, scope CH1 (10:1, AC, 20 MHz limit) on pins 1 / 3 of the card's J2 in slot 2 (silkscreen
"5V", but that is +5V_PRG, the programmer's input on the anode of the B5819W, held up only by the diode's reverse
leakage; see the lab-supply measurement below, taken on the real +5V at the card connector); one 50 Mpts capture over
20 ms, read as the scope's raw samples and analysed offline (`tools/bp_rail_raw.py TAG [--hold SEC]`, with
`tools/bp_hold.py` holding a Cmaj9 on all eight cards):

| Load | DC | rms 10 Hz–20 kHz | rms full band (20 MHz) | pp |
|---|---|---|---|---|
| idle, 8 cards | 4.936 V | 0.66 mV | 3.8 mV | 37 mV |
| 8 voices (moog_open) | 4.929 V | 0.64 mV | 3.9 mV | 53 mV |

No line stands out in the audio band (all below 0.3 mV, none at SYNC's 1 kHz or its harmonics), nor at the 187.5 kHz
carrier: the audio-band figure is the measurement floor. The full-band rms and the peaks are HF pick-up of the probe's
ground lead.

The same on the 5 V lab supply instead of USB-C, with the probe moved to the real +5V at the card connector of
slot 2 (DC at 0.1 V/div; ripple repeated with 20 ms and 200 ms captures):

| Load | Supply current | DC at the card | rms 10 Hz–20 kHz | rms full band | pp |
|---|---|---|---|---|---|
| idle, 8 cards | 98–103 mA | 4.736 V | 0.51–0.56 mV | 2.9–3.5 mV | 36 mV |
| 8 voices (moog_open) | 110–112 mA | 4.710 V | 0.58–0.59 mV | 4.7–4.8 mV | 77 mV |

On +5V_PRG (J2) the same supply gave 4.733 / 4.712 V and 0.53–0.60 mV rms: at 5.0 V that pin follows the rail
closely, so the USB-C figures above are most likely right as well. It does not follow every change, though: with
the supply at 5.10 V it rose by only 14 mV. Measure the supply on the connector, not on J2.

- **Current** (Korad KA3005D at 5.00 V, constant voltage; read by eye and on the camera): 98–102 mA idle with eight
  cards (about 11 mA per card on top of the backplane's 10 mA, as with one and two cards), 110–112 mA with all eight
  voices playing (about 1.5 mA per voice). Far below a USB port's 500 mA.
- **Ripple:** the same as on USB-C. The largest lines in the audio band are 0.1–0.2 mV: at idle a series at 0.73 /
  1.46 / 2.2 / 2.93 kHz, under load lines at 1 / 2 / 3 kHz (the cards' control tick). None of them shows up
  at a card's output (crosstalk below).
- **DC:** the card sees 4.736 V with the supply at 5.00 V. The supply itself droops at 0.1 A (its output, observed
  by the user); the board is not the cause.

Back on USB-C, probe on the same point (+5V at the card connector of slot 2):

| Load | DC at the card | rms 10 Hz–20 kHz | rms full band | pp |
|---|---|---|---|---|
| idle, 8 cards | 4.984 V | 0.63 mV | 3.4 mV | 42–44 mV |
| 8 voices (moog_open) | 4.974 V | 0.61–0.66 mV | 3.9–4.0 mV | 62–64 mV |

0.25 V more than on the lab supply with the same probe at the same point, and only 10 mV less under the full load:
the path from the USB-C port to the card is fine. No line in the audio band above 0.16 mV.

### Crosstalk into a card (2026-12-06)

Scope CH2 (10:1, AC, 20 MHz limit) on the L output of the card in slot 2; all cards on lead_dac, pan centre, velocity
100 (`tools/bp_xtalk.py --sec 10`, one 10 s capture each, decimated to 100 kSa/s). Slot 2 first plays E3 alone
(164.8 Hz: 41 mV rms in ±3 Hz of its fundamental, 66 mV rms in total); then it stays silent while the seven other
cards play A2, B2, D3, F3, G#3, A#3, C#4 (no note a harmonic of another), and the band ±3 Hz around each of those
fundamentals is compared with the same band when nothing plays:

| Slot playing | Note | Band at slot 2's output, 7 cards playing | Nothing playing |
|---|---|---|---|
| 1 | 110.0 Hz | 15.5 µV | 14.3 µV |
| 3 | 123.5 Hz | 21.5 µV | 16.2 µV |
| 4 | 146.8 Hz | 15.5 µV | 15.8 µV |
| 5 | 174.6 Hz | 15.3 µV | 14.5 µV |
| 6 | 207.7 Hz | 16.8 µV | 14.9 µV |
| 7 | 233.1 Hz | 16.2 µV | 14.9 µV |
| 8 | 277.2 Hz | 14.0 µV | 15.6 µV |

No line rises above the floor: the crosstalk from any card into slot 2's output is below about −68 dB relative to
the card's own note (the scope's 8-bit floor; the output's total noise, 0.50 mV rms in 20 Hz–20 kHz, is the same with
and without the seven cards playing). A narrower window does not help with lead_dac: its vibrato spreads each note
over many 0.1 Hz bins. The bus stayed clean (no CRC or framing errors).

Repeated on the 5 V lab supply: the same result, every band at 14–18 µV against a floor of 15–18 µV (−67 to −69 dB).
Open for V4: voice stealing, ~~the USB host port~~ (done 2026-12-12: a MIDI keyboard plays the cards, bringup_backplane.md 6).

### Voice allocation and stealing (2026-12-06)

One poly part over the eight cards, cmp_dac (one DAC saw, no vibrato, sustain 1, release 0.1 s), notes C4–B4 (no
note's harmonics on another's fundamental), recorded from the line out (`tools/bp_steal.py`; recording
`docs/audio/backplane/bp_steal.mp3`, `docs/results/backplane/bp_steal.flac`). Which notes sound is read from the
spectrum, each note's fundamental (±1.5 %) against its level with all eight held:

| Step | Expected (midi.md 2) | Result |
|---|---|---|
| A 8 notes held | all 8 sound | pass |
| B 2 released, 2 new | the new ones take the released voices, no held note lost | pass |
| C a 9th note | steals the oldest held note | pass |
| D NOTE_OFF of the stolen note | nothing changes | pass |
| E NOTE_ON of a held note | its own voice, nothing lost | pass |
| F another note | steals the oldest held one (the retriggered note counts as new) | pass |
| G all off | silence | pass (−87.5 dBFS, the floor) |
| H 24 overlapping notes, then a cluster of all 12 held | the last 8 sound | pass |
| H all off | silence, no hung note | pass (−87.8 dBFS) |

- **No clicks on a steal:** the 5–20 kHz energy in the loudest 5 ms around a stealing NOTE_ON rises by +1.9 to
  +2.9 dB over the 250 ms before, the same as a NOTE_ON into a free voice (+2.5 / +3.4 dB): the attack of the new
  note, nothing more.
- **After all notes off** a DC step settles below 2 Hz over about 1.5 s (about −75 dBFS at first, probably the outputs' DC shifting as the VCAs
  close); every band from 20 Hz up is at the floor at once. Inaudible; the first version of the check measured
  broadband rms and failed on it.
- Bus clean (no CRC or framing errors, nothing late).

## Sound engine on eight cards (2026-12-05/06)

- **Velocity** per preset (`vel_sens`): level (32 + 224 (v/127)²)/256, filter-envelope depth 2v/256.
- **FM voice** (`DSP_FM`): carrier + two modulators with index envelopes and feedback, 46.875 kHz; checked on the
  host and on a card (pitch, sidebands, velocity brightness).
- **Paraphonic chords on one card:** CC 102–104 / 105–107 retune the three oscillators (coarse / fine); A3 with
  minor, major, sus4 and wide voicings at the right pitches (±3 cents preset detune), equal levels.
- **Controllers:** CC 108 bend range (0–24), CC 68 legato (parts mode).
- **Pieces live on eight cards** (`docs/audio/backplane`): Clair de lune (roles, performance layer), a voice showcase,
  an original synth-pop piece. Tracker tools (`xm2mod.py`, `tracker_arrange.py`, `tracker_render.py`); a 288 s
  arrangement sent 20 779 messages, none late, bus clean. Matching a sample-based original: parked 2026-12-06.

## Pieces in the SPI flash, played without a PC (2026-12-06)

U7 is fitted (BY25D16, 2 MB); retested with eight cards in: JEDEC 68 40 15, 2 MB blank (1.19 s), `ftest` PASS
(erase 35.6 ms, page 0.51 ms, 0 errors at 9 / 36 MHz). The controller stores pieces and plays them itself
(`firmware/bench_ctrl/flashplay.h`, `tools/bp_store.py`):

- **Format:** 15 slots of 128 KB: a 64-byte header (programs, pans, poly / autoplay / loop flags, length, CRC-32,
  title), then records (time step in ms as LEB128, up to 255 bytes of MIDI). The synth-pop piece (102.8 s) takes
  42 KB, the 288 s arrangement 92 KB.
- **Writing:** controller command `F` on the CDC port (erase, page program, read, play, stop, status);
  `bp_store.py write piece.json SLOT [--auto] [--loop]` erases, programs and reads back: 42 KB in 1.2 s, 0 bytes differ.
- **Playback:** the controller does what `bp_play.py` does (part layout, programs, pans, MIDI at its times from the
  1 kHz frame clock). Synth-pop from the flash: 5685 event groups, none more than 2 ms late, bus clean; against the
  PC-driven recording −29.7 vs −29.6 dBFS rms, envelope correlation 0.991.
- **Without a PC:** the autoplay flag starts the slot after power-up once the cards are enumerated: music 2.3 s
  after a controller reset with no PC command. Loop (1 s gap), stop, an erased slot (refused) and the PC path
  afterwards checked.
- **Reset button (SW1):** after a pin reset (not power-up, not minichlink's software reset) the controller plays the
  next stored piece after the one the button started last (backup register). Checked: press 1 played slot 0, press 2
  slot 1, each about 1.5 s after the press; minichlink resets stay silent.
- **Shared SPI1:** a 74HC595 (NRST) write from the frame interrupt during a flash transaction is deferred to its end.

## Card LEDs in use (2026-12-06)

PLAY (PD0) lights while the voice is gated; STAT (PC3) shows the bus state: on = addressed and synced, 2 Hz blink =
trimming / listening / unaddressed, 8 Hz = SYNC lost, off = no SYNC. The console's `leds` overrides both (bit 0
PLAY, bit 1 STAT; `leds 3` for step 9). Checked on the camera: notes held on cards 1, 3, 5, 7 lit exactly their PLAY
LEDs and the note-offs put them out; STAT steady on all eight.

## Remaining bring-up work (2026-12-06)

| Item | State | To do |
|---|---|---|
| USB host port | done 2026-12-12: a MiniLab 3 enumerates (163 ms), plays all eight cards without errors (1.86 ms to the bus frame), its pads and encoder select the sounds (midi.md 2) | start a stored piece from the keyboard; the TPS2051C fault path |
| 5 V power path | runs on USB-C and the lab supply | inrush; polyfuse, TVS, power jumper |
| J6 (USART1) | not fitted | fit; the USB suite's "USART1 still answers" |
| End-to-end latency | USB-MIDI → execution frame 1.02–1.98 ms | USB-MIDI → audio edge on the scope |
| Carrier residue | −74 dB per card by design | beats of the eight 187.5 kHz carriers (wideband capture, all cards holding notes) |
| Left output noise | −87.6 dBFS rms (accepted); L floor 5–10 dB above R above 2 kHz | 192 kHz spectrum; interface as probe on MIX_L |
| R73 | lifted for the hum test; **re-soldered 2026-12-12** | done |

Rev 0.2 notes: SYNC over solid GND, a test point on MIX_L, care with the TSSOP-20 corner pins.
