"""Demo tunes in the firmware step format (also exported to C for the MCU later).

Step = (note, length_16ths, flags): note = MIDI number (0 = rest), flags: 'S' slide (glide into the note,
no envelope retrigger feel), 'A' accent (more filter envelope + level). 3 bytes per step in flash.
Each tune also names a preset (patch) from PRESETS.
"""

_MOOG = dict(kind="osc", pw=0.5, osc=[("saw", 0.317, 0.0), ("saw", 0.317, 0.07), ("pulse", 0.317, -12.0)])

PRESETS = {
    "acid": dict(saw=1.0, cutoff=170.0, env_amt=3.2, res=0.8, keytrack=0.3, vol=0.8,
                 fenv=("adsr", 0.002, 0.09, 0.0, 0.04), aenv=("adsr", 0.002, 0.2, 0.7, 0.02),
                 accent=dict(env_amt=4.8, vol=1.0), slide=dict(glide=0.045)),
    "arp": dict(saw=1.0, pulse=1, pw=0.3, cutoff=700.0, env_amt=3.0, res=0.55, keytrack=0.5, vol=0.8,
                fenv=("adsr", 0.001, 0.12, 0.1, 0.1), aenv=("adsr", 0.002, 0.18, 0.4, 0.12),
                lfo_rate=0.15, lfo_pw=0.2),
    "lead": dict(saw=1.0, sub=1, cutoff=1400.0, env_amt=1.5, res=0.35, keytrack=0.6, vol=0.9,
                 fenv=("adsr", 0.01, 0.5, 0.4, 0.3), aenv=("adsr", 0.01, 0.4, 0.85, 0.25),
                 glide=0.05, lfo_rate=5.2, lfo_pitch=18.0),
    # ---- percussion (v4, 2026-10-18). The DCO is a timer, so the firmware sweeps its pitch per ms (penv: offset in
    # semitones at the attack, decaying with time constant penv_t) and switches the waveform mask wave_t after the
    # attack (wave2): tone and noise share one filter and VCA, so a drum's tone and noise parts are separated in time.
    # v1-v3 (no pitch envelope) were a pinged filter (tom-like at ~250 Hz), a sub square (41 Hz boom, no punch),
    # and a 146 Hz pulse ringing under the snare noise.
    # Kick: sub square (A2 -> 55 Hz) swept down two octaves from 220 Hz, the filter follows (key tracking 1), a
    # 3 ms noise click.
    "kick": dict(saw=0.0, sub=1, noise=1, wave2=dict(sub=1), wave_t=0.003, penv=24, penv_t=0.022,
                 cutoff=300.0, keytrack=1.0, env_amt=2.0, res=0.15, vol=1.0,
                 fenv=("adsr", 0.001, 0.012, 0.0, 0.03), aenv=("adsr", 0.001, 0.2, 0.0, 0.06),
                 accent=dict(env_amt=2.6, vol=1.0)),
    # Snare: a pulse body (D3, dropping a fifth) with noise for 25 ms, then noise only through a bright filter
    "snare": dict(saw=0.0, pulse=1, pw=0.5, noise=1, wave2=dict(noise=1), wave_t=0.020, penv=7, penv_t=0.015,
                  cutoff=2600.0, env_amt=1.3, res=0.15, keytrack=0.0, vol=1.0,
                  fenv=("adsr", 0.001, 0.06, 0.0, 0.04), aenv=("adsr", 0.001, 0.12, 0.0, 0.05)),
    # Hat: noise, high resonant cutoff (a metallic peak), short decay
    "hat": dict(saw=0.0, noise=1, cutoff=8500.0, env_amt=0.5, res=0.55, keytrack=0.0, vol=0.65,
                fenv=("adsr", 0.001, 0.015, 0.0, 0.02), aenv=("adsr", 0.001, 0.018, 0.0, 0.02),
                accent=dict(env_amt=0.8, vol=0.8)),
    "sweep": dict(saw=1.0, sub=1, cutoff=180.0, env_amt=4.2, res=0.7, keytrack=0.3, vol=0.75,
                  fenv=("adsr", 1.6, 2.5, 0.25, 1.2), aenv=("adsr", 0.25, 1.0, 0.9, 1.5)),
    # ---- classical / space-synth pieces (sim/behav/pieces.py); cutoff and resonance are swept by control steps
    "brass": dict(saw=1.0, pulse=1, pw=0.4, cutoff=500.0, env_amt=2.8, res=0.3, keytrack=0.6, vol=0.85,
                  fenv=("adsr", 0.06, 0.8, 0.35, 0.5), aenv=("adsr", 0.035, 0.4, 0.85, 0.5)),
    # Timpani (March, kettledrums on C and G), matched to a recorded timpani (C3 stroke): a kettledrum has little
    # energy at its nominal pitch f; its partials sit at 1.5, 2, 2.5 (and ~3.25) x f, 2f the strongest, the
    # 1.5f one leading in the first 30 ms; decay time constant ~0.4 s. Synth: the resonance peak locked onto
    # 2f by key tracking (peak = 2.1 x cutoff); the pulse partly cancels the saw fundamental. For the first 40 ms
    # the sub (f/2 square: 0.5, 1.5, 2.5 f) and noise add the 1.5f / 2.5f partials and the mallet thud, then
    # saw + pulse ring on 2f. Missing: the inharmonic partials (one periodic oscillator) and f at -11 dB.
    "timpani": dict(saw=1.0, pulse=1, pw=0.5, sub=1, noise=1, wave2=dict(saw=1.0, pulse=1), wave_t=0.040,
                    cutoff=262.0, keytrack=1.0, env_amt=0.0, res=0.88, vol=0.8,
                    fenv=("adsr", 0.001, 0.05, 0.0, 0.1), aenv=("adsr", 0.004, 0.45, 0.0, 0.4),
                    accent=dict(vol=1.0)),
    # Kettle: the timpani as a digital voice on the PWM DAC (CH32V006, sim/behav/dsp.py): a bank of resonators
    # per stroke, one per drum mode (ratio to the note, level dB, decay s), fitted to a recorded C4 stroke (an
    # F3-A3-C4 triad): the principal mode at the note carries the pitch, 0.75x leads the attack and fades in
    # 0.1 s, a short thud at 0.375x, 1.23 / 1.46 / 1.62 / 1.91 x colour it. Made harder and more metallic than the
    # recording: a 1 ms (hard) mallet, the upper modes louder, more high modes, and the strong modes doubled 0.4 %
    # higher (the split degenerate modes of a real membrane beat). Upper modes decay no slower than the
    # principal, so the pitch stays on the note. The analog filter (open) and VCA (held open) follow the DAC.
    "kettle": dict(saw=0.0, pulse=0, sub=0, noise=0, cutoff=4000.0, keytrack=0.0, env_amt=0.0, res=0.0, vol=0.8,
                   fenv=("adsr", 0.001, 0.1, 1.0, 0.1), aenv=("adsr", 0.001, 5.0, 1.0, 2.0), accent=dict(vol=1.0),
                   dsp=dict(kind="modal", mallet_ms=1.0, voices=2, gain=0.3,
                            modes=[(0.375, -30, 0.04), (0.5, -14, 0.05), (0.75, 0, 0.11), (0.753, -3, 0.11),
                                   (1.0, 0, 0.45), (1.004, -8, 0.45), (1.23, -16, 0.30), (1.46, -12, 0.30),
                                   (1.615, -4, 0.40), (1.6215, -7, 0.40), (1.915, -7, 0.40), (1.9225, -10, 0.40),
                                   (2.21, -14, 0.30), (2.475, -16, 0.25), (2.725, -18, 0.22), (3.025, -20, 0.20),
                                   (3.3, -22, 0.18)])),
    "organ": dict(saw=1.0, pulse=1, sub=1, pw=0.5, cutoff=1800.0, env_amt=1.0, res=0.25, keytrack=0.7, vol=0.85,
                  fenv=("adsr", 0.005, 0.3, 0.6, 0.2), aenv=("adsr", 0.005, 0.2, 1.0, 0.15)),
    "pedal": dict(saw=1.0, cutoff=300.0, env_amt=1.5, res=0.3, keytrack=0.3, vol=0.9,
                  fenv=("adsr", 0.01, 0.5, 0.4, 0.6), aenv=("adsr", 0.01, 0.3, 1.0, 0.6)),
    "strings": dict(saw=1.0, pulse=1, pw=0.5, lfo_pw=0.3, lfo_rate=0.4, cutoff=900.0, env_amt=1.0, res=0.2,
                    keytrack=0.5, vol=0.8, fenv=("adsr", 0.8, 1.5, 0.6, 1.5), aenv=("adsr", 0.6, 1.0, 0.9, 1.5)),
    "wind": dict(saw=0.0, noise=1, cutoff=300.0, env_amt=0.0, res=0.9, keytrack=0.0, vol=0.8,
                 fenv=("adsr", 0.01, 0.1, 1.0, 0.1), aenv=("adsr", 1.5, 1.0, 1.0, 3.0)),
    "seq": dict(saw=1.0, pulse=1, pw=0.35, cutoff=400.0, env_amt=3.0, res=0.6, keytrack=0.5, vol=0.8,
                fenv=("adsr", 0.001, 0.12, 0.0, 0.1), aenv=("adsr", 0.001, 0.2, 0.3, 0.12)),
    "theremin": dict(saw=0.0, pulse=1, pw=0.5, cutoff=1200.0, env_amt=0.5, res=0.2, keytrack=0.6, vol=0.85,
                     glide=0.12, lfo_rate=5.5, lfo_pitch=25.0,
                     fenv=("adsr", 0.2, 0.5, 0.8, 0.6), aenv=("adsr", 0.15, 0.5, 0.9, 0.6)),
}
# Three oscillators on the PWM DAC (CH32V006, 187.5 kHz carrier, sim/behav/dsp.py, sim/s9_osc): saw, saw +7 cent,
# square one octave down, as a Minimoog patch
PRESETS["moog_bass"] = dict(saw=0.0, cutoff=250.0, env_amt=3.5, res=0.5, keytrack=0.3, vol=0.8,
                            fenv=("adsr", 0.002, 0.18, 0.1, 0.1), aenv=("adsr", 0.002, 0.25, 0.7, 0.08), dsp=_MOOG)
