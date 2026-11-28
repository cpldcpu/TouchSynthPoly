/* Voice card loopback calibration (docs/calibration.md). Card build only.

   The loopback (PC4, ADC A2) sees VCAOUT, the left output, through 10k / 15k: one count = 1.343 mV at VCAOUT. Every
   routine runs with the DAC off (the capture shares its RAM) and the engine paused (manual mode), the pan hard left so
   that L carries the whole VCA output, and the filter self-oscillating where a test signal is needed. Calibration is
   therefore audible on the line out (about 9 s for all four).

   1. VCA trim: the step at VCAOUT when the VCA opens without a signal is linear in the trim code (card 1: -1.95 mV
      per code, settled within 10 ms); measured at codes 64 and 192, the null is interpolated, then the residual is
      measured at it. The step is the mean over 100 ... 300 ms after the opening: the opening also has a transient of
      its own, independent of the trim (card 1: +15 mV at 10 ms, -6 mV at 40 ms, +9 mV at 150 ms), and a reading at
      a single instant (first version: 40 ms) nulls that instead (it left +10 mV in steady state).
   2. Cutoff law: the self-oscillation frequency at CV_CUT 800 ... 3200 in steps of 400 (seven knots, about 0.2 to
      9 kHz on card 1), joined piecewise linearly in log frequency. The ladder self-oscillates at its pole frequency,
      the -3 dB cutoff of the 4-pole response lies at sqrt(2^(1/4) - 1) = 0.435 of it (K = 2.2985), so each knot
      gives the code for a -3 dB cutoff of f / K. A segment that rises less than 40 % of the median segment marks
      the ceiling (card 1 at programmer power: about 9 kHz): the engine holds the last knot instead of driving the
      filter into it. A check point at CV_CUT 2200 tests the interpolation. (A straight line through three points
      missed card 1's law by 24 cent: it bends above 2200 before the ceiling.)
   3. Resonance threshold: CV_RES bisected (8 codes) for the smallest value that oscillates within 150 ms from
      silence, at CV_CUT 2000 and then at 1200 and 2800 (window +-640 around the first): the threshold falls with the
      cutoff (card 1: 2586 / 2465 / 2253), so one value let the filter sing at 95 % above 2800. The engine maps patch
      resonance 200 to the threshold interpolated at the CV_CUT it sets (cal_res_code).
   4. Pan centre: L at the centre against L at hard left (console pancal, PAN_CAL_K), up to three passes.

   Flash: the 256-byte page at 0x0800F700 (the last of the 62 KB), fast page erase and program (reference manual
   18.4.5 / 18.4.6, as ch32fun's flashtest example), refused when the program image reaches the page. */
#include "board.h"
#if BOARD_CARD
#include "ch32fun.h"
#include <stddef.h>
#include <stdio.h>
#include <string.h>
#include "hw.h"
#include "synth.h"
#include "tables.h"
#include "cal.h"

cal_t cal;
volatile uint8_t cal_req, cal_busy;

#define CAL_ADDR    0x0800F700u
#define CAL_MAGIC   0xCA1B
#define CAL_VERSION 3
#define ADC_MV      (3300.0f / 4095.0f / 0.6f)      /* mV at VCAOUT per loopback count */
#define CAP_N       1280                            /* 25.6 ms at 20 us (hw_scratch: 2560 bytes) */
#define cap         ((uint16_t *)hw_scratch)
#define CUT_K       2.2985f                         /* self-oscillation frequency / -3 dB cutoff (4 poles) */
#define VCA_OPEN    3236
#define RES_ON_MV   34.0f                           /* rms that counts as self-oscillation (full: about 250 mV) */

