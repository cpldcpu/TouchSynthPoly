/* TouchSynth voice engine. Mirrors the firmware layer of the behavioural model (sim/behav/behav.py):
 * mono with last-note priority, exponential ADSR envelopes, glide, triangle LFO, key tracking,
 * accent / slide for the demo tunes. All maths in fixed point (the CH32V003 has no multiplier). */
#include "board.h"
#include "hw.h"
#include "synth.h"
#include "dsp.h"
#include "tables.h"
#if BOARD_CARD
#include "cal.h"                                    /* the card's loopback calibration */
#endif

patch_t patch;
volatile uint8_t synth_manual, synth_mute;

static const patch_t presets[N_PRESETS] = { PRESET_TABLE };
static const char *const preset_names[N_PRESETS] = { PRESET_NAMES };
#if HAS_TUNES
static const tune_t tunes[N_TUNES] = { TUNE_TABLE };
static const char *const tune_names[N_TUNES] = { TUNE_NAMES };
const uint8_t synth_n_tunes = N_TUNES, synth_n_demos = N_DEMOS;
#else
const uint8_t synth_n_tunes = 0, synth_n_demos = 0;   /* card: no tunes (the tables in tables.h stay unused) */
#endif
static int8_t preset_i;
const uint8_t synth_n_presets = N_PRESETS;

/* ------------------------------------------------------------------ envelopes (Q15 level) */
typedef struct { uint8_t stage; int32_t level; } env_t;   /* stage: 0 idle, 1 attack, 2 decay/sustain, 3 release */
static env_t fenv, aenv;

static void env_tick(env_t *e, const uint8_t *p)
{
	switch (e->stage) {
	case 1:
		e->level += time_step[p[0]];
		if (e->level >= 32767) { e->level = 32767; e->stage = 2; }
		break;
	case 2: {
		int32_t sus = ((int32_t)p[2] * 32767) / 255;
		e->level = sus + (((e->level - sus) * (int32_t)time_coef[p[1]]) >> 16);
		break; }
	case 3:
		e->level = (e->level * (int32_t)time_coef[p[3]]) >> 16;
		if (e->level < 4) { e->level = 0; e->stage = 0; }
		break;
	}
}

/* ------------------------------------------------------------------ voice state */
static int32_t pitch = -1, target;      /* 1/256 semitone (MIDI * 256) */
static uint8_t cur_flags, glide_idx;
static int32_t penv;                    /* pitch envelope offset, 1/256 semitone */
static uint8_t hit_ms;                  /* ms since the last attack (saturates), for the wave switch */
static uint32_t lfo_phase;
static uint16_t boot_ms;
static uint8_t stack[8], n_stack;
static uint8_t gate;                    /* a note is held (bus VOICE_STATE compares with it) */
static int32_t bend, tuning;            /* 1/256 semitone: bus CTRL 0 (pitch bend), CONFIG */
static uint8_t bend_range = 2;          /* [2026-12-06] semitones at full bend (PARAM 54 BEND_RANGE) */
static uint16_t wheel, expr = 16383;    /* bus CTRL 1 (mod wheel: vibrato), 3 (expression: level) */
static uint8_t pan_i = PAN_N / 2;       /* bus CTRL 6 (card): R share pan_i / (PAN_N - 1), centre 64 */
static int32_t pitch_out;               /* the last tick's oscillator pitch (diagnostics) */
static uint16_t vel_lvl = 256, vel_amt = 256;   /* [2026-12-06] velocity (patch.vel_sens): level and filter-envelope
                                                   factors, Q8, set at each bus NOTE_ON */

static void voice_trigger(int32_t p, uint8_t flags)
{
	target = p;
	if (pitch < 0)
		pitch = target;
	cur_flags = flags;
	glide_idx = (flags & STEP_SLIDE) ? patch.slide_glide : patch.glide;
	penv = (int32_t)patch.penv_amt << 8;
	hit_ms = 0;
	fenv.stage = 1;
	aenv.stage = 1;
#if defined(CH32V006)
	if (patch.dsp)                                  /* digital voice: strike the modal bank; [2026-12-06] fm: restart
	                                                   the index envelopes, their peaks scaled by the velocity */
		dsp_strike((p + 128) >> 8, dsp_kind() == DSP_FM ? (vel_amt > 255 ? 255 : vel_amt)
		                                                : (flags & STEP_ACCENT) ? patch.acc_vol : patch.vol);
#endif
}