PRESETS["moog_lead"] = dict(saw=0.0, cutoff=1800.0, env_amt=1.5, res=0.3, keytrack=0.5, glide=0.06, lfo_rate=5.5,
                            lfo_pitch=12.0, vol=0.8, fenv=("adsr", 0.01, 0.6, 0.4, 0.3), aenv=("adsr", 0.01, 0.3, 0.9, 0.3),
                            dsp=_MOOG)
PRESETS["moog_toccata"] = dict(saw=0.0, cutoff=1800.0, env_amt=1.2, res=0.25, keytrack=0.7, lfo_rate=5.5,
                               lfo_pitch=6.0, vol=0.9, fenv=("adsr", 0.005, 0.25, 0.5, 0.2),
                               aenv=("adsr", 0.004, 0.2, 1.0, 0.15), dsp=_MOOG)   # Toccata top voice (pieces)
# DCO against DAC on board 1 (sim/s9_osc/s9_hwcmp.py): the same patches with the saw from the DCO or from one
# DAC oscillator (full scale); the lead's sub-oscillator becomes a square one octave down
_SAW = dict(kind="osc", pw=0.5, osc=[("saw", 0.95, 0.0)])
PRESETS["cmp_dco"] = dict(saw=1.0, cutoff=16000.0, res=0.0, env_amt=0.0, keytrack=0.0, vol=0.8,
                          aenv=("adsr", 0.005, 0.2, 1.0, 0.1))
PRESETS["cmp_dac"] = dict(PRESETS["cmp_dco"], saw=0.0, dsp=_SAW)
PRESETS["acid_dac"] = dict(PRESETS["acid"], saw=0.0, dsp=_SAW)
PRESETS["lead_dac"] = dict(PRESETS["lead"], saw=0.0, sub=0,
                           dsp=dict(kind="osc", pw=0.5, osc=[("saw", 0.53, 0.0), ("pulse", 0.42, -12.0)]))
PRESETS["moog_open"] = dict(saw=0.0, cutoff=12000.0, res=0.0, vol=0.8, aenv=("adsr", 0.005, 0.2, 1.0, 0.2), dsp=_MOOG)
# [2026-11-29] the Aerosphere intro on the voice card (no DCO, no noise pin): the wind on DAC noise (dsp.c DSP_NOISE),
# the string pad on a DAC saw and a slightly detuned pulse (programs 25 and 26; appended: the others keep their numbers)
PRESETS["wind_dac"] = dict(PRESETS["wind"], noise=0, dsp=dict(kind="noise", level=0.9))
PRESETS["strings_dac"] = dict(PRESETS["strings"], saw=0.0, pulse=0,
                              dsp=dict(kind="osc", pw=0.5, osc=[("saw", 0.45, 0.0), ("pulse", 0.45, 0.07)]))
# [2026-12-06] a soft polyphonic voice for piano music on the poly part (Clair de lune; program 27, appended): two
# saws 3 cent apart; it fades while held like a struck string (2.5 s to 25 %), so passing notes over held ones do not
# hang on; 1 s release in place of the pedal. A first version (sustain 0.6, release 1.8 s, 6 cent) smeared the
# harmonies into each other and sounded dissonant, although every card was within 1 cent.
PRESETS["pad_dac"] = dict(saw=0.0, cutoff=600.0, env_amt=1.8, res=0.15, keytrack=0.7, vol=0.85,
                          fenv=("adsr", 0.01, 1.5, 0.25, 1.0), aenv=("adsr", 0.01, 2.5, 0.25, 1.0),
                          dsp=dict(kind="osc", pw=0.5, osc=[("saw", 0.5, 0.0), ("saw", 0.45, 0.03)]))
