# TouchSynth Poly

[Site](https://cpldcpu.github.io/TouchSynthPoly/)

A polyphonic analog synthesizer with up to 8 voices, played and edited from a computer over USB. Each voice is a
small plug-in card: a CH32V006 generates the oscillators digitally on a PWM DAC (187.5 kHz, sigma-delta) and
controls an analog transistor-ladder filter and VCA. A backplane with a CH32V203 holds the USB interface
(USB-MIDI), the voice bus, the 5 V supply and the stereo mixer.

[![The backplane with eight voice cards, playing](site/img/synthpop_poster.jpg)](https://cpldcpu.github.io/TouchSynthPoly/)

*The first build: eight voice cards on the backplane, playing an original synth-pop piece. The video and the
recordings are on the [project site](https://cpldcpu.github.io/TouchSynthPoly/).*

**Status (2026-12-06):** the first build runs: one backplane (100 × 100 mm, 4 layers) with eight voice cards
(50 × 50 mm, 4 layers), all eight brought up and calibrated through the backplane. The cards play together on the
voice bus, driven over USB-MIDI or from pieces stored in the backplane's SPI flash (the reset button plays the next
one, no PC needed). Recordings and a video of the synth playing are on the project page
([site/](site/README.md)). Still open: a USB-MIDI keyboard on the host port, the 5 V power path, and a
few measurements (see the remaining-work table in [docs/card_bringup.md](docs/card_bringup.md)). The design report
collects it all, including the bring-up results and the software requirements and architecture:
[docs/report/touchsynth_poly_report.pdf](docs/report/touchsynth_poly_report.pdf).

This project is a fork of [TouchSynth](https://github.com/cpldcpu/TouchSynth) (rev 0.1: a monophonic touch synth
with an analog DCO), whose history is on `master`; it is to move to its own repository, TouchSynthPoly (the
name the boards' silkscreen already carries). The digital oscillators were developed and measured on its
board 1; the analog filter and VCA are its circuits, redesigned for a single 5 V supply.

Design: cpldcpu & Claude Opus 5.5.

<img src="site/img/backplane_photo.jpg" width="70%" alt="The backplane with eight voice cards">

*The first build: the backplane with all eight voice cards, powered over USB-C, line out on the right.*

<p>
<img src="site/img/voice_iso.jpg" width="49%" alt="3D render of the voice card">
<img src="site/img/backplane_iso.jpg" width="49%" alt="3D render of the backplane">
</p>

*Left: the voice card (50 × 50 mm): CH32V006, PWM DAC, ladder filter, VCA and stereo pan. Right: the backplane
(100 × 100 mm): CH32V203, USB-C device and USB-A host ports, SPI flash, eight slots and the stereo mixer.*

## Documents

| Document | Content |
|---|---|
| [docs/report/touchsynth_poly_report.pdf](docs/report/touchsynth_poly_report.pdf) | design report (LaTeX, 105 pages): architecture, both boards, simulations, voice bus, software requirements and architecture, firmware, verification, BOM, schematics |
| [docs/design.md](docs/design.md) | requirements, architecture, budgets, verification plan, open points |
| [docs/backplane.md](docs/backplane.md) | backplane / controller PCB (0.3, drawn in KiCad) |
| [docs/controller.md](docs/controller.md) | controller plan (hardware, firmware, development path) |
| [docs/midi.md](docs/midi.md) | MIDI implementation, parts and patches (proposal) |
| [docs/bus.md](docs/bus.md) | voice bus protocol, as built and measured on the bench (section 9) |
| [docs/spec.md](docs/spec.md) | architecture: voice card, backplane, voice bus, clock synchronisation, decisions, open points |
| [app/](app/README.md) | browser app: editor, librarian, setup, card status, console; with an emulator of the instrument |
| [docs/sysex.md](docs/sysex.md) | SysEx and NRPN protocol of the host software (draft) |
| [site/](site/README.md) | project website: video, recordings, how it works, boards, bring-up |
| [docs/README.md](docs/README.md) | index of the documents, schematics, results, figures and audio |

## Repository layout

```
docs/        specification, results (CSV), figures, schematics (PDF), the design report, audio examples
sim/         ngspice studies (S8 PWM DAC, S9 oscillators, S10 5 V analog core, S11 reconstruction filter, S12 mixer,
             S13 stereo pan) and the behavioural model
firmware/    voice/: CH32V006 voice card firmware (bus receiver, voice engine, PWM DAC); bench_ctrl/: CH32V203
             bench controller (bus master, USB-MIDI + CDC, USB-MIDI host, SWIO programmer); ch32fun (git submodule)
app/         browser app (editor, librarian, console) with an emulator of the instrument
hw/          schematic / PCB generators (KiCad 10) of the voice card and the backplane; rev 0.1 for reference
parts/       JLCPCB Basic / Promotional Extended part lists
tools/       bench tools: voice bus and USB tests, SWIO console, oscilloscope recording, hardware tests, mixing
```

Constraints: JLCPCB Basic and Promotional Extended parts only, except the backplane's CH32V203 (assembled from a
JLCPCB personal stock); the voice MCUs (own stock), headers and connectors hand-soldered.