int cal_cut_code(int32_t cut)                       /* the engine's cutoff (1/256 octave above 16 Hz) -> CV_CUT */
{
	int n = cal.cut_n, k = 0;
	if (n < 2)
		return 0;
	if (cut >= cal.cut_u[n - 1])                    /* at or above the last knot: the ceiling, hold */
		return cal.cut_c[n - 1];
	while (k < n - 2 && cut >= cal.cut_u[k + 1])    /* below the first knot: the first segment, extended */
		k++;
	int32_t du = cal.cut_u[k + 1] - cal.cut_u[k], dc = cal.cut_c[k + 1] - cal.cut_c[k];
	int32_t c = cal.cut_c[k] + ((cut - cal.cut_u[k]) * dc + du / 2) / du;
	return c < 0 ? 0 : c > 4095 ? 4095 : c;
}

int cal_res_code(int c)                             /* the threshold at CV_CUT c: linear through the three points */
{
	int a = c < 2000 ? RES_CUT_LO : 2000, ta = c < 2000 ? cal.res_lo : cal.res_thr;
	int tb = c < 2000 ? cal.res_thr : cal.res_hi;
	int32_t t = ta + ((int32_t)(c - a) * (tb - ta) + 400) / 800;   /* both segments are 800 codes wide */
	return t < 1000 ? 1000 : t > 4095 ? 4095 : t;
}

static void cal_apply(void)
{
	hw_trim_set((cal.valid & CAL_TRIM) ? cal.trim : 128);
	synth_pan_cal_set((cal.valid & CAL_PAN) ? cal.pan : 0);
	/* the cutoff law and the resonance threshold are read by the engine (synth.c) from cal */
}

static uint16_t checksum(const cal_t *c)
{
	const uint8_t *p = (const uint8_t *)c;
	uint16_t s = 0x5A5A;
	for (unsigned i = 0; i < offsetof(cal_t, sum); i++)
		s = (uint16_t)((s << 1) | (s >> 15)) + p[i];
	return s;
}

void cal_init(void)
{
	const cal_t *f = (const cal_t *)CAL_ADDR;
	if (f->magic == CAL_MAGIC && f->version == CAL_VERSION && f->sum == checksum(f))
		memcpy(&cal, f, sizeof cal);
	else
		memset(&cal, 0, sizeof cal);
	cal_apply();
}

#if HAS_CAL_RUN
static int v;                                       /* verbose: print each step (console) */

/* ------------------------------------------------------------------ loopback measurements */
static float cap_us;                                /* capture sample period, us */

static int capture(int n, int us)
{
	uint32_t el = hw_capture(cap, n, us);
	cap_us = (float)el / n;
	return n;
}

static float level_mv(int us)                       /* mean of 256 samples us apart, mV at VCAOUT (80 us: one 50 Hz
	                                                   period, the hum averages out; 800 us: 205 ms) */
{
	int n = capture(256, us);
	uint32_t s = 0;
	for (int i = 2; i < n; i++)                     /* (the first conversion is an ADC start-up artefact) */
		s += cap[i];
	return (float)s / (n - 2) * ADC_MV;
}

static float mean_counts(int a, int b)
{
	uint32_t s = 0;
	for (int i = a; i < b; i++)
		s += cap[i];
	return (float)s / (b - a);
}

/* rising crossings of the mean, interpolated: first and last crossing and their count. Hysteresis: a crossing counts
   only after the signal was below the mean by an eighth of its peak-to-peak (noise near the mean, a slow drift) */
static int crossings(int n, float m, float *t0, float *t1)
{
	uint16_t lo = 0xFFFF, hi = 0;
	for (int i = 2; i < n; i++) {
		if (cap[i] < lo) lo = cap[i];
		if (cap[i] > hi) hi = cap[i];
	}
	float h = (hi - lo) / 8.0f;
	int k = 0, armed = 0;
	for (int i = 3; i < n; i++) {
		float a = cap[i - 1], b = cap[i];
		if (b < m - h)
			armed = 1;
		if (armed && a < m && b >= m) {
			float t = (i - 1) + (m - a) / (b - a);
			if (k == 0) *t0 = t;
			*t1 = t;
			k++;
			armed = 0;
		}
	}
	return k;
}

