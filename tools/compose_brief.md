# Composing a piece for TouchSynth Poly (brief for a composer)

TouchSynth Poly is a polyphonic analog synthesizer built from **eight identical voice cards** on a backplane. Each
card is one monophonic voice: digital oscillators (saw, pulse, noise, FM, a modal bank) on a PWM DAC, then an
analog transistor-ladder low-pass filter with resonance, a VCA and a stereo pan stage. The backplane controller
plays stored pieces from its flash: timed MIDI events, one MIDI channel per card.

Your job: compose **one original piece** in the style you are given, written as a Python script that produces the
event file. Look at `tools/synthpop_events.py` and `tools/showcase_events.py`: they are finished pieces in exactly
this format and show the helper functions (note, cc, ramp, program change) that work well. Reuse their structure.

## The rules

1. **Original music only.** No melodies, riffs, chord progressions or arrangements quoted from or recognisable as
   an existing piece, and nothing "in the style of" a named song. A genre is fine; a specific song is not.
2. **Eight cards, monophonic each.** MIDI channel k (0..7) drives card k+1, one note at a time. A note-on while
   another note sounds on that channel takes the card over (the envelopes retrigger; with CC 68 legato on, the
   pitch slides without a retrigger) and the old note's note-off is then ignored. So overlapping notes are allowed
   and are how legato / glide lines are written, but chords need one card per note.
   Paraphonic: `chord_dac`, `xmpad_dac`, `xmstab_dac`, `xmstr_dac` play a three-note chord on one card (see CC 102-104).
3. **Program changes** only while that card is silent (no note sounding, release tail mostly over: allow ~0.5 s).
4. **Bus budget.** Keep it to 16 MIDI messages in the same millisecond (24 is the hard limit). If a moment needs
   more (a chord on eight cards plus controllers), spread them over 1-3 ms. Controller ramps (CC 74, 11, 10, 1):
   one step every 40 ms per channel is plenty (20 ms at the fastest). Keep the whole piece under about 25 000 messages.
5. **Length** 90 to 150 s. End with a clean fade or a final chord, then reset every channel: CC 11 = 127,
   CC 10 = its pan, all notes off. After a fade to CC 11 = 0 wait at least 4 s after the last note-off before CC 11
   goes back to 127: the envelopes are still in their release, and an early reset makes the last chord audible again.
6. **Range:** MIDI notes 28 (E1) to 96 (C7); on the drum patches 32, 33, 51, 52, 55, 56: 24 to 108. The filters and envelopes are tuned for the middle; the bass patches
   sound best from about 33 to 55.
7. **Velocity matters** on most patches (level and filter-envelope depth; on FM patches the brightness).

## Output format

The script (Python 3, standard library only) writes a JSON file:

```json
{"title": "…", "poly": false,
 "programs": [p0, …, p7],           // initial program per channel (numbers from the table below)
 "pans": [64, …],                   // initial CC 10 per channel (0 left, 64 centre, 127 right)
 "events": [[t_ms, [midi bytes…]], …],   // sorted by t_ms; all messages at the same ms concatenated
 "length_ms": <last event time>}
```

MIDI bytes are raw: note on `0x90|ch, note, vel`, note off `0x80|ch, note, 0`, CC `0xB0|ch, num, val`,
program change `0xC0|ch, prog`, pitch bend `0xE0|ch, lsb, msb`. Copy the `main()` of `synthpop_events.py` for the
conversion from (time, order, message) tuples to this format.

Check it with `python3 tools/check_events.py <file.json>` (format, program changes, bus budget, ramps, length, range). It must
pass with no errors before you hand it in.

## Sounds (program numbers)

Proven on the hardware; the description says what each is good for.