static void voice_legato(int32_t p)
{
	target = p;
}

static void voice_release(void)
{
	if (fenv.stage) fenv.stage = 3;
	if (aenv.stage) aenv.stage = 3;
}

#if HAS_DCO
/* ------------------------------------------------------------------ pitch -> timer */
static uint32_t pitch_counts(int32_t p)
{
	if (p < (12 << 8)) p = 12 << 8;
	if (p > (131 << 8)) p = 131 << 8;
	int32_t rel = p - (120 << 8);                   /* top_octave_counts starts at MIDI 120 */
	int oct = 0;
	while (rel < 0) { rel += 12 << 8; oct++; }
	int i = rel >> 4, f = rel & 15;
	uint32_t c = top_octave_counts[i] - (((uint32_t)(top_octave_counts[i] - top_octave_counts[i + 1]) * f) >> 4);
	return c << oct;
}

uint32_t synth_pitch_counts(int32_t p) { return pitch_counts(p); }

static uint16_t amp_code(uint32_t ticks)
{
	uint32_t c = AMP_K / (ticks - RESET_COUNTS);
	return c > 4095 ? 4095 : c;
}

static uint32_t last_counts;                        /* timer state of the DCO, 0 = to be set */

static uint32_t set_dco(int32_t p, uint8_t pw)
{
	static uint16_t psc, arr;
	static uint8_t last_pw;
	uint32_t counts = pitch_counts(p);
	if (counts != last_counts || pw != last_pw) {     /* touch the timer only on changes */
		psc = (counts >> 16) + 1;
		arr = counts / psc;
		hw_dco_set(psc, arr, pw);
		last_counts = counts;
		last_pw = pw;
	}
	return (uint32_t)psc * arr;
}

void synth_dco_note(uint16_t pitch256)
{
	uint32_t ticks = set_dco(pitch256, 0);
	hw_cv_set(CV_AMP, amp_code(ticks));
}
#endif

/* ------------------------------------------------------------------ tune player */
static int8_t tune_i = -1;
static uint8_t sync_ms;
#if HAS_TUNES
static uint16_t step_i, step_t, step_len, step_gate;

/* control steps (note >= CTRL_BASE): take no time, set a parameter; cutoff and resonance glide to their target
   over the ramp length set by CTRL_RAMP (in 16ths of the tune) */
static uint16_t ramp_16th;
static int32_t cut_fp, cut_inc, res_fp, res_inc;    /* 1/256 octave and res units, << 8 */
static uint16_t cut_ms, res_ms;

static void ramps_reset(void)
{
	ramp_16th = 0;
	cut_ms = res_ms = 0;
}

static void ctrl(uint8_t c, uint8_t v, const tune_t *t)
{
	uint32_t ms = (uint32_t)ramp_16th * t->step_ms;
	switch (c) {
	case CTRL_CUT:
		cut_fp = (int32_t)patch.cutoff << 8;
		if (ms) { cut_inc = (((int32_t)v * 16 << 8) - cut_fp) / (int32_t)ms; cut_ms = ms; }
		else { patch.cutoff = v * 16; cut_ms = 0; }
		break;
	case CTRL_RAMP: ramp_16th = v; break;
	case CTRL_RES:
		res_fp = (int32_t)patch.res << 8;
		if (ms) { res_inc = (((int32_t)v << 8) - res_fp) / (int32_t)ms; res_ms = ms; }
		else { patch.res = v; res_ms = 0; }
		break;
	case CTRL_ENV: patch.env_amt = patch.acc_env_amt = v * 16; break;
	case CTRL_WAVE: patch.wave = v; break;
	case CTRL_VOL: patch.vol = patch.acc_vol = v; break;
	}
}

