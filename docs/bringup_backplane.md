# Backplane: bring-up, part 1 (3.3 V side)

The backplane (rev 0.1, silkscreen 2026-10-20, V203 assembled by JLCPCB, SPI flash hand-soldered) on the bench on
2026-11-28. This is the first step of verification stage V3 ([design.md](design.md) section 6): the controller and
everything on its 3.3 V rail, **powered only by the WCH-LinkE** (3.3 V on the SWD header J5), no 5 V supply, no USB
cable, no card in a slot. The same results are in the design report
([report/touchsynth_poly_report.pdf](report/touchsynth_poly_report.pdf), section Verification).

![Backplane on the bench](figures/bp_photo.jpg)

*The backplane on the bench: the WCH-LinkE (front left) on the SWD header J5 by a 5-wire ribbon, all 8 slots
empty, PWR (red) and ACT (yellow) lit at the left edge. Two voice cards lie beside it, not plugged in.*

## Summary

| Area | Result | Verdict |
|---|---|---|
| MCU, programming | CH32V203 (64 KB, UID 7ca5abcd-e6cbbe59) answers over SWD at 3.3 V from the LinkE; read protection off, option bytes at default, flash blank; test firmware flashed | pass |
| Supply | VDD 3.293 V (VREFINT, 64 samples); PWR LED lit | pass |
| Crystal Y1, PLL | HSE ready 2.10–2.11 ms after HSEON (5 starts); PLL × 18 on the HSE locks; core clock **−6 … +9 ppm** against the lab PC (NTP, 4 runs of 30 s) | pass |
| HSI (boot clock) | +0.76 … +0.85 % against the crystal and the lab PC (factory trim ±1 %: inside, but 0.8 % off) | pass, note |
| SPI flash U7 (SPI1 remap PB3/PB4/PB5, CS PA15) | BY25D16 (JEDEC 68 40 15, 2 MB), blank (all 2 MB read at 36 MHz in 1.14 s); top 4 KB sector erased in 37–39 ms, 16 pages programmed in 0.51 ms each, verified at 9 and 36 MHz without error, erased again | pass |
| Activity LED (PB2) | on / off as commanded (camera) | pass |
| Pull-ups and pull-downs | SWIO 1–8 (1 k), RETURN (1 k), FLASH_CS_N, SR_OE_N, HOST_FLT_N (10 k) high against the internal pull-down; LED_ACT, HOST_EN, VBUS_DET low against the internal pull-up / pull-down as designed | pass |
| Shorts | 31 nets, each driven low and high against the internal pulls of all others: no coupling among the slot, bus, SPI, 595, UART and spare nets | pass |
| USB nets | host D−/D+ (PB6/PB7) held low, USB-C D−/D+ coupled to each other and to VBUS_DET while VBUS is absent: the SRV05-4 ESD arrays on unpowered VBUS rails (section 4), not shorts | explained, confirm with USB |
| Mix taps (PA0/PA1) | 1.552 / 1.550 V = VREF × 27/42 (VREF 2.403 V from VDD): VREF and both summing amps at their DC point | pass |
| +5V rail | the mixer runs from +5V, yet works here: +5V is back-fed from +3V3 through the LDO (section 5) | measure |
| Not tested yet | 5 V input, polyfuse, TVS, power jumper, inrush, USB device and host, 74HC595 outputs (NRST), SYNC / BCAST / CLK at the slot pins, bus with a card, SWIO programming from the controller | open |

![Backplane bring-up results](figures/bp_bringup.png)

*(a) Absolute clock: arrival time of the test firmware's `tick k` lines on the lab PC (NTP-disciplined) minus
k seconds. On the HSI PLL the V203 runs 0.77 % fast; on the crystal the line is flat (−6 ppm). (b) The activity LED
on and off. (c) Pin test: the level of each net with the V203's internal pull-up and pull-down; orange frames mark
the two readings that differ from the schematic (USB host D−/D+, section 4); the drive test's couplings are listed
below.*

## 1. Set-up

- WCH-LinkE (serial D7DB8F065CB6, firmware 2.18, the one from the bench controller) on J5 (SWDIO, SWCLK, 3.3 V,
  GND), `minichlink -3` switches its 3.3 V output on. No other supply; the USB-C and USB-A ports are empty; the
  power jumper as delivered.
- Test firmware `firmware/bp_test` (ch32fun, `make` in WSL), flashed with `minichlink -3 -w bp_test.bin flash -b`.
  It boots on the **HSI** (PLL × 18 = 144 MHz), so a dead crystal cannot hang it, and takes commands over the SWD
  console (`minichlink -T`, `tools/synthtest.py`): `id`, `clk`, `tick`, `adc`, `led`, `pins`, `usbc`, `fid`,
  `fread`, `fscan`, `ftest`, `sr` (the header of `bp_test.c`).
- Logs in [results/backplane/](results/backplane/): `bp_test.log` (one full run), `bp_clock.log` (3 × HSI / HSE),
  `tick_hsi.txt`, `tick_hse.txt` (arrival times for the figure). Figure: `python tools/bp_figures.py`.