# [2026-12-06] a struck, decaying voice for the piano pieces (Clair de lune): two saws 5 cents apart and a pulse an
# octave up (shimmer), the filter opening at each strike and closing over 0.9 s, the level decaying over 4 s to 15 %,
# 1.5 s release (stands in for the pedal), a 4-cent vibrato (each card's LFO runs free: a slow chorus across the
# voices). vel_sens: velocity sets the level (-9 dB at 64) and the filter-envelope depth (brighter when louder).
PRESETS["ep_dac"] = dict(saw=0.0, cutoff=300.0, env_amt=3.5, res=0.1, keytrack=0.8, vol=0.95, vel_sens=0.9,
                         lfo_rate=4.8, lfo_pitch=4.0,
                         fenv=("adsr", 0.003, 0.9, 0.2, 1.2), aenv=("adsr", 0.004, 4.0, 0.15, 1.5),
                         dsp=dict(kind="osc", pw=0.3, osc=[("saw", 0.45, 0.0), ("saw", 0.3, 0.05),
                                                           ("pulse", 0.2, 12.03)]))
# [2026-12-06] Clair de lune with a voice per role (clair_events.py --voices roles): the melody sings (a soft attack, held,
# 7-cent vibrato: a reed / string between the struck voices), the left hand plucks (hollow pulse + saw, dark, rings out).
PRESETS["song_dac"] = dict(saw=0.0, cutoff=450.0, env_amt=2.2, res=0.15, keytrack=0.8, vol=0.85, vel_sens=0.8,
                           lfo_rate=5.2, lfo_pitch=7.0,
                           fenv=("adsr", 0.06, 0.8, 0.5, 0.8), aenv=("adsr", 0.035, 1.5, 0.6, 0.9),
                           dsp=dict(kind="osc", pw=0.3, osc=[("saw", 0.5, 0.0), ("pulse", 0.35, 0.04)]))
PRESETS["harp_dac"] = dict(saw=0.0, cutoff=200.0, env_amt=3.0, res=0.1, keytrack=0.9, vol=0.95, vel_sens=0.9,
                           fenv=("adsr", 0.002, 0.4, 0.1, 0.8), aenv=("adsr", 0.002, 2.5, 0.05, 1.8),
                           dsp=dict(kind="osc", pw=0.5, osc=[("pulse", 0.5, 0.0), ("saw", 0.4, 0.07)]))
# [2026-12-06] showcase voices (tools/showcase_events.py), programs 31-34:
# bell: a church bell on the modal bank (the strike note = the prime): hum 0.5, prime, minor-third tierce 1.19, quint,
# nominal 2.0 (split 0.5 %: the beat of a real bell), upper partials; a 0.5 ms (hard) clapper; long ring.
PRESETS["bell_dac"] = dict(saw=0.0, cutoff=6000.0, keytrack=0.0, env_amt=0.0, res=0.0, vol=0.9, vel_sens=0.7,
                           fenv=("adsr", 0.001, 0.1, 1.0, 0.1), aenv=("adsr", 0.001, 4.0, 1.0, 3.0),
                           dsp=dict(kind="modal", mallet_ms=0.5, voices=2, gain=0.35,
                                    modes=[(0.5, -8, 2.5), (1.0, 0, 1.8), (1.19, -5, 1.4), (1.5, -12, 0.9),
                                           (2.0, -3, 1.2), (2.01, -9, 1.2), (2.52, -12, 0.6), (2.67, -14, 0.5),
                                           (3.0, -16, 0.4), (4.0, -20, 0.3), (5.4, -24, 0.2)]))
# kick: a low membrane (the note = its fundamental) with fast-decaying overtones, a 0.6 ms beater for the click
PRESETS["kick_dac"] = dict(saw=0.0, cutoff=4000.0, keytrack=0.0, env_amt=0.0, res=0.0, vol=1.0, vel_sens=0.5,
                           fenv=("adsr", 0.001, 0.1, 1.0, 0.1), aenv=("adsr", 0.001, 2.0, 1.0, 0.4),
                           dsp=dict(kind="modal", mallet_ms=0.6, voices=2, gain=0.6,
                                    modes=[(1.0, 0, 0.22), (1.59, -10, 0.07), (2.14, -14, 0.04), (2.65, -18, 0.03),
                                           (3.16, -20, 0.02), (8.0, -22, 0.01), (11.3, -24, 0.008)]))
# kit: DAC noise through the analog filter, the cutoff following the note one octave per octave (2 kHz at C4): a low
# note is a snare, a high one a hi-hat; the gate sets the length (a 30 ms release after a short gate: closed hat)
PRESETS["kit_dac"] = dict(saw=0.0, cutoff=2000.0, keytrack=1.0, env_amt=1.0, res=0.35, vol=0.9, vel_sens=0.8,
                          fenv=("adsr", 0.001, 0.05, 0.0, 0.05), aenv=("adsr", 0.001, 0.15, 0.0, 0.03),
                          dsp=dict(kind="noise", level=0.9))
# stack: three saws, 12 cents apart (the detune of a string section), the filter opening over 0.4 s
PRESETS["stack_dac"] = dict(saw=0.0, cutoff=400.0, env_amt=2.5, res=0.2, keytrack=0.6, vol=0.85, vel_sens=0.5,
                            lfo_rate=0.3, lfo_pitch=3.0,
                            fenv=("adsr", 0.4, 2.0, 0.5, 1.2), aenv=("adsr", 0.02, 1.0, 0.9, 1.2),
                            dsp=dict(kind="osc", pw=0.5, osc=[("saw", 0.33, 0.0), ("saw", 0.32, 0.12),
                                                              ("saw", 0.32, -0.12)]))
# [2026-12-06] FM on the DAC (dsp.c DSP_FM, programs 35-38): a sine carrier phase-modulated by up to two sines, mods =
# (frequency ratio, index at full velocity, sustained index, decay s), indices in radians; fb: the first modulator's
# feedback (cycles). Velocity scales the peak indices (vel_sens), so harder notes are brighter. The analog filter is
# mostly left open: the timbre comes from the index envelopes.
# electric piano (DX style): the body (ratio 1) fades over 1.2 s, the tine (ratio 14) is a 80 ms tick
PRESETS["fm_ep"] = dict(saw=0.0, cutoff=9000.0, env_amt=0.0, res=0.0, keytrack=0.0, vol=0.9, vel_sens=0.9,
                        fenv=("adsr", 0.001, 0.1, 1.0, 0.1), aenv=("adsr", 0.002, 3.5, 0.2, 0.8),
                        dsp=dict(kind="fm", carrier=1.0, gain=0.8, mods=[(1.0, 2.2, 0.3, 1.2), (14.0, 1.2, 0.0, 0.08)]))