static void ramps_tick(void)
{
	if (cut_ms) { cut_fp += cut_inc; cut_ms--; patch.cutoff = cut_fp >> 8; }
	if (res_ms) { res_fp += res_inc; res_ms--; patch.res = res_fp >> 8; }
}

static void tune_tick(void)
{
	if (tune_i < 0)
		return;
	const tune_t *t = &tunes[tune_i];
	if (step_t == 0) {
		while (step_i < t->n && t->steps[step_i].note >= CTRL_BASE) {     /* control steps: no time */
			ctrl(t->steps[step_i].note, t->steps[step_i].len, t);
			step_i++;
		}
		if (step_i >= t->n) {                       /* end of tune */
			voice_release();
			tune_i = -1;
			return;
		}
		const tune_step_t *s = &t->steps[step_i];
		step_len = t->step_ms * s->len;
		step_gate = (s->flags & STEP_SLIDE) ? step_len : step_len * 4 / 5;
		if (s->flags & STEP_SYNC)
			sync_ms = 4;
		if (s->note && !(s->flags & STEP_TIE))
			voice_trigger((int32_t)s->note << 8, s->flags);
	}
	if (++step_t == step_gate && t->steps[step_i].note && !(t->steps[step_i].flags & STEP_HOLD))
		voice_release();
	if (step_t >= step_len) {
		step_t = 0;
		step_i++;
	}
}

void synth_tune_play(int i)
{
	__disable_irq();
	if (i >= 0 && i < N_TUNES) {
		synth_preset(tunes[i].preset);
		ramps_reset();
		tune_i = i;
		step_i = step_t = 0;
	} else {
		tune_i = -1;
		voice_release();
	}
	__enable_irq();
}

int synth_tune_playing(void) { return tune_i; }
const char *synth_tune_name(int i) { return (i >= 0 && i < N_TUNES) ? tune_names[i] : "?"; }
#else
static void tune_tick(void) {}
static void ramps_tick(void) {}
void synth_tune_play(int i) { (void)i; }
int synth_tune_playing(void) { return -1; }
const char *synth_tune_name(int i) { (void)i; return "?"; }
#endif