## 2. Clock

`clk` switches the HSE on and waits for HSERDY (2.10–2.11 ms in 5 starts). It routes the HSE to MCO on PA8 and
counts it with TIM1 in external-clock mode against SysTick (40 windows of 5 ms). Then it moves the PLL source from
the HSI to the HSE, keeping × 18 and 144 MHz, and measures the HSI the same way:

| | run 1 | run 2 | run 3 |
|---|---|---|---|
| HSE in the HSI time base | −8130 ppm | −8093 ppm | −8162 ppm |
| HSI in the HSE time base | +8225 ppm | +8066 ppm | +8065 ppm |
| product − 1 (consistency) | +28 ppm | −92 ppm | −163 ppm |

The ratio only says that one of the two is 0.8 % off. The absolute reference is the lab PC.
[tools/bp_tick.py](../tools/bp_tick.py) has the firmware print a line every 144 × 10⁶ SysTick cycles for 30 s, and
fits the host arrival times with a median of pairwise slopes. The debug link delivers about one line per run up to
0.9 s late, and a least-squares fit followed it, so the median is used. The other lines scatter by 0.1–0.4 ms.

| Clock | runs (30 s each) |
|---|---|
| HSI PLL | +7603, +7757, +7601, +7651 ppm |
| HSE PLL (crystal) | +9, +2, 0, −6 ppm |

