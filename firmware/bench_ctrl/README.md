# Bench controller (CH32V203 development board)

Stand-in for the backplane's controller on a CH32V203 development board: the master of the voice bus
([docs/bus.md](../../docs/bus.md)) for one voice card (plus up to 7 virtual voices for load tests), a USB-MIDI + CDC
device, and an Ardulink-compatible SWIO programmer through which `minichlink` flashes and debugs the voice card, the
path the backplane will use to update its cards. The full pin and command reference is the header of
`bench_ctrl.c`; as built and measured: bus.md section 9, [docs/controller.md](../../docs/controller.md) section 5.

| Function | Pins | Notes |
|---|---|---|
| SYNC, frame clock | PA8 (TIM1 CH1) | 1 kHz from the 8 MHz crystal (PLL x 18 = 144 MHz); FRAME packet per rising edge |
| Voice bus | PB10 TX, PB11 RX (USART3) | 1 Mbaud, DMA both ways; timed events, enumeration, refreshes |
| NRST (bench check) | PB12 | *[2026-10-20]* command `N n`: push-pull low for n ms, then high, as the backplane's 74HC595; `N 0` releases it. Wired to the EVT V006's reset pin, PA7 on its QFN-32 (`bustest.py nrst`) |
| SWIO bridge | PB13 | WCH one-wire debug protocol, bit-banged; needs a 1–2.2 kΩ pull-up on the bench |
| PC port | PA9 / PA10 (USART1, 115200) | Ardulink protocol and the bench commands (`e` MIDI, `b` packets, `S` status, `V` voices, `G` load generator, `L` bus load, `U` USB status, ...) |
| USB | PB6 / PB7 (USBFS) | composite USB-MIDI + CDC (the CDC port carries the same commands as USART1); the development board wires its USB-C to USBFS |
| USB host (`USBH=1`) | PB6 / PB7 (USBFS), PB8 HOST_EN, PB9 HOST_FLT_N | [2026-10-20] USB-MIDI host (`usbhost.c`): root port, full / low speed, MIDI streaming IN (and OUT); the packets enter the same MIDI → bus path; the USB device then on USBD (PA11 / PA12); bench commands `H`, `h`, `I` |

## Backplane build (`make BP=1`)

*[2026-11-28/29]* The same firmware on the TouchSynth Poly backplane rev 0.1 (docs/backplane.md), its controller until
the real one is written: the USB device on the USB-C port (USBD), all eight slots.

| Function | Pins / command | Notes |
|---|---|---|
| SWIO bridge on any slot | PA2–PA7, PB12, PB13; `W k` | `W k` selects slot k's SWIO line for the Ardulink bridge (`minichlink -C ardulink -c <CDC>`) and for `N`; the other lines stay open drain, released |
| NRST through the 74HC595 | SPI1 remap (PB3 SCK, PB5 MOSI), PC13 latch, PC14 OE_N | all cards held in reset at start-up; QA = slot 1 |
| Enumeration | `n`, `N ms` | slot by slot as in bus.md 6 (address = slot − 1), ASSIGN up to 1000 ms per slot; `n` from reset for all slots; `N ms` holds slot `W` and every slot outside the card list in reset for ms (at least 20) and enumerates them. A slot leaves the list on the first SWIO register write (a debugger restarts the card unaddressed) |
| Requests | `R what arg` | to the card in slot `W` (to the unaddressed card if that slot has none) |
| SYNC pulse | `Y w` | SYNC high time in µs (1–500); **2 µs by default in this build** (the 50 % square put 1/3/5 kHz into the left line out: docs/bringup_backplane.md); gaps (`g`) through the preload |
| SYNC edge speed | `K s` | PA8 output speed 1 = 10 MHz, 2 = 2 MHz, 3 = 50 MHz (no audible difference) |
| Status line `S` | | adds `cards` (bitmask), `slot` (being enumerated), `swio` (`W`), `nrst` (the 595's outputs) |

Flashing a card through the backplane: `W k`, then `minichlink -C ardulink -c <CDC> -w card.bin flash -b` (38 KB in
7–9 s over USB), then `N 10`. Procedure for new cards: `tools/card_bringup.py` (docs/card_bringup.md). The backplane
has no USART1 header yet (J6 not fitted): the tests run with `--port <CDC>`.

*[2026-12-12]* `make BP=1 USBH=1` adds the USB-MIDI host on the backplane's USB-A port (J2), tested with an Arturia
MiniLab 3 (docs/bringup_backplane.md section 6). In this build the controller starts with all eight voices poly and
maps the keyboard's pads (notes 36–51 on channel 10), encoder (CC 114, relative) and encoder press (CC 115) to
program changes and a panic (docs/midi.md 2, "Keyboard controls"); only the host's packets are mapped. `h 6` prints
the last 32 USB-MIDI packets the host received (hex), to read the assignments of another keyboard.

## Build and flash (WSL)

```
make                       # USB on USBFS (PB6 / PB7), 1 Mbaud bus
make USB=usbd              # USB on USBD (PA11 / PA12, the backplane's device port; enumerated in the USBH self-loop)
make USBH=1                # [2026-10-20] USB-MIDI host on USBFS (PB6 / PB7) + the USB device on USBD (PA11 / PA12)
                           # (make clean first when switching between these builds: the options are not tracked)
make BUS_BAUD=2000000      # 2 Mbaud bus (the card must be built with the same BUS_BAUD)
make BP=1                  # [2026-11-28] the backplane rev 0.1 (implies USB=usbd; see above)
minichlink -w bench_ctrl.bin flash -b     # WCH-LinkE on the V203's SWD
```

The build targets the CH32V203C8T6 (64 KB flash, 20 KB SRAM).

## Tests (lab PC, see `tools/`)

`tools/bustest.py all` (17 bus checks; also `latency`, `load`, `stress`, `counters`) and `tools/usbtest.py all`
(enumeration, CDC, USB-MIDI through ALSA, floods, latency, SYNC jitter, re-plug, reset). The host build: `tools/hosttest.py`
(idle / attach detection, the pull-down probe, enumeration, the loop test with the controller's own USBD device wired
to its host port, a keyboard, SYNC on the scope) over the bench port. The voice card is built
with `make BOARD=card BUS_TX_PP=1` in `firmware/voice` (the bench return line has no pull-up).