/* ------------------------------------------------------------------ control tick (1 kHz) */
void synth_tick(void)
{
	if (boot_ms < 1000)
		boot_ms++;
	tune_tick();
	ramps_tick();
	env_tick(&fenv, patch.fenv);
	env_tick(&aenv, patch.aenv);
	if (synth_manual)
		return;
#if defined(CH32V006)
	if (patch.dsp) {                                /* the DAC carrier runs from the patch select on, not only from
		                                               the first note (no start-up at a note's V_n) */
		uint16_t arr, half;
		dsp_carrier(&arr, &half);
		hw_dac_start(arr, half, dsp_fill);          /* no-op while it runs with these settings */
	} else if (hw_dac_active()) {
		hw_dac_stop();                              /* TIM2 back in DCO mode from its reset state */
#if HAS_DCO
		last_counts = 0;
#endif
	}
#endif
	if (pitch < 0) {                                /* no note yet: only the sync marker can open the VCA */
		if (sync_ms) {
			sync_ms--;
			hw_cv_set(CV_VCA, (sync_ms && boot_ms >= 500) ? 4095 : 0);
		}
		return;
	}

	/* pitch: glide, vibrato */
	if (glide_idx) {
		pitch = target + (((pitch - target) * (int32_t)time_coef[glide_idx]) >> 16);
		if (pitch - target < 3 && target - pitch < 3)
			pitch = target;
	} else {
		pitch = target;
	}
	lfo_phase += (uint32_t)patch.lfo_rate * 42950u;  /* 2^32 / 100 000 per 0.01 Hz and ms */
	uint16_t ph = lfo_phase >> 16;
	int32_t tri = ph < 32768 ? (int32_t)ph * 2 - 32768 : 32767 - ((int32_t)ph - 32768) * 2;   /* Q15 */
	int32_t depth = patch.lfo_pitch + (((int32_t)wheel * 50) >> 14);   /* cent; the wheel adds up to 50 */
	int32_t pm = pitch + ((depth * tri / 100) * 256 >> 15) + penv + bend + tuning;
	pitch_out = pm;
	penv = (penv * (int32_t)time_coef[patch.penv_dec]) >> 16;    /* the DCO is a timer: pitch sweeps are free */
	if (hit_ms < 255)
		hit_ms++;
	uint8_t wave = (patch.wave_ms && hit_ms > patch.wave_ms) ? patch.wave2 : patch.wave;
	int quiet = aenv.stage != 1 && aenv.level < 16; /* envelope below -66 dB: sources off, or they leak through */
	if (quiet)                                      /* the closed VCA at ~-40 dB (drum tails, rests) */
		wave = 0;

	/* oscillator */
	int32_t pw = patch.pw + (((int32_t)patch.lfo_pw * tri) >> 15);
	if (pw < 8) pw = 8;
	if (pw > 247) pw = 247;
	if (patch.dsp) {                                /* DAC mode: TIM2 is the PWM DAC, the DCO is parked */
#if defined(CH32V006)
		uint16_t arr, half;
		dsp_carrier(&arr, &half);
		hw_dac_start(arr, half, dsp_fill);          /* no-op while it runs with these settings */
		dsp_pitch(pm, !quiet);
#endif
		hw_dco_waves(0, wave & WAVE_NOISE);
		hw_cv_set(CV_AMP, 0);
	} else {
		if (hw_dac_active()) {
			hw_dac_stop();                          /* TIM2 back in DCO mode from its reset state */
#if HAS_DCO
			last_counts = 0;
#endif
		}
#if HAS_DCO
		uint32_t ticks = set_dco(pm, (wave & WAVE_PULSE) ? pw : 0);
		hw_dco_waves(wave & WAVE_SUB, wave & WAVE_NOISE);
		hw_cv_set(CV_AMP, (wave & WAVE_SAW) ? amp_code(ticks) : 0);
#endif                                              /* card: no DCO, a patch without a DSP voice is silent */
	}

	/* filter: base + envelope + key tracking (around C4), in 1/256 octave */
	int32_t amt = (cur_flags & STEP_ACCENT) ? patch.acc_env_amt : patch.env_amt;
	amt = (amt * vel_amt) >> 8;
	int32_t cut = patch.cutoff + ((amt * fenv.level) >> 15) +
	              ((int32_t)patch.keytrack * (pm - (60 << 8))) / (12 * 255);
	if (cut < 0) cut = 0;
	if (cut > (CUT_TAB_N - 2) * 16) cut = (CUT_TAB_N - 2) * 16;
	int i = cut >> 4, f = cut & 15;
	int cc = cut_code[i] + (((int32_t)(cut_code[i + 1] - cut_code[i]) * f) >> 4);
#if BOARD_CARD
	if (cal.valid & CAL_CUT)                        /* the card's measured law (cal.c) */
		cc = cal_cut_code(cut);
#endif
	hw_cv_set(CV_CUT, cc);
#if BOARD_CARD
	uint32_t thr = (cal.valid & CAL_RES) ? cal_res_code(cc) : RES_THR_CODE;   /* at the cutoff just set */
#else
	uint32_t thr = RES_THR_CODE;
#endif
	uint32_t res = (uint32_t)patch.res * thr / 200;
	hw_cv_set(CV_RES, res);

	/* amplifier (VCA held closed for 0.5 s after boot while the coupling capacitors settle) */
	int32_t vol = (cur_flags & STEP_ACCENT) ? patch.acc_vol : patch.vol;
	vol = (vol * (expr + 1)) >> 14;
	vol = (vol * vel_lvl) >> 8;
#if BOARD_CARD
	vol = (vol * pan_gain[pan_i]) >> 12;            /* constant power: full at the centre, 0.707 at hard pan */
#endif
	int32_t a = (vol * aenv.level) >> 11;           /* 0...4079 */
	i = a >> 6; f = a & 63;
	uint16_t vc = vca_code[i] + (((int32_t)(vca_code[i + 1] - vca_code[i]) * f) >> 6);
	if (sync_ms) {                                  /* alignment marker: the VCA offset step shows at any setting */
		sync_ms--;
		vc = 4095;
	}
	hw_cv_set(CV_VCA, (boot_ms < 500 || synth_mute) ? 0 : vc);
}

