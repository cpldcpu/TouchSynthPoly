/* [2026-11-28] Voice card: open / short test of the CH32V006's pins (console `pins`; docs/card_bringup.md).
 *
 * For a hand-soldered TSSOP-20 a pin may be open (not soldered) or bridged to a neighbour. Each test pin is checked
 * against its own load (hw/voice.py):
 *   rise   driven low, then released with the internal pull-up (about 35 k): the time until it reads high.
 *          An RC load (1 k + 100 nF CV filters, 10 k + 1 uF trim, 11 k + 330 pF DAC filter) takes tens of us to tens
 *          of ms, a bare (open) pin less than a microsecond, an LED clamps it below the threshold (no rise).
 *   bus    TX_OUT (PD5): the backplane's 1 k pull-up beats the internal pull-down.
 *   adc    PC4 (the loopback, ADC A2): its voltage with the internal pull-up and pull-down; the 6 k divider from VCAOUT
 *          moves it by about 600 counts, an open pin by about 4000.
 *   short  every drivable pin driven 0 and 1 in turn (8 times), every other pin read; a pin that follows it is
 *          bridged to it (neighbours on the package: 1-2 ... 9-10, 11-12 ... 19-20).
 * Not touched: PD1 (SWIO: the console runs over it), PD7 (NRST). SYNC (PD4) and RX (PD6) are driven by the
 * backplane, PC5 (pan, 27 k to a 2.4 V node) has no clean digital test: read only. The engine keeps running; the pins'
 * modes and output levels are saved and restored, the CV filters settle again within about 0.1 s (the trim within
 * 0.5 s).
 */
#include "ch32fun.h"
#include <stdio.h>
#include <string.h>
#include "board.h"
#include "hw.h"

#if BOARD_CARD

enum { K_OPEN, K_RC, K_DC, K_LED, K_ADC, K_BUS, K_RO };   /* the expected load; K_DC: a DC path to GND keeps the
                                                          pull-up below the threshold (no rise = connected) */
typedef struct { const char *name; uint8_t port, pin, tsop, kind; uint32_t lo_us, hi_us; } tpin_t;
/* port: 0 A, 2 C, 3 D; lo_us / hi_us: the expected rise time window (K_RC) */
static const tpin_t tp[] = {
	{ "SYNC_IN",   3, 4,  1, K_RO,   0, 0 },
	{ "TX_OUT",    3, 5,  2, K_BUS,  0, 0 },            /* 100 R to RETURN, 1 k pull-up on the backplane */
	{ "RX_IN",     3, 6,  3, K_RO,   0, 0 },
	{ "CLK_SEL",   0, 1,  5, K_OPEN, 0, 0 },            /* option, not fitted */
	{ "ST_VB0",    0, 2,  6, K_OPEN, 0, 0 },
	{ "LED_PLAY",  3, 0,  8, K_RO,   0, 0 },            /* the LED does not hold the pin below the V006's threshold:
	                                                       a connected LED looks open (both cards, 2026-11-28); check
	                                                       it by eye (console leds) */
	{ "PWM_RES",   2, 0, 10, K_DC,   0, 0 },            /* 1 k, 4.7 k, 4.7 k, 12 k to GND: about 1.3 V */
	{ "PWM_LO",    2, 1, 11, K_OPEN, 0, 0 },
	{ "PWM_DAC",   2, 2, 12, K_RO,   0, 0 },            /* 11 k into the Sallen-Key (330 p): rises within the
	                                                       measurement floor (3 us) like an open pin; checked by the DAC
	                                                       path test */
	{ "LED_STAT",  2, 3, 13, K_RO,   0, 0 },            /* as LED_PLAY */
	{ "ADC_AUDIO", 2, 4, 14, K_ADC,  0, 0 },
	{ "PWM_PAN",   2, 5, 15, K_RO,   0, 0 },
	{ "PWM_TRIM",  2, 6, 16, K_RC,   3000, 300000 },    /* 10 k + 1 u, then 10 k + 1 u */
	{ "PWM_CUT",   2, 7, 17, K_RC,   300, 20000 },
	{ "ST_RAIL",   3, 2, 19, K_OPEN, 0, 0 },
	{ "PWM_VCA",   3, 3, 20, K_DC,   0, 0 },            /* 1 k, 4.7 k, 4.7 k, 3 k to GND: about 0.9 V */
};
#define NTP (sizeof(tp) / sizeof(tp[0]))