| Prog | Name | Sound |
|---|---|---|
| 17 | moog_bass | three oscillators (2 saws + square an octave down), dark resonant filter, punchy bass |
| 18 | moog_lead | the same as a lead, glide, vibrato |
| 19 | moog_toccata | bright organ-like three-oscillator voice |
| 22 | acid_dac | one saw, resonant filter with accent envelope: acid bass (velocity > 100 = accent) |
| 23 | lead_dac | saw lead, glide, light vibrato |
| 24 | moog_open | three oscillators, filter wide open, organ-like sustain: chords on the poly part |
| 25 | wind_dac | filtered noise: wind, sea, risers (sweep CC 74 / 71) |
| 26 | strings_dac | saw + detuned pulse string pad, slow |
| 27 | pad_dac | soft piano-like voice, fades while held (2.5 s), 1 s release |
| 28 | ep_dac | struck electric-piano-like voice, decays over 4 s, velocity-sensitive |
| 29 | song_dac | singing melody voice: soft attack, 7-cent vibrato |
| 30 | harp_dac | plucked, dark, rings out |
| 31 | bell_dac | church bell (modal bank), long ring; the note is the strike tone |
| 32 | kick_dac | kick drum (note = pitch: ~36 is a kick, 45-60 are toms) |
| 33 | kit_dac | noise through the filter: low notes (~40-50) snare, high notes (~90-101) hi-hat; short gate = closed hat |
| 34 | stack_dac | three saws 12 cents apart, filter opening over 0.4 s: string section / brass-ish |
| 35 | fm_ep | FM electric piano (DX-style tine), velocity = brightness |
| 36 | fm_bell | FM bell, inharmonic, 2 s ring |
| 37 | fm_bass | FM bass with feedback edge, plucky |
| 38 | fm_gong | FM gong, long metallic decay |
| 39 | solina_dac | string machine (three saws, ensemble vibrato) |
| 40 | ether_dac | theremin-like sine lead, glide, wide vibrato |
| 41 | arpseq_dac | sequencer pluck, resonant filter: sweep CC 74 / 71 for the classic filter movement |
| 42 | sqbass_dac | square + saw bass, short pluck |
| 43 | pulse_dac | narrow pulse lead, clipped, no vibrato |
| 44 | chord_dac | paraphonic: three saws = a chord on one card (major triad unless CC 102-104 set) |
| 45 | xmlead_dac | lead without vibrato (add it with CC 1 or pitch bend) |
| 46 | xmpad_dac | slow paraphonic pad (three saws) |
| 47 | sub_dac | sine sub bass |
| 48 | xmstab_dac | paraphonic chord stab, decays over ~3 s |
| 49 | xmstr_dac | darker paraphonic strings |
| 50 | fretless_dac | fretless / upright-style bass: soft attack, dark, glide, slight vibrato |
| 51 | brush_dac | brushed snare: noise with a 35 ms attack; long gate = swish, short gate = soft tap |
| 52 | ride_dac | ride cymbal (FM, metallic, ~1 s ring); play around notes 76-84 |
| 53 | rhodes_dac | warm tine electric piano (FM): mellow when soft, a bark when hard, long decay |
| 54 | flugel_dac | soft flugelhorn-like lead: filter opens with velocity, scoop into the note, glide, vibrato |
| 55 | clap_dac | gated clap: bright noise burst, 140 ms decay, velocity to level and brightness |
| 56 | chromehat_dac | metallic hi-hat (FM): 0.28 s open; a short gate closes it; play around notes 84-96 |

## Controllers (what the backplane controller implements today)

| CC | Function |
|---|---|
| 1 | mod wheel: vibrato depth and LFO to cutoff (0 = none) |
| 11 | expression, 0..127 (use it for swells and fades) |
| 10 | pan (0 left, 64 centre, 127 right) |
| 74 | cutoff, **absolute**: f ≈ 20 Hz · 2^(CC · 20 / 256), so 40 ≈ 175 Hz, 64 ≈ 640 Hz, 80 ≈ 1.5 kHz, 96 ≈ 3.6 kHz, 112 ≈ 8.5 kHz. It replaces the patch's cutoff until the next program change (patch values: solina 89, arpseq 50, sqbass 54, acid 40, lead 78) |
| 71 | resonance, **absolute**: 0..127 (the patch values are 0-90; above ~100 the filter whistles / self-oscillates) |
| 68 | legato on (>= 64): a note-on while a note is held slides without retriggering the envelopes (glide patches) |
| 102 / 103 / 104 | paraphonic patches: the three oscillators' coarse tuning, semitones = value - 64 (e.g. 64, 67, 71 = major 7 shell) |
| 105 / 106 / 107 | the three oscillators' fine tuning, cents = value - 64 |
| 108 | pitch-bend range in semitones (default 2) |
| pitch bend | ± bend range |

Other CCs are ignored. After a CC 74 / 71 ramp, set the value back yourself if the next section needs the patch's
own sound (or send the program change again while the card is silent).

## Arrangement hints from the earlier pieces

- Give every card a role; a piece that uses only 4 cards sounds thin. Stereo placement helps a lot (pans 20-108).
- Filter movement (CC 74 ramps, resonance rising over 8 bars) is what makes this instrument come alive.
- Drums: one card for kick/toms (32), one for snare/hats (33). Hats and snare on the same card cannot overlap.
- Pads: either three cards on solina/strings/stack (one note each), or one paraphonic card (44/46/49) with CC 102-104.
- Variety over time: sections of 8 bars, a breakdown, a build, a reprise. 90-150 s total.

## Sounds you would like to have

The patch set can grow: a new patch is a set of parameters for oscillators the cards already have (up to three
oscillators, each a saw or a pulse (one pulse width per patch), with its own level and detune / octave; DAC noise;
FM: a sine carrier with up to two sine modulators, index envelopes and feedback (a pure sine too); a modal bank of up to ~12 resonant partials for bells, drums and struck bars), the analog filter
(cutoff, resonance, key tracking, an ADSR with depth and velocity), the VCA ADSR, glide, an LFO (pitch, pulse width),
a pitch envelope (amount, decay) and velocity sensitivity. If your piece would be better with a sound that is not in
the table, describe it in your hand-in: name, what it is for, and how you imagine it in these terms. Compose the
piece with the closest existing patch so it plays today; the firmware may get your sound later, and the program
number is then swapped in.

## Hand-in

- `tools/<name>_events.py` (writes `<name>.json` with `--out`), a docstring at the top describing the piece in the
  same way as `synthpop_events.py` (key, tempo, form by bars, which card plays what).
- The JSON it generates and the passing output of `check_events.py`.
- A short list of the sounds you wished for (see above), or "none".
- Do not change any other file in the repository.