static float freq_at(int us)
{
	int n = capture(CAP_N, us);
	float m = mean_counts(2, n), t0 = 0, t1 = 0;
	int k = crossings(n, m, &t0, &t1);
	if (k < 3 || t1 <= t0)
		return 0;
	return (k - 1) * 1e6f / ((t1 - t0) * cap_us);
}

float cal_freq(void)                                /* 25.6 ms at 20 us; below 600 Hz again over 77 ms at 60 us */
{
	float f = freq_at(20);
	return (f > 0 && f < 600) ? freq_at(60) : f;
}

static float freq_sure(void)                        /* two readings within 0.5 %, else the median of three */
{
	float a = cal_freq(), b = cal_freq();
	if (a > 0 && b > 0 && (a > b ? a / b : b / a) < 1.005f)
		return (a + b) / 2;
	float c = cal_freq();
	return a > b ? (b > c ? b : a > c ? c : a) : (a > c ? a : b > c ? c : b);
}

float cal_rms(void)
{
	int n = capture(1024, 20);
	float m = mean_counts(2, n), t0 = 0, t1 = 0;
	int k = crossings(n, m, &t0, &t1);
	if (k < 3)
		return -1;
	int a = (int)t0 + 1, b = (int)t1 + 1;
	m = mean_counts(a, b);
	float q = 0;
	for (int i = a; i < b; i++) {
		float d = cap[i] - m;
		q += d * d;
	}
	float x = q / (b - a), r = x > 1 ? x / 2 : 1;   /* sqrt by Newton (no libm) */
	for (int i = 0; i < 20; i++)
		r = 0.5f * (r + x / r);
	return r * ADC_MV;
}

static float log2_(float x)                         /* by squaring: exact to about 1e-5 (no libm) */
{
	int e = 0;
	while (x >= 2.0f) { x *= 0.5f; e++; }
	while (x < 1.0f) { x *= 2.0f; e--; }
	float r = e, b = 0.5f;
	for (int i = 0; i < 20; i++) {
		x *= x;
		if (x >= 2.0f) { x *= 0.5f; r += b; }
		b *= 0.5f;
	}
	return r;
}

static void cvs(int cut, int res, int vca)
{
	hw_cv_set(CV_CUT, cut);
	hw_cv_set(CV_RES, res);
	hw_cv_set(CV_VCA, vca);
}

/* ------------------------------------------------------------------ 1. VCA trim */
static int cal_trim(void)
{
	static const uint8_t t[2] = { 64, 192 };
	float s[2];
	cvs(3920, 0, 0);
	for (int k = 0; k < 2; k++) {
		hw_trim_set(t[k]);
		hw_cv_set(CV_VCA, 0);
		Delay_Ms(150);                              /* the trim network: 2 x (10k, 1 uF) */
		float a = level_mv(80);
		hw_cv_set(CV_VCA, 4095);
		Delay_Ms(100);
		s[k] = level_mv(800) - a;                   /* 100 ... 305 ms after the opening */
	}
	hw_cv_set(CV_VCA, 0);
	if (s[0] - s[1] < 30) {                         /* expected about 240 mV: no lever, VCA not opening */
		if (v) printf("cal trim: no response (steps %d / %d mV)\n", (int)s[0], (int)s[1]);
		return 0;
	}
	float tn = t[0] + (t[1] - t[0]) * s[0] / (s[0] - s[1]);
	int ti = tn < 0 ? 0 : tn > 255 ? 255 : (int)(tn + 0.5f);
	hw_trim_set(ti);
	Delay_Ms(150);
	float a = level_mv(80);
	hw_cv_set(CV_VCA, 4095);
	Delay_Ms(100);
	float r = level_mv(800) - a;
	hw_cv_set(CV_VCA, 0);
	cal.trim = ti;
	cal.trim_res = r * 10 < -127 ? -127 : r * 10 > 127 ? 127 : (int)(r * 10);
	if (v)
		printf("cal trim: step %d mV at 64, %d mV at 192 -> code %d, residual %d.%d mV\n", (int)s[0], (int)s[1],
		       ti, cal.trim_res / 10, (cal.trim_res < 0 ? -cal.trim_res : cal.trim_res) % 10);
	return 1;
}