# bell: ratio 3.5 (inharmonic partials), the brightness rings down over 2 s
PRESETS["fm_bell"] = dict(saw=0.0, cutoff=9000.0, env_amt=0.0, res=0.0, keytrack=0.0, vol=0.85, vel_sens=0.7,
                          fenv=("adsr", 0.001, 0.1, 1.0, 0.1), aenv=("adsr", 0.001, 4.0, 0.3, 3.0),
                          dsp=dict(kind="fm", carrier=1.0, gain=0.8, mods=[(3.5, 4.0, 0.6, 2.0)]))
# bass: ratio 1 with feedback (a saw-like edge), the index snapping down in 0.25 s, the analog filter adds a pluck
PRESETS["fm_bass"] = dict(saw=0.0, cutoff=900.0, env_amt=2.0, res=0.2, keytrack=0.5, vol=0.95, vel_sens=0.7,
                          fenv=("adsr", 0.002, 0.25, 0.3, 0.1), aenv=("adsr", 0.002, 0.6, 0.7, 0.1),
                          dsp=dict(kind="fm", carrier=1.0, gain=0.85, fb=0.12, mods=[(1.0, 3.5, 0.8, 0.25)]))
# gong: two inharmonic modulators (1.414, 2.76), a long metallic decay
PRESETS["fm_gong"] = dict(saw=0.0, cutoff=9000.0, env_amt=0.0, res=0.0, keytrack=0.0, vol=0.9, vel_sens=0.6,
                          fenv=("adsr", 0.001, 0.1, 1.0, 0.1), aenv=("adsr", 0.003, 4.0, 0.4, 4.0),
                          dsp=dict(kind="fm", carrier=1.0, gain=0.75,
                                   mods=[(1.414, 6.0, 1.5, 3.0), (2.76, 3.0, 0.4, 1.5)]))
# [2026-12-06] 70s / 80s synth voices (tools/synthpop_events.py), programs 39-43:
# string machine: three saws 9 cents apart, slow attack, the free-running vibrato of each card a slow ensemble
PRESETS["solina_dac"] = dict(saw=0.0, cutoff=2500.0, env_amt=0.3, res=0.1, keytrack=0.5, vol=0.8, vel_sens=0.3,
                             lfo_rate=5.8, lfo_pitch=6.0,
                             fenv=("adsr", 0.3, 1.0, 0.8, 1.0), aenv=("adsr", 0.25, 1.0, 0.9, 1.6),
                             dsp=dict(kind="osc", pw=0.5, osc=[("saw", 0.33, 0.0), ("saw", 0.32, 0.09),
                                                               ("saw", 0.32, -0.09)]))
# ether: a theremin-like lead, an almost pure sine (FM, a touch of index), glide and a wide vibrato
PRESETS["ether_dac"] = dict(saw=0.0, cutoff=6000.0, env_amt=0.0, res=0.0, keytrack=0.0, vol=0.85, vel_sens=0.4,
                            glide=0.13, lfo_rate=5.6, lfo_pitch=22.0,
                            fenv=("adsr", 0.001, 0.1, 1.0, 0.1), aenv=("adsr", 0.07, 1.0, 0.9, 0.5),
                            dsp=dict(kind="fm", carrier=1.0, gain=0.85, mods=[(1.0, 0.9, 0.35, 0.6)]))
# sequencer pluck: two saws through the resonant filter, a short filter envelope (the sweep is done with CC 74 / 71)
PRESETS["arpseq_dac"] = dict(saw=0.0, cutoff=300.0, env_amt=3.0, res=0.6, keytrack=0.5, vol=0.85, vel_sens=0.5,
                             fenv=("adsr", 0.002, 0.18, 0.0, 0.1), aenv=("adsr", 0.002, 0.25, 0.35, 0.08),
                             dsp=dict(kind="osc", pw=0.5, osc=[("saw", 0.55, 0.0), ("saw", 0.4, 0.05)]))
# square bass: a pulse at 50 % and a saw an octave down, a short pluck of the filter
PRESETS["sqbass_dac"] = dict(saw=0.0, cutoff=380.0, env_amt=2.2, res=0.3, keytrack=0.4, vol=0.95, vel_sens=0.5,
                             fenv=("adsr", 0.002, 0.15, 0.2, 0.08), aenv=("adsr", 0.002, 0.3, 0.75, 0.05),
                             dsp=dict(kind="osc", pw=0.5, osc=[("pulse", 0.6, 0.0), ("saw", 0.35, -12.0)]))
# pulse lead: a narrow pulse and the same an octave up, clipped notes, no vibrato
PRESETS["pulse_dac"] = dict(saw=0.0, cutoff=1600.0, env_amt=1.5, res=0.25, keytrack=0.6, vol=0.85, vel_sens=0.5,
                            fenv=("adsr", 0.002, 0.2, 0.4, 0.1), aenv=("adsr", 0.003, 0.3, 0.6, 0.08),
                            dsp=dict(kind="osc", pw=0.25, osc=[("pulse", 0.6, 0.0), ("pulse", 0.35, 12.0)]))
# [2026-12-06] chord: three equal saws, a major triad until PARAM OSCn_COARSE (CC 102-104) sets the chord's notes (one
# card plays a three-note chord, paraphonic: one filter, one envelope); a few cent apart for width. Program 44.
PRESETS["chord_dac"] = dict(saw=0.0, cutoff=1400.0, env_amt=1.2, res=0.15, keytrack=0.5, vol=0.85, vel_sens=0.5,
                            fenv=("adsr", 0.005, 0.5, 0.5, 0.4), aenv=("adsr", 0.005, 0.8, 0.7, 0.4),
                            dsp=dict(kind="osc", pw=0.5, osc=[("saw", 0.32, 0.0), ("saw", 0.32, 4.04),
                                                              ("saw", 0.32, 6.97)]))
# [2026-12-06] tracker arrangements (tools/tracker_arrange.py), programs 45-46: a lead without its own vibrato (the
# module's vibrato and slides come as pitch bend), and a slow paraphonic pad (three saws, the chord set by CC 102-104)
PRESETS["xmlead_dac"] = dict(saw=0.0, cutoff=2200.0, env_amt=1.0, res=0.2, keytrack=0.6, vol=0.85, vel_sens=0.3,
                             fenv=("adsr", 0.01, 0.6, 0.6, 0.3), aenv=("adsr", 0.04, 0.5, 0.85, 0.35),
                             dsp=dict(kind="osc", pw=0.4, osc=[("saw", 0.5, 0.0), ("pulse", 0.4, 0.06)]))