So **the crystal is right** (the spread is the method's, about ±10 ppm), and the V203's HSI is 0.77 % fast,
inside its ±1 % factory trim. The design uses the crystal for SYNC (backplane.md 2), and the bus firmware has to
switch to it before SYNC starts. The HSE start-up of 2.1 ms is short, so ch32fun's HSE start-up, which has no
timeout, is acceptable for the bus firmware. The PLL locked within 14 µs of PLLON in every run.

## 3. SPI flash

The fitted part is the **BY25D16** (Boya, 16 Mbit): JEDEC `68 40 15`, unique ID `50234952b89b9e0c`. It does not
answer the Winbond-specific reads, so SR2 / SR3 (0x35 / 0x15) and SFDP (0x5A) read `ff`. SR1 is `00` (no block
protection). The whole 2 MB reads blank: one continuous 0x03 read at 36 MHz took 1.14 s, which is 1.8 MB/s, limited
by the polled byte loop. `ftest` on the top sector (0x1FF000):

| Step | Result |
|---|---|
| sector erase (0x20), 4 KB | 38.7 / 37.2 ms (two erases), all `ff` after |
| page program (0x02), 16 × 256 B | 0.51 ms mean, 0.514 ms max |
| read back at 9 MHz and at 36 MHz | 0 bytes wrong |
| erase again | all `ff`: the sector is left blank |

The 74HC595 shares SCK and MOSI. Its OE_N stayed high (external 10 k), so the flash traffic never reached the NRST
lines.

## 4. Pins

`pins` sets every test net to the internal pull-up, waits 5 ms and reads it. Then it drives each net low in turn
and reads all the others. It repeats this with the internal pull-down and the nets driven high. A 1 k or 10 k
external pull-up reads high even against the internal pull-down, and a floating net follows the internal pull.
Each driven net must read back its own level (all did). A net that changes when another one is driven is reported
as a coupling. The figure shows the levels.

- **All as designed:**
  - the 8 SWIO pull-ups;
  - RETURN, FLASH_CS_N, SR_OE_N and HOST_FLT_N;
  - LED_ACT (10 k pull-down);
  - HOST_EN (100 k) and VBUS_DET (33 k), low against the internal pull-down;
  - the floating nets SYNC, BCAST, CLK, PB0, PB14, PC15, UART TX/RX, SPI, SR_LATCH and the USB-C D−/D+, which
    follow the internal pull.
- **No coupling** among the slot, bus, SPI, 595, UART and spare nets. A solder bridge between neighbouring MCU pins
  on any of these would show up here.
- **USB host D−/D+ (PB6/PB7) read low even with the internal pull-up.** The SRV05-4 U5 has a steering diode from
  each data line to VBUS_HOST. That rail is behind the TPS2051C, which is off and unpowered, and carries a 2.2 k
  LED load, so it sits near 0 V. The pull-up current flows into it and the lines sit at a diode drop. In use
  VBUS_HOST is at 5 V when the port is on, and the diodes are reverse-biased.
- **USB-C:** driving VBUS_DET low pulls D− and D+ low, and driving D− or D+ high pulls the other one high. The
  `usbc` diagnostic shows the coupling only while VBUS_C is held low or left floating. With VBUS_DET driven high,
  which pulls VBUS_C up through the 22 k, the two lines are independent. The common node is the VBUS rail of the
  SRV05-4 U3, which is unpowered without a cable. A short between D− and D+ would not depend on VBUS_C.
  **Confirm** in the USB test: enumeration at full speed with a cable, VBUS_C at 5 V.

## 5. Mix taps and the +5V rail

The ADC reads the mix taps PA0 / PA1 at 1.552 / 1.550 V. VDD comes from VREFINT, 1.20 V typical. The design value
is VREF × 27/42, with VREF = VDD × 27/37 = 2.403 V, giving 1.545 V, within 0.4 %. So VREF and both MCP6002 summing
amps sit at their DC point.

The MCP6002 rail VA_MIX comes from **+5V** through 47 Ω, and no 5 V is connected. It still works, so +5V must be
powered from +3V3, most likely backwards through the XC6206 LDO. A PMOS LDO has a body diode from output to input,
which would put about 2.7 V on +5V_IN, +5V, the slots' 5 V pins and their capacitors. The LinkE then charges and
supplies all of that.

- **To measure:** the voltage on +5V (slot pin 1 or a 47 µF capacitor) with only the LinkE connected.
- **Before the 5 V tests,** switch the LinkE's output off (`minichlink -t`) or disconnect its 3.3 V wire. Then the
  LinkE does not fight the LDO, and the inrush and current measurements see only the board.

## 6. First power-up on 5 V (2026-11-28, 20:00)

The user's 5 V lab supply on the external 5 V header, the jumper set to the external input. The current is about
**10 mA**, read on the supply, with the V203 running `bp_test` at 144 MHz and the PWR LED on. The LinkE stays on SWD
with its 3.3 V output **off** (`minichlink -t`). The V203 still answers, so it runs from the board's LDO. Log:
[results/backplane/bp_test_5v.log](results/backplane/bp_test_5v.log).

| Check | Result |
|---|---|
| +3V3 from the LDO | VDD 3.291 V (VREFINT), against 3.293 V from the LinkE |
| Mix taps | 1.551 / 1.548 V, unchanged |
| Crystal, PLL | HSE ready after 2.09 ms, PLL on the HSE locks; HSE / HSI ratio as on 3.3 V |
| SPI flash | `ftest` PASS; sector erase now 35–36 ms |
| Pins | all levels as designed, **now including the USB host D−/D+**: with the TPS2051C's input powered, its off output no longer drags VBUS_HOST and with it the steering diodes of U5. The USB-C D−/D+ coupling (no cable, VBUS_C = 0) is unchanged. |
| Host port power | `host 1`: HOST_FLT_N stays high (no fault), and the yellow host LED lights; seen as its glow under the USB-A shell on the close-up camera. `host 0` switches it off. Supply current 10 mA with the port off, 11–12 mA with it on (the supply's display, 1 mA resolution): the host LED (about 1.4 mA from 5 V through 2.2 k) plus the TPS2051C's supply current, no load on the port. |

### Slot outputs SYNC and CLK

Scope CH1 on slot 1 pin 9 (SYNC), CH2 on pin 15 (CLK, through the effects-slot 0 Ω), both with **1× probes**. The
probe positions were confirmed electrically. `toggle <net>` drives one net at 1 kHz: SYNC moved CH1 (5.5 Vpp with
ringing) and CLK moved CH2. BCAST, RETURN, SWIO_1 and UART_TX moved neither by more than 0.16 V. Commands: `clk`
(crystal), `sync 1` (TIM1 CH1, 1 kHz), `clk24 1` (TIM3 CH4, 144 MHz / 6). Screenshots:
[scope_sync_clk.png](results/backplane/scope_sync_clk.png), [scope_clk24.png](results/backplane/scope_clk24.png).

| Output | Result |
|---|---|
| SYNC, pin 9 | **1000.0 Hz** on the crystal (1008 Hz on the HSI: its +0.8 %), duty 50.0 %, 0 to about 3.3 V, edges 10–40 ns |
| CLK, pin 15 | **24.0 MHz**, duty 49.4 %, 0.56–2.56 V, rise and fall 9 ns: the 1× probe (about 100 pF, a few MHz of bandwidth) rounds and shrinks it |
| crosstalk | 24 MHz rides on the SYNC trace at 1.3–1.4 Vpp, and SYNC's edges appear on CH2. With 1× probes and their long ground leads this is most likely the probes, not the board. Re-measure with 10× probes and short ground springs before judging it. The CLK option is off by default (backplane.md 2). |

### +5V and BCAST

CH1 on a slot's +5V pin, CH2 on slot pin 10 (BCAST), both 1× probes. No multimeter was at hand. The scope's DC
accuracy is a few percent, so the DC level is only indicative. Script: [tools/bp_5v_bcast.py](../tools/bp_5v_bcast.py).

| Quantity | Result |
|---|---|
| +5V at the slot, DC | **4.91 V** mean (4.83–4.95 V including noise), at about 10 mA total |
| +5V ripple and noise | 4.3–4.5 mV rms; 67 mVpp at 1 ms/div, 42 mVpp at 1 µs/div (1× probe, 20 mV/div AC) |
| BCAST, `bcast` (0x55 at 1 Mbaud, USART3 TX on PB10) | 0 to 3.23 V, bit width 992 ns high and 993 ns low (1000 ns on the HSI's +0.8 %: the console run did not switch to the crystal), rise 34 ns through the 33 Ω and the 1× probe; 600 001 bytes in 6 s = the full 100 kbyte/s, so the UART keeps up back to back |

BCAST read 0 V when idle because `bp_test` leaves PB10 as a floating input. In the bus firmware the UART holds it
high.

### NRST through the 74HC595

CH1 on slot 1 pin 12 (NRST_1). [tools/bp_nrst.py](../tools/bp_nrst.py) walks a single 1 and then a single 0
through the 8 bits (`sr <hex> 1`: SPI MSB first, latch PC13, OE_N PC14 low) and reads the mean level:

- **Slot 1 follows QA and only QA:**
  - QA high gives 3.24 V; any other single 1 leaves it at 0 V.
  - QA low gives 0 V while the other seven are high; any other single 0 leaves it at 3.24 V.
- This matches the schematic (NRST_Q: slot 1 = QA, pin 15). The other seven outputs do not reach slot 1 pin 12, so
  there is no short to a neighbouring NRST line here.
- With OE_N high (outputs off) the pin reads 0 V. The scope's 1 MΩ cannot tell high impedance from low. A card's
  own pull-up will show it.
- Slots 2–8 (QB…QH) not probed: the bare PCB was electrically tested by the fab, so the traces are taken as good; their outputs get exercised once cards sit in those slots.

### USB device port (USB-C)

USB-C to the lab PC; the board stays on the lab supply (jumper on the external 5 V). In `bp_test` with the cable
connected:
- VBUS_DET reads high.
- D−/D+ read low against the internal pull-up: these are the host's 15 kΩ pull-downs.
- **The D−/D+ coupling of section 4 is gone.** This confirms its cause, the SRV05-4's unpowered VBUS rail.

Firmware: the bench controller with the USB device on USBD, `make USB=usbd` in `firmware/bench_ctrl`
(`bench_ctrl_usbd.bin`). Its other pins match the backplane: SYNC PA8, bus PB10/PB11, USART1 on J6, and PB12/PB13,
which are SWIO 7/8 here, open drain and released.

The control channel of `tools/usbtest.py` is normally USART1 through the LinkE. It is not wired to J6 here, so the
tests ran with `--port` set to the board's own CDC port. Log: [usb_device.log](results/backplane/usb_device.log).

| Test | Result |
|---|---|
| enumeration | 1209:0001 "TouchSynth Poly", serial = the V203's UID, **12 Mbit/s full speed**, one configuration; MIDI streaming → snd-usb-audio, CDC → cdc_acm; ALSA card "TouchSynth Poly MIDI 1", `/dev/ttyACM1` |
| firmware view | USBD configured at its address, DTR set; status and USB counters read over the CDC port |
| USB-MIDI round trip | the universal identity request (MIDI OUT) answered on MIDI IN after 0.3 ms |
| not run | `pins` and `replug` detach USB, which kills their own CDC control channel (needs USART1 on J6); `midi` (notes, patch, ctrl), `flood`, `cdc` and `latency` read a card's counters (needs a card) |

### One card in slot 1: the voice bus

A voice card (UID fa97abcd-6286bc22, firmware 3) went into slot 1, the effects slot. Its pins 14 and 15 still carry
SWIO_1 and CLK through the default 0 Ω resistors. The card runs the plain card build, with RETURN open drain against
the backplane's 1 kΩ pull-up. Supply current: **23 mA** (10 mA without the card). The backplane runs the bench
controller (`make USB=usbd`), and the tests ran over its CDC port (`--port`). J6 is not fitted, so there is no
USART1. Logs: [bustest_slot1.log](results/backplane/bustest_slot1.log),
[usbtest_slot1.log](results/backplane/usbtest_slot1.log).

- **Enumeration:** the controller found the card (HELLO) and configured it; the card reports **synced**, its HSI
  trimmed against the backplane's crystal SYNC.
- **Bus tests** (`bustest.py enum notes patch ctrl crc repair late config sync`): **15 / 15 PASS**:
  - HELLO, STATUS;
  - program change, note on / off, a phrase of 790 packets without an error;
  - patch slots, modal strikes, CTRL / PARAM;
  - CRC rejection, a damaged packet, VOICE_STATE repair, late / far events, CONFIG;
  - SYNC gaps of 3 and 40 frames, the card relocking.
- **USB with the card** (`usbtest.py midi flood latency cdc`): all PASS:
  - the same note / patch / ctrl checks as USB-MIDI;
  - the flood: 20 000 messages, all arrived, the bus saturated as expected; unmapped CCs at 132 000 events/s;
  - latency: USB-MIDI arrival → execution frame edge 1.02–1.98 ms, as expected for L = 2;
  - CDC: 7342 commands/s back to back.
  
  Only the last CDC check failed, as expected: "USART1 still answers" needs J6.
- **Card counters:**
  - CRC and framing errors only from the tests' own corrupted packets;
  - 648 → 484 bytes of stack free after the modal strikes;
  - **5 SYNC glitches** from start-up, none added during the tests.

Not done yet:
- reset of the card through the 74HC595 (the bench controller's `N` drives PB12, the dev board's wiring);
- SWIO programming from the controller (its bridge is on PB13 = slot 8, the card sits on PA2);
- the card's audio through the mixer to the line out;
- the latency against the scope.

### Backplane controller firmware, a second card programmed in its slot

`firmware/bench_ctrl` gained a backplane build, `make BP=1` (`bench_ctrl_bp.bin`; it implies the USB device on
USBD):
- **SWIO bridge on any slot:** `W k` selects slot k's line (PA2–PA7, PB12, PB13, all open drain and released when
  not selected).
- **NRST through the 74HC595:** SPI1 remap, latch PC13, OE_N PC14. All cards are held in reset at start-up.
- **Enumeration as in bus.md 6:** release slot k, from 120 ms on ASSIGN (k − 1) to dst 0x00 every 10 ms, at most
  300 ms. Released slots stay released. The development board's repeated ASSIGN while running is gone.
- **`N n`:** slot `W` held in reset for n ms, then enumerated on its own.
- **`n`:** everything again from reset.
- **Status line:** adds `cards` (bitmask), `slot`, `swio` and `nrst`.

A second voice card, **blank**, went into slot 2 (power off while plugging).

| Step | Result |
|---|---|
| start-up | the card in slot 1 found, slot 2 silent (blank), slots 3–8 empty; all NRST released (`nrst 255`) |
| `W 2`, `minichlink -C ardulink -c <CDC> -i` | slot 2's V006 answers through the backplane: UID fa91abcd-6280bc22 (slot 1: fa97abcd-6286bc22) |
| flash `card_20261128_cal3.bin` (35 420 B) through the backplane's CDC port | **5.1 s** (the development board's USART1 at 115200 Bd: about 40 s) |
| read back | **identical**, 1.9 s |
| `N 10`: slot 2 reset through the 74HC595, enumerated | HELLO, `cards 3` |
| `n`: all held in reset, then slot by slot | both cards found, done after **3.2 s** (2 cards, 6 empty slots of 0.42 s each); card 1 synced afterwards |
| supply current | **35 mA** with both cards running (23 mA with card 2 blank, 10 mA without cards): about 12–13 mA per idle card |

### Audio through the mixer, first look (UMC202HD on the line out)

The UMC202HD records the line out: L → input 1, R → input 2, LINE, PAD and gain set by the user, the PAD probably
pressed. On its first USB port the lab PC's control transfers to it failed (−71). On a second port the first
enumeration failed the same way, the second one worked. [tools/bp_audio.py](../tools/bp_audio.py) maps MIDI
channel 1 → slot 1 and channel 2 → slot 2 (`V 2`, parts), selects preset 23 (lead_dac) and records 15 s at 48 kHz:

| Section | L / R rms | Line |
|---|---|---|
| silence | −89 / −98 dBFS | |
| slot 1, A3 | −62.5 / −64.4 dBFS (peak −53) | 220.0 Hz |
| slot 2, E4 | −89 / −98 dBFS: **nothing** | |
| both | as slot 1 alone | 220.0 Hz |

- **Level:** low, but probably the input chain, not a fault: the mixer's gain is 0.357 per card, plus the
  interface's −20 dB PAD at minimum gain. Repeat with the PAD released.
- **Slot 2 is silent, and the cause is on card 2 itself:**
  - It enumerates and is synced; with `R` now going to slot `W`, its own STATUS and COUNTERS read back.
  - A NOTE_ON on channel 2 reaches it: gate 1, the pitch of E4, preset 23, its DAC renders without underruns.
  - Through its SWIO console (bridged by the backplane, `W 2`), VCAOUT rests at 2.50 V (1859 counts) like card 1.
  - With the filter at full resonance and the VCA open (`cv res 4095`, `cv vca 3236`, CV_CUT 1500 / 2000 / 2500),
    **it does not self-oscillate**: 1–2 mV rms of noise at the loopback. Card 1 gave 0.72–0.79 Vpp in the same test.
  - So card 2's analog core (ladder, its supply or the VCA) does not work. This is a bring-up item for card 2, not
    for the backplane. Card 2 has no calibration record (`cal valid 0`), which is expected for a new card and not
    the cause.

**With the PAD released** (gain still at minimum) and the timeline aligned to the first recorded audio (`arecord`
starts about 2 s late):

| Section | L / R rms | Line |
|---|---|---|
| silence | −71.1 / −94.8 dBFS | **1000 Hz** (L) |
| slot 1, A3 | −43.8 / −45.7 dBFS (peak −34) | 220.0 Hz |
| slot 2, E4 | as silence (card 2) | 1000 Hz |
| both | as slot 1 | 220.0 Hz |

L is 1.9 dB louder than R for card 1 at its pan centre. On the card's own line out this was 0.25–0.42 dB, so the
mixer channels and the interface's two gain knobs (both at minimum, not matched) remain to be separated.

**SYNC in the left channel.** [tools/bp_hum.py](../tools/bp_hum.py) records the silence with SYNC running and
inside a 10 s SYNC gap (`g`: FRAME packets continue, the cards tick on SysTick):

| | L rms | L at 1 / 2 / 3 / 4 / 5 kHz | R rms | R at 1 / 3 / 5 kHz |
|---|---|---|---|---|
| SYNC running | −71.1 dBFS | −82 / −111 / −82 / −105 / −82 | −94.8 | −112 / −112 / −112 |
| SYNC gap | −90.0 dBFS | −115 / −109 / −107 / −105 / −104 | −96.1 | −130 / −132 / −134 |

- **The cause is SYNC itself**, not the cards' 1 kHz control tick or the bus traffic:
  - only odd harmonics at an equal level: SYNC's 50 % square;
  - they disappear in the gap.
- **It enters the left path:** R is about 30 dB lower. On the slot connector pin 9 (SYNC) sits next to pin 7
  (AUDIO_R), not pin 5 (AUDIO_L). So the coupling is probably on the backplane: the SYNC trace along the L sends or
  the L summing node, or a shared ground return.
- **27 dB below a note** at this gain: too much for a synth.
- **To find:**
  - the same with no card (L summing node vs. card);
  - the scope on the mix tap / line out L (edge-synchronous spikes);
  - the layout: SYNC's route against MIX_L / SUM_LN.
  
  Possible fixes:
  - slower SYNC edges (the 33 Ω series resistor up, or a few hundred pF at the source);
  - a guard on the layout.

**Narrowing it down** (cards pulled, [hum_nocards.txt](results/backplane/hum_nocards.txt)):

- **Without cards** the lines stay, slightly stronger (1 / 3 / 5 kHz at −80 dBFS on L, −110 on R; gone in the gap).
  So the cards are not part of the path.
- **Edge speed:** PA8 at 50, 10 or 2 MHz output speed (bench_ctrl `K`, [tools/bp_hum_speed.py](../tools/bp_hum_speed.py))
  makes no difference. This is expected, since nanosecond edges look the same below 20 kHz.
- **Spectrum:** the odd harmonics are at an **equal** level, where a square falls off as 1/n. This is the
  differentiated square: a coupling with a high-pass character, a small capacitance or a loop.
- **Layout** ([hw/coupling_check.py](../hw/coupling_check.py) for tracks,
  [hw/coupling_pads.py](../hw/coupling_pads.py) with KiCad's pcbnew for all copper):
  - SYNC / SYNC_O come no closer than 2.5 mm to any left-channel net (AUDIO_L, MXL, SUM_L, MIX_L, LO_L, LINE_L,
    ADC_L, VREF, AUDIO_GND, FX).
  - Their only close neighbours are the **AUDIO_R** pins next to pin 9 on every slot connector (0.85 mm), and R is
    the clean channel.
  - So direct coupling on the backplane is unlikely.
- **Remaining suspect: a ground loop through the measurement.** Backplane GND → the line cable's L shield → UMC input
  1 → UMC USB → lab PC → the backplane's USB-C cable → backplane GND (and through the scope's ground clips to mains
  earth). SYNC's return currents in the board's ground drive it, and the shield that carries the loop current shows
  it in one channel only.
- **The loop tested** ([tools/bp_silence.py](../tools/bp_silence.py), no cards):
  - backplane USB-C unplugged, scope grounds off: **unchanged** (L 1 / 3 / 5 kHz at −79.8 / −79.9 / −80.0 dBFS, R
    about −110);
  - the two cables swapped at the interface: **the lines move to input 2** with the board's L output (−81.7 dBFS
    there, input 1 now at −107).
  
  So it is neither a ground loop through the lab PC or the scope nor the interface's channel 1. It comes out of the
  board's L output (or the Y cable's L leg).