/* ------------------------------------------------------------------ notes (called from the main loop) */
void synth_note_on(uint8_t note, uint8_t flags)
{
	uint32_t s = irq_save();
	if (tune_i >= 0)
		tune_i = -1;
	for (int k = 0; k < n_stack; k++)               /* remove if already held, then push */
		if (stack[k] == note) { for (; k < n_stack - 1; k++) stack[k] = stack[k + 1]; n_stack--; break; }
	if (n_stack < sizeof(stack))
		stack[n_stack++] = note;
	voice_trigger((int32_t)note << 8, flags);
	gate = 1;
	irq_restore(s);
}

void synth_note_off(uint8_t note)
{
	uint32_t s = irq_save();
	for (int k = 0; k < n_stack; k++)
		if (stack[k] == note) { for (; k < n_stack - 1; k++) stack[k] = stack[k + 1]; n_stack--; break; }
	if (n_stack) {
		voice_legato((int32_t)stack[n_stack - 1] << 8);   /* back to the previous held note */
	} else {
		voice_release();
		gate = 0;
	}
	irq_restore(s);
}

void synth_all_off(void)
{
	uint32_t s = irq_save();
	n_stack = 0;
	tune_i = -1;
	gate = 0;
	voice_release();
	irq_restore(s);
}

void synth_preset(int i)
{
	if (i < 0 || i >= N_PRESETS)
		return;
	uint32_t s = irq_save();
	patch = presets[i];
	preset_i = i;
	irq_restore(s);
#if defined(CH32V006)
	dsp_select(patch.dsp);                          /* outside the lock: the renderer may run meanwhile */
#endif
}

/* ------------------------------------------------------------------ bus events (control tick, bus.c) */
void synth_bus_note_on(int32_t p, uint8_t vel, uint8_t flags)
{
	tune_i = -1;
	n_stack = 0;
	if ((flags & SYNTH_LEGATO) && gate) {           /* glide from the current pitch, envelopes continue */
		voice_legato(p);
		if (!glide_idx)
			glide_idx = patch.glide ? patch.glide : patch.slide_glide;
	} else {
		/* [2026-12-06] velocity sensitivity (patch.vel_sens 0...255, 0 = off): level (32 + 224 (v/127)^2)/256, i.e.
		   0 dB at 127, -9 dB at 64, -14 dB at 40, and the filter-envelope depth 2v/256 (brighter when louder),
		   each blended with 1 by vel_sens */
		uint32_t v = vel > 127 ? 127 : vel, vs = patch.vel_sens;
		uint32_t lv = 32 + (224 * v * v) / (127 * 127), am = 2 * v;
		vel_lvl = 256 - ((vs * (256 - lv)) >> 8);
		vel_amt = 256 - ((vs * (256 - am)) >> 8);
		voice_trigger(p, vel >= 100 ? STEP_ACCENT : 0);   /* high velocity = accent, as over MIDI */
		if (flags & SYNTH_RETRIG)
			fenv.level = aenv.level = 0;
	}
#if defined(CH32V006)
	if (flags & SYNTH_PHASE)
		dsp_phase_reset();
#endif
	gate = 1;
}

void synth_bus_note_off(void)
{
	n_stack = 0;
	gate = 0;
	voice_release();
}

void synth_bus_pitch(int32_t p) { target = p; }

int synth_bus_state(int g, int32_t p)               /* VOICE_STATE: 1 if the voice had to be corrected */
{
	if (g && !gate) {                               /* a NOTE_ON was lost */
		synth_bus_note_on(p, 64, 0);
		return 1;
	}
	if (!g && gate) {                               /* a NOTE_OFF was lost */
		synth_bus_note_off();
		return 1;
	}
	if (g && target != p) {                         /* a PITCH was lost */
		target = p;
		return 1;
	}
	return 0;
}