PRESETS["xmpad_dac"] = dict(saw=0.0, cutoff=1600.0, env_amt=0.6, res=0.15, keytrack=0.5, vol=0.85, vel_sens=0.3,
                            fenv=("adsr", 0.8, 1.5, 0.7, 1.2), aenv=("adsr", 0.9, 1.0, 0.9, 1.4),
                            dsp=dict(kind="osc", pw=0.5, osc=[("saw", 0.32, 0.0), ("saw", 0.32, 0.07),
                                                              ("saw", 0.32, -0.07)]))
# [2026-12-06] Onward, after comparing the cards with the module's stems (tracker_render.py), programs 47-49: a sine
# sub bass (FM, ratio 1: index 1.1 sustained = 2nd harmonic about as strong as the fundamental, like the sample;
# 1.6 at the onset for 0.15 s), a darker chord
# stab (decays -9 dB over ~3 s like the sample) and a darker paraphonic string / pad (the solina was 11-15 dB too
# bright above 2.5 kHz)
PRESETS["sub_dac"] = dict(saw=0.0, cutoff=400.0, env_amt=0.0, res=0.0, keytrack=0.0, vol=1.0, vel_sens=0.3,
                          fenv=("adsr", 0.001, 0.1, 1.0, 0.1), aenv=("adsr", 0.003, 0.5, 0.9, 0.08),
                          dsp=dict(kind="fm", carrier=1.0, gain=0.9, mods=[(1.0, 1.6, 1.1, 0.15)]))
PRESETS["xmstab_dac"] = dict(saw=0.0, cutoff=1400.0, env_amt=1.0, res=0.15, keytrack=0.5, vol=0.85, vel_sens=0.5,
                             fenv=("adsr", 0.005, 0.6, 0.4, 0.3), aenv=("adsr", 0.005, 2.5, 0.35, 0.35),
                             dsp=dict(kind="osc", pw=0.5, osc=[("saw", 0.32, 0.0), ("saw", 0.32, 4.04),
                                                               ("saw", 0.32, 6.97)]))
PRESETS["xmstr_dac"] = dict(saw=0.0, cutoff=750.0, env_amt=0.5, res=0.1, keytrack=0.6, vol=0.85, vel_sens=0.3,
                            lfo_rate=5.5, lfo_pitch=4.0,
                            fenv=("adsr", 0.3, 1.0, 0.8, 1.0), aenv=("adsr", 0.25, 1.0, 0.9, 1.4),
                            dsp=dict(kind="osc", pw=0.5, osc=[("saw", 0.33, 0.0), ("saw", 0.32, 0.08),
                                                              ("saw", 0.32, -0.08)]))
# [2026-12-12] voices the composers asked for (tools/compose_brief.md; Fable: fusion_events.py, GPT 6.3 Astra:
# italo_events.py), programs 50-56. The modal bank runs at 15.6 kHz (partials above ~7 kHz alias), so the cymbals
# are FM (46.9 kHz) with inharmonic ratios and feedback; the pitch envelope is in whole semitones (no 20-cent scoop),
# and there is no LFO delay.
# fretless: a saw and a quieter pulse an octave down, dark filter, soft attack, glide, a slight vibrato
PRESETS["fretless_dac"] = dict(saw=0.0, cutoff=350.0, env_amt=0.8, res=0.1, keytrack=0.5, vol=0.95, vel_sens=0.6,
                               glide=0.05, lfo_rate=5.0, lfo_pitch=5.0,
                               fenv=("adsr", 0.005, 0.3, 0.3, 0.2), aenv=("adsr", 0.008, 1.5, 0.6, 0.2),
                               dsp=dict(kind="osc", pw=0.5, osc=[("saw", 0.55, 0.0), ("pulse", 0.35, -12.0)]))
# brush: noise through the filter at ~2.5 kHz, a slow 35 ms attack (a swish, not a stick), 0.3 s decay
PRESETS["brush_dac"] = dict(saw=0.0, cutoff=2500.0, keytrack=0.2, env_amt=0.3, res=0.35, vol=0.85, vel_sens=0.8,
                            fenv=("adsr", 0.03, 0.25, 0.0, 0.1), aenv=("adsr", 0.035, 0.3, 0.0, 0.12),
                            dsp=dict(kind="noise", level=0.9))
# ride: FM, two inharmonic modulators and feedback (a dense metallic spectrum), the index and level ringing down
# over ~1 s; play it around notes 76-84
# (first version 12 dB louder: 17 dB above kit_dac's hat at the same velocity, it covered "Half Past Two")
PRESETS["ride_dac"] = dict(saw=0.0, cutoff=9000.0, env_amt=0.0, res=0.0, keytrack=0.0, vol=0.6, vel_sens=0.7,
                           fenv=("adsr", 0.001, 0.1, 1.0, 0.1), aenv=("adsr", 0.001, 1.0, 0.25, 0.8),
                           dsp=dict(kind="fm", carrier=1.0, gain=0.2, fb=0.2,
                                    mods=[(3.43, 7.0, 2.5, 1.0), (5.19, 4.0, 1.0, 0.5)]))
# rhodes: FM, the body modulator (ratio 1) rising strongly with velocity and decaying in 0.6 s (the bark), a 60 ms tine
# (ratio 14), a long decay, the filter at 2.5 kHz with key tracking, a slow 3-cent vibrato
PRESETS["rhodes_dac"] = dict(saw=0.0, cutoff=2500.0, env_amt=0.0, res=0.0, keytrack=0.6, vol=0.9, vel_sens=0.9,
                             lfo_rate=4.5, lfo_pitch=3.0,
                             fenv=("adsr", 0.001, 0.1, 1.0, 0.1), aenv=("adsr", 0.002, 5.0, 0.1, 0.3),
                             dsp=dict(kind="fm", carrier=1.0, gain=0.8, mods=[(1.0, 2.8, 0.25, 0.6), (14.0, 1.0, 0.0, 0.06)]))
# flugel: a 35 % pulse and a quiet saw, the filter opening with velocity, 40 ms attack, a one-semitone scoop, glide
PRESETS["flugel_dac"] = dict(saw=0.0, cutoff=900.0, env_amt=1.2, res=0.1, keytrack=0.6, vol=0.85, vel_sens=0.7,
                             glide=0.03, lfo_rate=5.2, lfo_pitch=6.0, penv=-1, penv_t=0.03,
                             fenv=("adsr", 0.08, 0.6, 0.5, 0.3), aenv=("adsr", 0.04, 1.0, 0.85, 0.3),
                             dsp=dict(kind="osc", pw=0.35, osc=[("pulse", 0.6, 0.0), ("saw", 0.25, 0.05)]))