- **Mixer** (S12, `backplane.py`): a differential mirror on both sides. Card L → 10 µF → 56 k → SUM_LN; each slot's
  AUDIO_GND → 10 µF → 56 k → SUM_LP, which also sits on VREF through 20 k. Both are nodes of about 5 kΩ: femtofarads
  of coupling, or a magnetic loop from SYNC, give exactly this flat, differentiated spectrum. The two copper checks
  cannot see that.
- **Scope, averaged over 256 SYNC edges** ([tools/bp_spike.py](../tools/bp_spike.py),
  [tools/bp_spike_fit.py](../tools/bp_spike_fit.py); 10× probes, no cards):
  - **AUDIO_L pin of an empty slot, SYNC probe on pin 9 of the same slot:** ±265 mV, decaying with 1/e after 1.2 µs
    (56 kΩ × about 21 pF), ±0.44 µV s per edge, about 2.4 pF of coupling.
  - **The same with the SYNC probe moved to TP SYNC:** the tail is gone (+0.001 / −0.022 µV s). Only a 12 MHz
    ringing burst of ±115 mV for about 1 µs remains, which averages out (ground bounce through the probe's ground
    lead).
  - So the big spike was **probe-to-probe coupling** (the two probe tips side by side on pins 5 and 9). On the board
    the slot's AUDIO_L pin is not where SYNC enters.
  - **TP MIX_L:** at the rising edge nothing above about 2 mV within 20 µs.
  - The falling-edge captures and part of the later runs were not valid: the scope stayed in WAIT, and AC coupling
    was still settling after the range changes; the holdoff had been set to 1.5 ms on the scope.
  - **Power from USB-C** instead of the lab supply (all grounds through the lab PC), cables still swapped: the
    board's L output (input 2) carries 1 / 3 / 5 kHz at −81.7 / −81.8 / −81.9 dBFS, the same as before. The SYNC gap
    removes them, and R (input 1) stays at −107 dBFS. So the supply and its leads are not the path either.
  - **Layout, return paths** ([hw/coupling_plot.py](../hw/coupling_plot.py) →
    [figures/bp_sync_layout.png](figures/bp_sync_layout.png)):
    - In1 is a solid GND plane. **In2 is split: +3V3 above y ≈ 42 mm, GND below.**
    - SYNC_O / SYNC leave the MCU on vias at x ≈ 55–58 mm and run on **B.Cu**, whose reference is In2, down into the
      slot row. They **cross the In2 split**, so each edge's return current has to change planes through the
      nearest decoupling capacitors.
    - The **left** path's branch from U8 to the MCU's ADC divider (MIX_L → 15 k at PA0) runs about 50 mm on B.Cu
      over the +3V3 part of In2 and crosses the split. MIX_R's branch runs mostly on F.Cu over the solid GND plane
      and crosses the split only briefly.
    - This is the only L/R asymmetry found so far.
    - **Test: R73 lifted** (15 k, MIX_L → ADC_L, at x 38.9 / y 34.3 mm): **unchanged**. Board L (input 2) still
      carries 1 / 3 / 5 kHz at −81.8 / −81.9 / −82.0 dBFS, gone in the SYNC gap. So neither the ADC pin PA0 nor the
      current in that branch is the path. The branch still hangs off MIX_L as an open stub (R73 to be re-soldered).
  - **Noise spectrum** ([tools/bp_spectrum.py](../tools/bp_spectrum.py), SYNC gap, no cards): the board's L output
    is noisier than R even without SYNC: +5 dB at 2–5 kHz, +7 dB at 5–10 kHz, +10 dB at 20–40 kHz. It also shows a
    faint comb of 1 kHz multiples at about −105 dBFS. So the left output stage is more sensitive or noisier in
    general. A 192 kHz recording, to look for an ultrasonic oscillation, failed (overrun) and is still to do.
  - **Size:** each SYNC line (−80 to −82 dBFS at the interface's minimum gain) is about 36 dB below one card playing
    a note (−44 dBFS rms). In total rms, L with SYNC is −69 dBFS against −88 in the gap and −94 on R. That is
    audible in quiet passages and on headphones, but not a show-stopper. It is not yet stated against the synth's
    full-scale output, since the interface is not calibrated in volts.
  - **Status at this point: parked** as a known issue for rev 0.2 (later fixed in firmware, below). Candidate fixes:
    - route SYNC over solid GND (not across the In2 split);
    - stitch the split at the SYNC crossing;
    - find the cause of the left output stage's higher noise.
    
    To resume: the interface as the probe on TP MIX_L (needs a clip cable), a level calibration, the 192 kHz
    spectrum. **R73 is to be re-soldered.**
  - **Fix in firmware: a short SYNC pulse.** The coupling acts on the edges: each injects a small impulse of the
    edge's sign. For high time w and period T the n-th harmonic is (2a/T)·|sin(π n w / T)|. The 50 % square is the
    worst case (|sin| = 1 for every odd n); with a short pulse the rising and falling edge cancel in the audio band.
    The bench controller gained `Y w` (SYNC high time, µs; default still 500).
    [tools/bp_hum_width.py](../tools/bp_hum_width.py), no cards, board L on input 2:

    | SYNC high time | board L at 1 / 3 / 5 kHz | board L rms | theory at 1 / 5 kHz |
    |---|---|---|---|
    | 500 µs (square) | −83.8 / −84.2 / −84.5 dBFS | −73.1 dBFS | 0 / 0 dB |
    | 100 µs | −94.4 / −86.3 / −84.5 | −73.4 | −10 / 0 dB |
    | 20 µs | −110.3 / −100.7 / −94.7 | −73.4 | −24 / −10 dB |
    | 5 µs | −131 / −112.2 / −103.9 | −82.3 | −36 / −22 dB |
    | **1 µs** | −120 / −109.8 / −105.9 (floor) | **−89.9** | −50 / −36 dB |
    | SYNC gap | −116 / −107 / −104 | −88 to −90 | |

    - The measurement follows the formula down to the channel's noise floor.
    - At 1 µs the left output is as quiet as without SYNC: 17 dB less noise in rms.
    - The cards use only the rising edge (EXTI RTENR) and ignore further edges within 3/4 frame, so a short pulse
      should be compatible.
    - **Verified with the two cards** ([tools/bp_sync_width.py](../tools/bp_sync_width.py),
      [bustest_sync1us.log](results/backplane/bustest_sync1us.log)):
      - At 2 µs and 1 µs both stay synced: 0 glitches, slips, SYNC gaps, CRC or framing errors in 10 s each; the
        HSI deviation reads within a few hundred ppm, as with the square.
      - The bus suite passes at 1 µs except the two SYNC gap tests. They lost one edge too many (4 / 41): the
        controller forced OC1 low during a gap and restored PWM mode in the frame interrupt about 2 µs after the
        update, when a short pulse was already over. Now the gap goes through the preload (compare value 0 in the
        missing frames, PWM mode stays on). The gap tests pass at 500 and 1 µs, with exactly 3 / 40 edges.
    - **Now the default of the backplane build: 2 µs** (`sync_w`). From power-up both cards enumerate and sync on
      it.
    - With the cards in, the left line out goes from −73.2 to **−87.6 dBFS rms**, and the SYNC lines drop to the
      floor.
    - bus.md 2 now says so.
  - **Accepted (user decision, 2026-11-28).** With the 2 µs SYNC the line out is at −87.6 dBFS rms on the noisier
    left channel, about 44 dB below one card playing a single note at the same gain, and more against the full mix.
    Board 1 (TouchSynth rev 0.1) measured −54 dB broadband re 1.33 Vpp (T12), at the limit of its 12-bit loopback,
    so the backplane is at least as good.
  - **Notes for rev 0.2:**
    - route SYNC over solid GND, not across the In2 split;
    - find why the left output stage's floor is 5–10 dB above the right above 2 kHz (the UMC itself as the probe:
      input 1 on TP MIX_L, then on LINE_L behind the 10 µF);
    - put a test point or a header on MIX_L for an audio-interface probe.