/* ------------------------------------------------------------------ 2. cutoff law */
static int cal_cut(void)
{
	float u[CAL_CUT_N], top = 0;
	cvs(800, 4095, VCA_OPEN);
	Delay_Ms(300);
	for (int k = 0; k < CAL_CUT_N; k++) {
		int c = 800 + 400 * k;
		hw_cv_set(CV_CUT, c);
		Delay_Ms(80);
		float f = freq_sure();
		if (f < 40) {
			if (v) printf("cal cut: no self-oscillation at code %d\n", c);
			return 0;
		}
		if (f > top) top = f;
		u[k] = 256.0f * (log2_(f / CUT_K) - 4.0f);  /* -3 dB cutoff, 1/256 octave above 16 Hz */
		cal.cut_c[k] = c;
		cal.cut_u[k] = (int16_t)(u[k] + 0.5f);
		if (v) printf("cal cut: code %d: %d Hz\n", c, (int)f);
	}
	/* the ceiling: a segment rising less than 40 % of the median segment ends the law */
	float d[CAL_CUT_N - 1], m[CAL_CUT_N - 1];
	for (int k = 0; k < CAL_CUT_N - 1; k++)
		d[k] = m[k] = u[k + 1] - u[k];
	for (int i = 0; i < CAL_CUT_N - 1; i++)         /* sort a copy for the median */
		for (int j = i + 1; j < CAL_CUT_N - 1; j++)
			if (m[j] < m[i]) { float t = m[i]; m[i] = m[j]; m[j] = t; }
	float med = m[(CAL_CUT_N - 1) / 2];
	int n = 1;
	while (n < CAL_CUT_N && d[n - 1] > 0.4f * med)
		n++;
	if (n < 3 || med <= 0) {
		if (v) printf("cal cut: no usable law (%d knots)\n", n);
		return 0;
	}
	cal.cut_n = n;
	cal.cut_top = (uint16_t)(top > 65535 ? 65535 : top);
	/* check: CV_CUT 2200, measured against the interpolation between 2000 and 2400 */
	hw_cv_set(CV_CUT, 2200);
	Delay_Ms(80);
	float f = freq_sure(), uc = 256.0f * (log2_(f / CUT_K) - 4.0f), ui = (u[3] + u[4]) / 2;
	cal.cut_chk = (int16_t)((uc - ui) * 1200.0f / 256.0f * 10.0f);
	if (v)
		printf("cal cut: %d knots in force (ceiling at %d Hz); check at 2200: %d tenths cent\n", n, cal.cut_top,
		       cal.cut_chk);
	return 1;
}

int cal_cut_units(int hz)                           /* a -3 dB cutoff in Hz -> 1/256 octave above 16 Hz */
{
	return (int)(256.0f * log2_(hz / 16.0f) + 0.5f);
}

/* ------------------------------------------------------------------ 3. resonance threshold */
static int oscillates(int res)
{
	hw_cv_set(CV_RES, 0);                           /* from silence */
	Delay_Ms(40);
	hw_cv_set(CV_RES, res);
	Delay_Ms(150);
	return cal_rms() > RES_ON_MV;
}

static int res_bisect(int cut_code, int lo, int hi)  /* -1: the window does not hold the threshold */
{
	cvs(cut_code, 0, VCA_OPEN);
	Delay_Ms(100);
	if (lo < 0) lo = 0;
	if (hi > 4095) hi = 4095;
	if (!oscillates(hi) || oscillates(lo))
		return -1;
	while (hi - lo > 8) {
		int m = (lo + hi) / 2;
		if (oscillates(m)) hi = m; else lo = m;
	}
	hw_cv_set(CV_RES, 0);
	return (lo + hi) / 2;
}