# clap: noise at ~2.5 kHz, a fast filter pluck, instant attack, 140 ms decay; velocity to level and brightness
PRESETS["clap_dac"] = dict(saw=0.0, cutoff=2500.0, keytrack=0.2, env_amt=1.0, res=0.4, vol=0.95, vel_sens=0.8,
                           fenv=("adsr", 0.001, 0.08, 0.0, 0.05), aenv=("adsr", 0.001, 0.14, 0.0, 0.05),
                           dsp=dict(kind="noise", level=0.9))
# chrome hat: FM with high inharmonic ratios and strong feedback (a bright metallic noise), 0.28 s decay (open), a
# short gate closes it (40 ms release); play it around notes 84-96
# (first version 6 dB louder)
PRESETS["chromehat_dac"] = dict(saw=0.0, cutoff=12000.0, env_amt=0.0, res=0.0, keytrack=0.0, vol=0.4, vel_sens=0.7,
                                fenv=("adsr", 0.001, 0.1, 1.0, 0.1), aenv=("adsr", 0.001, 0.28, 0.0, 0.04),
                                dsp=dict(kind="fm", carrier=1.0, gain=0.5, fb=0.35,
                                         mods=[(7.13, 9.0, 3.0, 0.28), (11.7, 5.0, 1.0, 0.1)]))

def _transpose(steps, d):
    return [(n + d if n else 0, ln, fl) for n, ln, fl in steps]


_ACID_A = [  # original acid line in A minor, 2 bars
    (45, 1, ""), (45, 1, "A"), (57, 1, "S"), (45, 1, ""), (0, 1, ""), (48, 1, "A"), (45, 1, ""), (55, 1, "S"),
    (45, 1, ""), (43, 1, ""), (45, 1, "A"), (0, 1, ""), (52, 1, "S"), (45, 1, ""), (57, 1, "A"), (55, 1, "S"),
    (45, 1, ""), (45, 1, "A"), (57, 1, "S"), (45, 1, ""), (0, 1, ""), (48, 1, "A"), (50, 1, "S"), (52, 1, ""),
    (45, 1, ""), (43, 1, "A"), (40, 1, "S"), (0, 1, ""), (45, 1, ""), (48, 1, "A"), (52, 1, "S"), (57, 1, ""),
]
_ACID_TURN = [  # 2-bar turnaround back to A minor
    (45, 1, "A"), (57, 1, "S"), (45, 1, ""), (57, 1, "A"), (45, 1, ""), (55, 1, "S"), (45, 1, ""), (53, 1, "A"),
    (52, 1, "S"), (45, 1, ""), (50, 1, "A"), (48, 1, "S"), (45, 1, ""), (47, 1, "S"), (48, 1, "A"), (52, 1, "S"),
    (40, 1, "A"), (52, 1, "S"), (40, 1, ""), (52, 1, "A"), (0, 1, ""), (44, 1, "S"), (47, 1, ""), (52, 1, "A"),
    (56, 1, "S"), (52, 1, ""), (47, 1, "A"), (44, 1, "S"), (40, 1, ""), (0, 1, ""), (44, 1, "A"), (47, 1, "S"),
]

# J.S. Bach, Prelude in C major BWV 846, bars 1-19 (public domain), one octave down, 16th-note arpeggio:
# each bar = two times (n1 n2 n3 n4 n5 n3 n4 n5)
_PRELUDE_BARS = [
    [48, 52, 55, 60, 64], [48, 50, 57, 62, 65], [47, 50, 55, 62, 65], [48, 52, 55, 60, 64],
    [48, 52, 57, 64, 69], [48, 50, 54, 57, 62], [47, 50, 55, 62, 67], [47, 48, 52, 55, 60],
    [45, 48, 52, 55, 60], [38, 45, 50, 54, 60], [43, 47, 50, 55, 59], [43, 46, 52, 55, 61],
    [41, 45, 50, 57, 62], [41, 44, 50, 53, 59], [40, 43, 48, 55, 60], [40, 41, 45, 48, 53],
    [38, 41, 45, 48, 53], [31, 38, 43, 47, 53], [36, 40, 43, 48, 52],
]

# L. v. Beethoven, "Ode to Joy" theme (public domain): A A' B A', quarter note = 4 sixteenths
_ODE_A = [(64, 4, ""), (64, 4, ""), (65, 4, "S"), (67, 4, "S"), (67, 4, ""), (65, 4, "S"), (64, 4, "S"), (62, 4, "S"),
          (60, 4, ""), (60, 4, ""), (62, 4, "S"), (64, 4, "S")]
_ODE_B = [(62, 4, ""), (62, 4, ""), (64, 4, "S"), (60, 4, "S"), (62, 4, ""), (64, 2, "S"), (65, 2, "S"), (64, 4, "S"),
          (60, 4, "S"), (62, 4, ""), (64, 2, "S"), (65, 2, "S"), (64, 4, "S"), (62, 4, "S"), (60, 4, "S"),
          (62, 4, "S"), (55, 8, "")]

TUNES = {
    # original acid line: A A B(a fourth up) A, turnaround
    "acid": dict(bpm=128, preset="acid", steps=_ACID_A * 2 + _transpose(_ACID_A, 5) + _ACID_A + _ACID_TURN),
    "prelude": dict(bpm=100, preset="arp", steps=[
        (n, 1, "") for bar in _PRELUDE_BARS
        for _ in range(2) for n in (bar[0], bar[1], bar[2], bar[3], bar[4], bar[2], bar[3], bar[4])
    ] + [(36, 16, "")]),
    "ode": dict(bpm=110, preset="lead", steps=(
        _ODE_A + [(64, 6, ""), (62, 2, "S"), (62, 8, "")] + _ODE_A + [(62, 6, ""), (60, 2, "S"), (60, 8, "")]
        + _ODE_B + _ODE_A + [(62, 6, ""), (60, 2, "S"), (60, 8, "")])),
}


# ---- control steps (firmware synth.h CTRL_*): note >= 128, len = value, take no time
CTRL, C_CUT, C_RAMP, C_RES, C_ENV, C_WAVE, C_VOL = 128, 128, 129, 130, 131, 132, 133


def cut(hz, ramp=None):
    """Cutoff target (Hz); with ramp (16ths) it glides there, as do later RES targets until the next RAMP."""
    import math
    v = max(0, min(255, round(16 * math.log2(hz / 16.0))))
    return [(C_RAMP, min(255, ramp or 0), ""), (C_CUT, v, "")]       # ramp always explicit (0 = jump)


def res(r, ramp=None):
    """Resonance target (1.0 = self-oscillation threshold)."""
    return [(C_RAMP, min(255, ramp or 0), ""), (C_RES, max(0, min(255, round(r * 200))), "")]