**Slot 2's audio path:** the cards swapped (card 1 in slot 2, card 2 in slot 1), SYNC 2 µs,
[bp_audio_swapped.flac](results/backplane/bp_audio_swapped.flac):
- card 1 plays E4 from slot 2 at 329.4 Hz and −43.6 / −45.6 dBFS, within 0.2 dB of its level from slot 1;
- card 2 stays silent in slot 1;
- silence −95 / −88 dBFS without SYNC lines.

So both slots' mixer inputs work, and card 2's analog core is the only fault. A two-voice audio test needs a second
working card.

Two firmware bugs in `bp_test` showed up along the way, both fixed:
- `clk24` was parsed as `clk`, which re-ran the clock measurement and stopped SYNC.
- After `clk`, TIM1 CH1 was still an input capture, which makes CH1CVR read-only. The channel mode is now set first.

### USB host port with a keyboard (2026-12-12)

Firmware: bench_ctrl `make BP=1 USBH=1` (31.6 KB flash, 9.8 KB RAM), flashed over the LinkE; the backplane's
previous image was read back first. No source change: the host driver from the development board (2026-10-20,
`usbhost.c`) runs unchanged on the backplane. Keyboard: an Arturia MiniLab 3 on the USB-A port, powered by the port.

- Enumeration at power-up: 163 ms, full speed, MIDI streaming interface 2, IN endpoint 0x81 and OUT 0x02 (64 bytes,
  interval 1 ms); HOST_FLT_N high, no fault.