void synth_bus_ctrl(uint8_t id, int16_t v)
{
	switch (id) {
	case 0: bend = (v * bend_range) / 32; break;    /* -8192...8191 = +-bend_range semitones (1/256 semitone) */
	case 1: wheel = v < 0 ? 0 : v > 16383 ? 16383 : v; break;
	case 3: expr = v < 0 ? 0 : v > 16383 ? 16383 : v; break;
	case 5: lfo_phase = 0; break;
	case 6: synth_pan(((v < 0 ? 0 : v) + 64) >> 7); break;   /* pan 0...16383, centre 8192 -> 0...128 */
	}                                               /* 2 pressure, 4 tempo: not used yet */
}

static int16_t pan_cal;                             /* pan centre calibration, duty units (1/4096; console pancal) */

void synth_pan(int i)                               /* 0 hard left ... 64 centre ... 128 hard right */
{
	pan_i = i < 0 ? 0 : i > PAN_N - 1 ? PAN_N - 1 : i;
#if BOARD_CARD
	int32_t d = (int32_t)pan_duty[pan_i] + pan_cal;
	hw_pan_set(d < 0 ? 0 : d > 4096 ? 4096 : d);
#endif
}

int synth_pan_index(void) { return pan_i; }

void synth_pan_cal_set(int units)                   /* takes effect at once (the pan is set again) */
{
	pan_cal = units < -PAN_CAL_MAX ? -PAN_CAL_MAX : units > PAN_CAL_MAX ? PAN_CAL_MAX : units;
	synth_pan(pan_i);
}

int synth_pan_cal(void) { return pan_cal; }

void synth_bus_tuning(int16_t t) { tuning = t; }

/* PARAM: the patch parameters (midi.md 4) that map onto patch_t directly; the others are ignored for now */
static uint8_t time_idx(int16_t v) { return v < 0 ? 0 : v > 127 ? 127 : v; }

int synth_bus_param(uint8_t id, int16_t v)
{
	switch (id) {
#if defined(CH32V006)
	case 2: case 8: case 14: dsp_osc_tune(id / 6, v, -1000); break;   /* [2026-12-06] OSCn_COARSE, semitones */
	case 3: case 9: case 15: dsp_osc_tune(id / 6, -1000, v); break;   /* OSCn_FINE, cent */
#endif
	case 54: bend_range = v < 0 ? 0 : v > 24 ? 24 : v; break;   /* [2026-12-06] BEND_RANGE, semitones */
	case 20: patch.glide = time_idx(v); break;
	case 28: patch.lfo_pitch = v < 0 ? 0 : v > 255 ? 255 : v; break;
	case 32: patch.cutoff = v + 82; break;          /* above 20 Hz -> above CUT_F0_HZ (16): 256 log2(20 / 16) */
	case 33: patch.res = v < 0 ? 0 : v > 255 ? 255 : v; break;
	case 34: patch.env_amt = patch.acc_env_amt = v; break;
	case 35: patch.keytrack = v < 0 ? 0 : v > 255 ? 255 : v; break;
	case 38: case 39: case 41: patch.fenv[id - 38] = time_idx(v); break;
	case 40: patch.fenv[2] = time_idx(v) * 2; break;   /* sustain 0...127 -> 0...254 */
	case 42: case 43: case 45: patch.aenv[id - 42] = time_idx(v); break;
	case 44: patch.aenv[2] = time_idx(v) * 2; break;
	case 47: patch.vol = patch.acc_vol = time_idx(v) * 2; break;
	default: return 0;
	}
	return 1;
}

void synth_bus_preset(int i)                        /* PATCH_SELECT, in the tick */
{
	if (i < 0 || i >= N_PRESETS || i == preset_i)
		return;
	patch = presets[i];
	preset_i = i;
#if defined(CH32V006)
	dsp_select(patch.dsp);
#endif
}

int synth_gate(void) { return gate; }
int32_t synth_pitch(void) { return pitch_out; }

int synth_preset_index(void) { return preset_i; }
const char *synth_preset_name(int i) { return (i >= 0 && i < N_PRESETS) ? preset_names[i] : "?"; }

void synth_init(void)
{
	synth_preset(0);
	synth_pan(PAN_N / 2);
}