def ctrl(**kw):
    """Immediate settings: env (octaves), wave (mask 1 saw 2 pulse 4 sub 8 noise), vol (0...1)."""
    out = []
    if "env" in kw:
        out.append((C_ENV, max(0, min(255, round(kw["env"] * 16))), ""))
    if "wave" in kw:
        out.append((C_WAVE, kw["wave"], ""))
    if "vol" in kw:
        out.append((C_VOL, max(0, min(255, round(kw["vol"] * 255))), ""))
    return out


def automation(tune, t0=0.0):
    """The control steps of a tune as a behavioural-model automation function f(t, p) -> overrides."""
    import math
    s16 = tune["step_ms"] / 1000 if "step_ms" in tune else 60.0 / tune["bpm"] / 4
    p0 = PRESETS[tune["preset"]]
    cur = dict(lc=math.log2(p0.get("cutoff", 8000.0)), r=p0.get("res", 0.0))
    t, ramp, segs, steps = t0, 0, {"lc": [], "r": []}, []
    for n, ln, fl in tune["steps"]:
        if n >= CTRL:
            if n == C_RAMP:
                ramp = ln
            elif n in (C_CUT, C_RES):
                key = "lc" if n == C_CUT else "r"
                tgt = math.log2(16.0) + ln / 16 if n == C_CUT else ln / 200
                segs[key].append((t, t + ramp * s16, tgt))
            elif n == C_ENV:
                steps.append((t, dict(env_amt=ln / 16)))
            elif n == C_WAVE:
                steps.append((t, dict(saw=1.0 if ln & 1 else 0.0, pulse=1 if ln & 2 else 0, sub=1 if ln & 4 else 0,
                                      noise=1 if ln & 8 else 0)))
            elif n == C_VOL:
                steps.append((t, dict(vol=ln / 255)))
            continue
        t += ln * s16

    def value(key, t):
        v = cur[key]
        for a, b, tgt in segs[key]:                        # each segment starts from the value reached so far
            if t < a:
                break
            v = tgt if t >= b or b <= a else v + (tgt - v) * (t - a) / (b - a)
        return v

    def f(t, p):
        o = {"cutoff": 2 ** value("lc", t), "res": value("r", t)}
        for ts, d in steps:
            if ts <= t:
                o.update(d)
        return o
    return f


def _sync():
    """Lead-in of every multitrack part: one empty bar (the VCA is held closed for 0.5 s after a reset), then a
    sync step ('Y': the firmware opens the VCA fully for 4 ms, a sharp marker whatever the preset) at the
    downbeat of the count-in bar. The mix aligns the separate recordings on it and cuts both bars."""
    return [(0, 16, ""), (0, 1, "Y"), (0, 15, "")]


# ---------------------------------------------------------------------------------------------------------------
# "TouchSynth Demo" (2026, original): A minor, 118 bpm, 69 bars, seven parts recorded one at a time and mixed.
#   1-8 intro (pad, hats from 5) | 9-24 groove (acid bass, drums) | 25-40 arp (PWM) | 41-56 lead (glide, vibrato)
#   57-60 breakdown (pad, arp, hats, snare roll) | 61-68 finale (all, melody reprise) | 69 ending
DEMO_BPM = 118
_CH = {  # chord: bass root, arpeggio voicing, pad note
    "Am": (45, [57, 60, 64, 69], 64), "F": (41, [53, 57, 60, 65], 65),
    "C": (48, [55, 60, 64, 67], 64), "G": (43, [55, 59, 62, 67], 62),
}
_PROG = ["Am", "F", "C", "G"]
_CHORDS = (["Am", "Am", "F", "F", "C", "C", "G", "G"]          # 1-8 (two bars per chord)
           + _PROG * 11 + ["Am", "F", "G", "Am"]                # 9-56, cadence of the melody at 53-56
           + _PROG                                             # 57-60
           + _PROG + ["Am", "F", "G", "Am"]                    # 61-68
           + ["Am"])                                           # 69
_N_BARS = len(_CHORDS)
_REST = [(0, 16, "")]


def _bars(lo, hi):
    return range(lo, hi + 1)


def _hits(on, note, acc=()):
    """One bar of percussion: hits at the 16th positions `on`, each lasting until the next hit."""
    on = sorted(on)
    ev = [(0, on[0], "")] if on and on[0] else []
    for i, s in enumerate(on):
        ev.append((note, (on[i + 1] if i + 1 < len(on) else 16) - s, "A" if s in acc else ""))
    return ev or _REST


def _part(bar_fn):
    steps = _sync()
    for b in _bars(1, _N_BARS):
        ev = bar_fn(b, _CHORDS[b - 1])
        assert sum(ln for n, ln, _ in ev if n < CTRL) == 16, (bar_fn.__name__, b)
        steps += ev
    out = []                                                    # merge consecutive rests
    for n, ln, fl in steps:
        if out and n == 0 and out[-1][0] == 0 and not fl and not out[-1][2] and out[-1][1] + ln <= 255:
            out[-1] = (0, out[-1][1] + ln, "")
        else:
            out.append((n, ln, fl))
    return out


_PHRASE_END = {16, 24, 32, 40, 48, 56, 64}


def _kick(b, ch):
    if b in _bars(9, 56) or b in _bars(61, 68):
        return _hits([0, 4, 8, 12, 14] if b in _PHRASE_END else [0, 4, 8, 12], 45, acc=(0,))
    if b == 69:
        return _hits([0], 45, acc=(0,))
    return _REST


def _snare(b, ch):
    if b in (24, 40, 56):
        return _hits([4, 12, 13, 14, 15], 50, acc=(15,))
    if b == 60:
        return _hits([0, 2, 4, 6, 8, 9, 10, 11, 12, 13, 14, 15], 50, acc=(12, 13, 14, 15))
    if b in _bars(13, 56) or b in _bars(61, 68):
        return _hits([4, 12], 50)
    return _REST


def _hat(b, ch):
    off8, all8, all16 = [2, 6, 10, 14], list(range(0, 16, 2)), list(range(16))
    if b in _bars(5, 8) or b in _bars(57, 60):
        return _hits(off8, 60)
    if b in _bars(9, 24):
        return _hits(all8, 60, acc=off8)
    if b in _bars(25, 56) or b in _bars(61, 68):
        return _hits(all16, 60, acc=off8)
    return _REST


_BASS = [(0, ""), (0, "A"), (12, "S"), (0, ""), (None, ""), (0, "A"), (7, "S"), (0, ""),
         (0, ""), (None, ""), (12, "A"), (0, ""), (7, "S"), (0, ""), (12, "A"), (0, "S")]
_BASS_TURN = [(12, "A"), (10, "S"), (7, ""), (2, "S")]           # last four 16ths before the next phrase


def _bass(b, ch):
    root = _CH[ch][0]
    if b == 69:
        return [(root, 8, "A"), (0, 8, "")]
    if not (b in _bars(9, 56) or b in _bars(61, 68)):
        return _REST
    pat = _BASS[:12] + _BASS_TURN if (b % 4 == 0 and ch == "G") else _BASS
    return [(0, 1, "") if o is None else (root + o, 1, f) for o, f in pat]