int cal_res_threshold(uint16_t cut_code)
{
	return res_bisect(cut_code, 1000, 4095);
}

static int cal_res(void)
{
	int t = res_bisect(2000, 1000, 4095), tl = -1, th = -1;
	if (t >= 0) {
		tl = res_bisect(RES_CUT_LO, t - 640, t + 640);
		if (tl < 0) tl = res_bisect(RES_CUT_LO, 1000, 4095);
		th = res_bisect(RES_CUT_HI, t - 640, t + 640);
		if (th < 0) th = res_bisect(RES_CUT_HI, 1000, 4095);
	}
	if (t < 0 || tl < 0 || th < 0) {
		if (v) printf("cal res: no threshold found (%d / %d / %d)\n", tl, t, th);
		return 0;
	}
	cal.res_thr = t;
	cal.res_lo = tl;
	cal.res_hi = th;
	if (v)
		printf("cal res: self-oscillation from CV_RES %d / %d / %d at CV_CUT %d / 2000 / %d\n", tl, t, th, RES_CUT_LO,
		       RES_CUT_HI);
	return 1;
}

/* ------------------------------------------------------------------ 4. pan centre */
static int cal_pan(void)
{
	cvs(2000, 4095, VCA_OPEN);                      /* self-oscillation at about 1.6 kHz */
	int off = synth_pan_cal();
	Delay_Ms(300);
	for (int pass = 0; pass < 3; pass++) {
		synth_pan(0);
		Delay_Ms(40);
		float h1 = cal_rms();
		synth_pan(PAN_N / 2);
		Delay_Ms(40);
		float c = cal_rms();
		synth_pan(0);
		Delay_Ms(40);
		float h2 = cal_rms();
		if (h1 < 50 || h2 < 50 || c < 0) {
			if (v) printf("cal pan: no signal\n");
			return 0;
		}
		float h = (h1 + h2) / 2, r = 1 - c / h;     /* R share at the centre */
		int d = (int)(PAN_CAL_K * (r - 0.5f) + (r > 0.5f ? 0.5f : -0.5f));
		off -= d;
		synth_pan_cal_set(off);
		off = synth_pan_cal();
		if (v) printf("cal pan %d: R share 0.%03d, correction %c%d -> offset %d\n", pass, (int)(r * 1000),
		              d > 0 ? '-' : '+', d > 0 ? d : -d, off);
		if (d >= -2 && d <= 2) {
			cal.pan = off;
			return 1;
		}
	}
	cal.pan = off;
	return 1;                                       /* not converged to 2 units, but improved */
}

/* ------------------------------------------------------------------ run, store */
int cal_run(uint8_t what, int verbose)
{
	v = verbose;
	cal_busy = 1;
	uint8_t man = synth_manual;
	int pan = synth_pan_index();
	uint16_t cut = hw_cv_get(CV_CUT), res = hw_cv_get(CV_RES), vca = hw_cv_get(CV_VCA);
	synth_manual = 1;                               /* the engine pauses: no note, no DAC start */
	hw_dac_stop();                                  /* the capture needs the DAC's RAM */
	synth_pan(0);                                   /* L carries the whole VCA output */
	uint32_t t0 = SysTick->CNT;
	int ok = 0;
	if ((what & CAL_TRIM) && cal_trim()) ok |= CAL_TRIM;
	if ((what & CAL_CUT) && cal_cut()) ok |= CAL_CUT;
	if ((what & CAL_RES) && cal_res()) ok |= CAL_RES;
	if ((what & CAL_PAN) && cal_pan()) ok |= CAL_PAN;
	cal.valid = (cal.valid & ~what) | ok;
	cal.ms = (SysTick->CNT - t0) / (F_CPU / 1000);
	cal.runs++;
	cal_apply();
	synth_pan(pan);
	cvs(cut, res, vca);
	synth_manual = man;                             /* the engine restarts the DAC at the next tick */
	cal_busy = 0;
	if (v) printf("cal: done %x of %x in %d ms\n", ok, what, cal.ms);
	return ok;
}

