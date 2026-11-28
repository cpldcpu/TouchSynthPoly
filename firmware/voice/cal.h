/* Voice card loopback calibration (docs/calibration.md): VCA trim, cutoff law, resonance threshold, pan centre.
   The results live in the last flash page (0x0800F700) with a checksum, are loaded at start-up and applied by the
   engine (synth.c) and the hardware layer (hw.c). Card build only. */
#ifndef CAL_H
#define CAL_H
#include <stdint.h>

enum { CAL_TRIM = 1, CAL_CUT = 2, CAL_RES = 4, CAL_PAN = 8, CAL_ALL = 15 };

#define CAL_CUT_N 7              /* cutoff law knots: CV_CUT 800 ... 3200 in steps of 400 */
#define RES_CUT_LO 1200          /* resonance threshold: measured at these CV_CUT codes and 2000 */
#define RES_CUT_HI 2800

typedef struct {
	uint16_t magic;          /* CAL_MAGIC */
	uint8_t version;         /* CAL_VERSION */
	uint8_t valid;           /* CAL_* bits: results that are in force */
	uint8_t trim;            /* VCA trim code (CV channel 0) */
	int8_t trim_res;         /* residual VCA opening step after the trim, 0.1 mV */
	int16_t pan;             /* pan centre offset, duty units (1/4096) */
	uint16_t res_thr;        /* CV_RES code at the self-oscillation threshold at CV_CUT 2000 (patch resonance 200) */
	uint8_t cut_n;           /* cutoff law: knots in force (the rest lie at or above the ceiling) */
	uint8_t pad;
	int16_t cut_chk;         /* cutoff law: check point CV_CUT 2200, measured - interpolated, 0.1 cent */
	uint16_t cut_top;        /* cutoff law: highest self-oscillation frequency measured, Hz (the ceiling) */
	int16_t cut_u[CAL_CUT_N];   /* knot: -3 dB cutoff, 1/256 octave above 16 Hz (self-oscillation / 2.2985) */
	uint16_t cut_c[CAL_CUT_N];  /* knot: CV_CUT code */
	uint16_t res_lo;         /* the threshold at CV_CUT 1200 (RES_CUT_LO) */
	uint16_t res_hi;         /* the threshold at CV_CUT 2800 (RES_CUT_HI); between and beyond: linear in CV_CUT */
	uint16_t spare;
	uint16_t ms;            /* duration of the last run, ms */
	uint16_t runs;           /* runs since the record was written first */
	uint16_t sum;            /* checksum over the bytes before it */
} cal_t;
_Static_assert(sizeof(cal_t) % 4 == 0, "the record is written as 32-bit words");
_Static_assert(sizeof(cal_t) + 7 <= 64, "CAL_DATA (block byte + record) must fit the card's TX buffer");

extern cal_t cal;
extern volatile uint8_t cal_req;                    /* bus CALIBRATE: the routines to run (main loop) */
extern volatile uint8_t cal_busy;

void cal_init(void);                                /* load the record from flash and apply it */
int cal_run(uint8_t what, int verbose);             /* blocking (up to about 4 s): returns the CAL_* bits done */
int cal_save(void);                                 /* write the record to flash: 0 ok */
void cal_clear(void);                               /* erase the record (defaults until the next run) */
void cal_print(void);

/* measurement helpers (console diagnostics, validation) */
float cal_freq(void);                               /* loopback: frequency of the signal at VCAOUT, Hz (0: none) */
float cal_rms(void);                                /* loopback: rms over whole periods, mV at VCAOUT (-1: none) */
int cal_res_threshold(uint16_t cut_code);           /* CV_RES code where self-oscillation starts (-1: none) */
int cal_cut_code(int32_t cut);                      /* CV_CUT code for a cutoff in 1/256 octave above 16 Hz */
int cal_res_code(int cut_code);                     /* the self-oscillation threshold (CV_RES) at a CV_CUT code */
int cal_cut_units(int hz);                          /* a -3 dB cutoff in Hz -> 1/256 octave above 16 Hz */
#endif