static GPIO_TypeDef *gp(int port) { return port == 0 ? GPIOA : port == 2 ? GPIOC : GPIOD; }
static void mode(const tpin_t *p, uint32_t m)
{
	GPIO_TypeDef *g = gp(p->port);
	g->CFGLR = (g->CFGLR & ~(0xfu << (4 * p->pin))) | (m << (4 * p->pin));
}
static void out(const tpin_t *p, int v) { gp(p->port)->BSHR = v ? 1u << p->pin : 1u << (p->pin + 16); }
static int in(const tpin_t *p) { return (gp(p->port)->INDR >> p->pin) & 1; }
#define M_FLT 0x4u
#define M_PUD 0x8u                                     /* pull-up with ODR 1, pull-down with ODR 0 */
#define M_PP  0x1u                                     /* push-pull 10 MHz */
#define US    (F_CPU / 1000000)
#define NEVER 0xFFFFFFFFu

/* rise time with the internal pull-up after holding the pin low for hold_ms; NEVER: not high within timeout_us */
static uint32_t rise(const tpin_t *p, uint32_t hold_ms, uint32_t timeout_us)
{
	out(p, 0);
	mode(p, M_PP);
	Delay_Ms(hold_ms);
	out(p, 1);
	__disable_irq();                                    /* short rise times: no interrupt in between */
	uint32_t t0 = SysTick->CNT;
	mode(p, M_PUD);
	while (!in(p)) {
		if (SysTick->CNT - t0 > 2000 * US) {            /* longer than 2 ms: with interrupts again */
			__enable_irq();
			while (!in(p))
				if (SysTick->CNT - t0 > timeout_us * US) return NEVER;
			return (SysTick->CNT - t0) / US;
		}
	}
	uint32_t dt = SysTick->CNT - t0;
	__enable_irq();
	return (dt + US / 2) / US;
}

static uint16_t adc_mean(int ch)
{
	uint16_t b[16];
	hw_capture_ch(ch, b, 16, 20);
	uint32_t s = 0;
	for (int i = 0; i < 16; i++) s += b[i];
	return s / 16;
}