def _arp(b, ch):
    if not (b in _bars(25, 68)):
        return _REST
    v = _CH[ch][1]
    notes = v + [v[1] + 12]
    return [(notes[i], 1, "") for i in [0, 1, 2, 3, 4, 3, 2, 1] * 2]


_MELODY = [  # 16 bars over Am F C G | Am F C G | Am F C G | Am F G Am
    [(76, 4, ""), (74, 2, "S"), (72, 2, "S"), (71, 4, "S"), (72, 4, "")],
    [(69, 8, ""), (72, 4, "S"), (77, 4, "")],
    [(76, 6, ""), (74, 2, "S"), (72, 4, "S"), (76, 4, "")],
    [(74, 8, ""), (71, 4, "S"), (67, 4, "")],
    [(76, 4, ""), (74, 2, "S"), (72, 2, "S"), (71, 4, "S"), (69, 4, "")],
    [(72, 6, ""), (69, 2, "S"), (65, 4, ""), (69, 4, "S")],
    [(67, 4, ""), (72, 4, ""), (76, 4, ""), (79, 4, "")],
    [(79, 8, ""), (77, 4, "S"), (74, 4, "S")],
    [(81, 8, "A"), (79, 4, "S"), (76, 4, "")],
    [(77, 6, ""), (76, 2, "S"), (72, 8, "")],
    [(76, 4, ""), (79, 4, ""), (84, 8, "A")],
    [(83, 8, ""), (79, 8, "S")],
    [(81, 6, ""), (79, 2, "S"), (76, 4, ""), (74, 4, "S")],
    [(72, 4, ""), (74, 4, "S"), (76, 4, "S"), (77, 4, "")],
    [(74, 8, ""), (71, 8, "S")],
    [(69, 16, "")],
]


def _lead(b, ch):
    if b in _bars(41, 56):
        return _MELODY[b - 41]
    if b in _bars(61, 68):
        return _MELODY[b - 61 + 8]                              # reprise: the last eight bars
    if b == 69:
        return [(69, 12, ""), (0, 4, "")]
    return _REST


def _pad(b, ch):
    note = _CH[ch][2]
    if b in _bars(1, 8):
        return [(note, 16, "S")] if b % 2 else [(note, 16, "")]  # one 2-bar note: legato into the second bar
    if b in _bars(9, 16) or b in _bars(57, 68):
        return [(note, 16, "")]
    if b == 69:
        return [(note, 12, ""), (0, 4, "")]
    return _REST


# Multitrack parts: recorded one at a time from the line out and mixed (tools/mix_parts.py). Firmware: CH32V006
# only (flash), not in the SHIFT + C' demo cycle; play with the console command 'tune <index>'.
PARTS = {
    "demo_kick": dict(bpm=DEMO_BPM, preset="kick", steps=_part(_kick)),
    "demo_snare": dict(bpm=DEMO_BPM, preset="snare", steps=_part(_snare)),
    "demo_hat": dict(bpm=DEMO_BPM, preset="hat", steps=_part(_hat)),
    "demo_bass": dict(bpm=DEMO_BPM, preset="acid", steps=_part(_bass)),
    "demo_arp": dict(bpm=DEMO_BPM, preset="arp", steps=_part(_arp)),
    "demo_lead": dict(bpm=DEMO_BPM, preset="lead", steps=_part(_lead)),
    "demo_pad": dict(bpm=DEMO_BPM, preset="sweep", steps=_part(_pad)),
}


# DSP test tunes (CH32V006): compiled after the pieces' parts
TESTS = {
    "moog_bass_test": dict(bpm=107, preset="moog_bass",
                           steps=[(n, 1, "") for n in [36, 36, 48, 36, 43, 36, 46, 48, 36, 36, 48, 36, 41, 43, 46, 51] * 2]),
    "moog_lead_test": dict(bpm=100, preset="moog_lead",
                           steps=[(67, 4, ""), (72, 2, ""), (74, 2, ""), (76, 6, ""), (74, 2, ""), (72, 2, ""),
                                  (79, 8, ""), (0, 4, "")]),
    "moog_open_test": dict(bpm=100, preset="moog_open",
                           steps=[(48, 8, ""), (0, 2, ""), (60, 8, ""), (0, 2, ""), (72, 8, ""), (0, 2, ""),
                                  (84, 8, ""), (0, 4, "")]),
}


# DCO against DAC (CH32V006): compiled after the part variants
_CMP_SCALE = [(n, 10, "") for n in (36, 48, 60, 72, 84, 96) for n in (n, 0)]
COMPARE = {
    "cmp_scale_dco": dict(bpm=100, preset="cmp_dco", steps=[(n, 10 if n else 2, "") for n, _, _ in _CMP_SCALE]),
    "cmp_scale_dac": dict(bpm=100, preset="cmp_dac", steps=[(n, 10 if n else 2, "") for n, _, _ in _CMP_SCALE]),
    "acid_dac": dict(TUNES["acid"], preset="acid_dac"),
    "ode_dac": dict(TUNES["ode"], preset="lead_dac"),
}


def to_notes(tune, gate=0.8, t0=0.05):
    """Expand a tune into (t_on, dur, midi, overrides) events for behav.firmware()."""
    p = PRESETS[tune["preset"]]
    s16 = tune["step_ms"] / 1000 if "step_ms" in tune else 60.0 / tune["bpm"] / 4
    t, out = t0, []
    for note, ln, fl in tune["steps"]:
        if note >= CTRL:                                   # control step: no time (see automation())
            continue
        dur = ln * s16
        if note:
            ov = {}
            if "A" in fl:
                ov.update(p.get("accent", {}))
            if "S" in fl:
                ov.update(p.get("slide", dict(glide=0.06)))
            else:
                ov.setdefault("glide", p.get("glide", 0.0) if "S" in fl else 0.0)
            g = 1.0 if ("S" in fl or "H" in fl) else gate
            if "T" in fl and out and out[-1][2] == note:      # tie: extend the previous note, no new attack
                t_on, _, _, ov0 = out[-1]
                out[-1] = (t_on, t + dur * g - t_on, note, ov0)
            else:
                out.append((t, dur * g, note, ov))
        t += dur
    return out, t + 0.6


def to_c(name, tune):
    """C array for the firmware (note, len, flags)."""
    fl = lambda f: ("1" if "S" in f else "0") + "|" + ("2" if "A" in f else "0")
    body = ",\n    ".join(f"{{{n:3d}, {l:2d}, {fl(f)}}}" for n, l, f in tune["steps"])
    return (f"static const tune_step_t tune_{name}[] = {{\n    {body}\n}};  /* {tune['bpm']} bpm, "
            f"preset {tune['preset']} */\n")