- Played by hand on the default setup set from the lab PC (`V 8 0`: poly over all eight cards on channel 1, program
  24 `moog_open`): 2,691 packets, 2,798 MIDI events; no transfer errors, stalls, toggle errors or ring overflows;
  bus clean (rx_crc 0, fifo_late 0, cards 255).
- Latency from the packet's arrival to the bus frame that carries it: 1.860–1.867 ms (mean 1.865 ms over 2,689
  packets), processing at most 44 µs.

After a controller reset the setup is midi.md's default (poly on channel 1, program 1, which is quiet on the
line out: about −80 dBFS for a triad); a program change from the keyboard selects a louder sound.

## 7. Open: part 2 (5 V)

1. **Power path:** inrush (scope on the supply lead or a shunt), +5V at a slot pin, then the polyfuse, the TVS and
   the power jumper.
2. **74HC595:** NRST 2–8 with cards in the slots (slot 1 done: QA; `tools/bp_nrst.py <slot>` for a probe check).
3. **Slot outputs:** SYNC / CLK crosstalk with 10× probes; +5V with a multimeter (the scope gave 4.91 V).
4. **USB:** the device tests that need a card (`usbtest.py midi flood cdc latency`) or USART1 on J6 (`pins replug`); ~~the host port with a keyboard~~ done 2026-12-12 (section 6).
5. **Card in a slot:** the bus firmware on the backplane (bench_ctrl adapted to the backplane pins), enumeration,
   and SWIO programming of the card from the controller.