void pintest_run(void)
{
	uint32_t cfg[4] = { GPIOA->CFGLR, 0, GPIOC->CFGLR, GPIOD->CFGLR };
	uint32_t odr[4] = { GPIOA->OUTDR, 0, GPIOC->OUTDR, GPIOD->OUTDR };
	int fails = 0;
	printf("pin  port net        test   result\n");
	for (unsigned i = 0; i < NTP; i++) {
		const tpin_t *p = &tp[i];
		printf("%s%d   P%c%d  %s", p->tsop < 10 ? " " : "", p->tsop, "A?CD"[p->port], p->pin, p->name);
		for (int k = strlen(p->name); k < 11; k++) printf(" ");     /* (no field widths in ch32fun's printf) */
		if (p->kind == K_RO) {
			mode(p, M_FLT);
			Delay_Us(50);
			printf("read   %d (not tested: %s)\n", in(p), p->port == 3 && (p->pin == 4 || p->pin == 6) ?
			       "driven by the backplane" : p->port == 2 && p->pin == 5 ? "pan test" :
			       p->port == 2 && p->pin == 2 ? "DAC path test" : "check the LED by eye");
			continue;
		}
		if (p->kind == K_BUS) {
			out(p, 0);
			mode(p, M_PUD);
			Delay_Us(200);
			int ok = in(p);
			printf("bus    pull-down reads %d -> %s\n", ok, ok ? "connected (backplane pull-up)" : "OPEN (or no backplane)");
			fails += !ok;
			continue;
		}
		if (p->kind == K_ADC) {
			out(p, 1); mode(p, M_PUD); Delay_Ms(2);
			uint16_t up = adc_mean(ADC_CH_AUDIO);
			out(p, 0); mode(p, M_PUD); Delay_Ms(2);
			uint16_t dn = adc_mean(ADC_CH_AUDIO);
			mode(p, 0x0);                               /* analog input again */
			Delay_Ms(2);
			uint16_t an = adc_mean(ADC_CH_AUDIO);
			int d = (int)up - (int)dn;                  /* 12-bit counts: the 6 k divider about 600, open about 4000 */
			int ok = d > 150 && d < 2000 && an > 400 && an < 3700;
			printf("adc    analog %u, pull-up %u, pull-down %u: difference %d -> %s\n", an, up, dn, d,
			       ok ? "connected" : d >= 2000 ? "OPEN" : "FAIL");
			fails += !ok;
			continue;
		}
		uint32_t hold = p->hi_us > 50000 ? 200 : 20;
		uint32_t t = rise(p, hold, p->kind == K_RC ? p->hi_us * 3 : 20000);
		const char *v;
		int ok;
		if (p->kind == K_OPEN) {
			ok = t < 5;
			v = ok ? "open (as fitted)" : "LOADED (expected open)";
		} else if (p->kind == K_DC) {
			ok = t == NEVER;
			v = ok ? "held low (DC load to GND)" : t < 5 ? "OPEN" : "rises (load missing?)";
		} else if (p->kind == K_LED) {
			ok = t == NEVER;
			v = ok ? "clamped (LED)" : t < 5 ? "OPEN" : "rises (LED missing?)";
		} else {
			ok = t != NEVER && t >= p->lo_us && t <= p->hi_us;
			v = ok ? "RC load" : t == NEVER ? "STUCK LOW" : t < 5 ? "OPEN" : t < p->lo_us ? "TOO FAST" : "TOO SLOW";
		}
		if (t == NEVER) printf("rise   never -> %s\n", v);
		else printf("rise   %lu us -> %s\n", t, v);
		fails += !ok;
	}
	/* shorts: drive one pin 0 / 1 (8 times), the others on their internal pull-up; read-only pins as inputs */
	int shorts = 0;
	for (unsigned i = 0; i < NTP; i++) {
		if (tp[i].kind == K_RO || tp[i].kind == K_ADC) continue;
		for (unsigned j = 0; j < NTP; j++)
			if (j != i && tp[j].kind != K_RO && tp[j].kind != K_ADC) { out(&tp[j], 1); mode(&tp[j], M_PUD); }
		out(&tp[i], 1);
		mode(&tp[i], M_PP);
		for (unsigned j = 0; j < NTP; j++) {
			if (j == i) continue;
			int follow = 0;
			for (int k = 0; k < 8; k++) {
				out(&tp[i], 0); Delay_Us(30); int a = in(&tp[j]);
				out(&tp[i], 1); Delay_Us(30); int b = in(&tp[j]);
				follow += (a == 0 && b == 1);
			}
			if (follow >= 7) {
				printf("SHORT: pin %d %s follows pin %d %s (%d of 8)\n", tp[j].tsop, tp[j].name, tp[i].tsop,
				       tp[i].name, follow);
				shorts++;
			}
		}
		out(&tp[i], 1);
		mode(&tp[i], M_PUD);
	}
	GPIOA->OUTDR = odr[0]; GPIOC->OUTDR = odr[2]; GPIOD->OUTDR = odr[3];
	GPIOA->CFGLR = cfg[0]; GPIOC->CFGLR = cfg[2];
	GPIOD->CFGLR = (cfg[3] & ~(0xfu << 4)) | (GPIOD->CFGLR & (0xfu << 4));   /* PD1 (SWIO) as it is now */
	printf("pins: %d load errors, %d shorts: %s\n", fails, shorts, fails + shorts ? "FAIL" : "PASS");
}

#endif