extern uint8_t _data_lma[], _edata[], _data_vma[];

static int flash_page(const uint32_t *src, int words)   /* erase the page and program words (the rest 0xFF) */
{
	uint32_t end = (uint32_t)_data_lma + ((uint32_t)_edata - (uint32_t)_data_vma);
	if ((end & 0x00FFFFFF) > (CAL_ADDR & 0x00FFFFFF))
		return -1;                                  /* the program image reaches the page */
	FLASH->KEYR = FLASH_KEY1;
	FLASH->KEYR = FLASH_KEY2;
	FLASH->MODEKEYR = FLASH_KEY1;
	FLASH->MODEKEYR = FLASH_KEY2;
	if (FLASH->CTLR & (CR_LOCK_Set | 0x8000))
		return -2;
	FLASH->CTLR = CR_PAGE_ER;                       /* fast page erase (256 bytes) */
	FLASH->ADDR = CAL_ADDR;
	FLASH->CTLR = CR_PAGE_ER | CR_STRT_Set;
	while (FLASH->STATR & FLASH_STATR_BSY)
		;
	FLASH->CTLR = CR_PAGE_PG;                       /* fast page programming */
	FLASH->CTLR = CR_PAGE_PG | FLASH_CTLR_BUF_RST;
	while (FLASH->STATR & FLASH_STATR_BSY)
		;
	volatile uint32_t *p = (volatile uint32_t *)CAL_ADDR;
	for (int i = 0; i < 64; i++) {
		p[i] = i < words ? src[i] : 0xFFFFFFFF;
		FLASH->CTLR = CR_PAGE_PG | FLASH_CTLR_BUF_LOAD;
		while (FLASH->STATR & FLASH_STATR_BSY)
			;
	}
	FLASH->ADDR = CAL_ADDR;
	FLASH->CTLR = CR_PAGE_PG | CR_STRT_Set;
	while (FLASH->STATR & FLASH_STATR_BSY)
		;
	FLASH->CTLR = CR_LOCK_Set | 0x8000;             /* LOCK, FLOCK */
	for (int i = 0; i < words; i++)
		if (((const uint32_t *)CAL_ADDR)[i] != src[i])
			return -3;
	return 0;
}

int cal_save(void)
{
	cal.magic = CAL_MAGIC;
	cal.version = CAL_VERSION;
	cal.sum = checksum(&cal);
	return flash_page((const uint32_t *)&cal, sizeof cal / 4);
}

void cal_clear(void)
{
	static const uint32_t none[1] = { 0xFFFFFFFF };
	flash_page(none, 1);
	memset(&cal, 0, sizeof cal);
	cal_apply();
}

#endif /* HAS_CAL_RUN */

void cal_print(void)
{
	printf("cal valid %x (1 trim, 2 cut, 4 res, 8 pan), runs %d, last %d ms\n", cal.valid, cal.runs, cal.ms);
	printf("cal trim %d (residual %d tenths mV), pan offset %d, res threshold %d / %d / %d\n", cal.trim, cal.trim_res,
	       cal.pan, cal.res_lo, cal.res_thr, cal.res_hi);
	printf("cal cut: %d knots, ceiling %d Hz, check %d tenths cent; (code, units):", cal.cut_n, cal.cut_top,
	       cal.cut_chk);
	for (int k = 0; k < CAL_CUT_N; k++)
		printf(" %d %d", cal.cut_c[k], cal.cut_u[k]);
	printf("\n");
}
#endif
