/* Backplane bring-up test, CH32V203C8T6 on the TouchSynth Poly backplane rev 0.1 (docs/backplane.md, pin table 3.1).
 *
 * Runs from 3.3 V on the SWD header alone (WCH-LinkE), no card in a slot. Console over SWD (minichlink -T, driven by
 * tools/synthtest.py). Boots on the HSI (PLL x 18 = 144 MHz): a dead crystal cannot hang start-up.
 *
 * Commands:
 *   id              chip ID, flash size, clock configuration
 *   clk             start the HSE, measure it against the HSI (MCO on PA8 counted by TIM1), switch the PLL to the
 *                   HSE (x 18 = 144 MHz), measure the HSI against it
 *   mco <0|hse|hsi> clock output on PA8 (SYNC, slot pin 9) for the scope; 0 = off (PA8 floating input)
 *   sync <0|1>      SYNC 1 kHz on PA8 (TIM1 CH1, slot pin 9); clk24 <0|1>: 24 MHz on PB1 (TIM3 CH4, slot pin 15)
 *   tick <s>        one line per second of SysTick time for s seconds (the host timestamps them: absolute clock)
 *   adc             PA0 / PA1 (mix taps), VREFINT (-> VDD), temperature sensor
 *   led <0|1>, blink <n>   activity LED (PB2)
 *   host <0|1>      USB host port power (HOST_EN PB8), prints HOST_FLT_N (PB9)
 *   toggle <net> [ms]  1 kHz square on one net of the pin table (default 3 s): find where a probe sits
 *   bcast [ms]      0x55 at 1 Mbaud on BCAST (USART3 TX, PB10, slot pin 10), default 3 s
 *   pins            pull-up / pull-down levels of all test nets and a pairwise short test (drive one, read the others)
 *   usbc            USB-C D-/D+ coupling against VBUS_DET (diagnostic of the pins result)
 *   fid             SPI flash: JEDEC ID, status registers, unique ID, SFDP signature
 *   fread <a> [n]   hex dump of the flash
 *   fscan           read the whole flash, count bytes != 0xFF
 *   ftest [1]       erase / program / verify the top 4 KB sector (only if blank, or with 1), erase it again
 *   sr <hex> [oe]   shift a byte into the 74HC595 and latch it; oe = 1 drives the NRST lines (OE_N low)
 */
#include "ch32fun.h"
#include <stdio.h>
#include <string.h>

#define CNT32() (*(volatile uint32_t *)&SysTick->CNT)
#define HCLK    144000000u
#define US(x)   ((x) * (HCLK / 1000000u))

/* GPIO modes (CFGLR / CFGHR nibbles) */
#define M_FLT 0x4   /* input, floating */
#define M_PUD 0x8   /* input, pull-up (ODR 1) or pull-down (ODR 0) */
#define M_PP  0x3   /* output push-pull 50 MHz */
#define M_PP2 0x2   /* output push-pull 2 MHz (PC13 / PC14) */
#define M_AF  0xB   /* alternate function push-pull 50 MHz */

static void pin_mode(int p, int m) { funPinMode(p, m); }
static void pin_set(int p, int v) { GpioOf(p)->BSHR = v ? 1u << (p & 15) : 1u << ((p & 15) + 16); }
static int pin_get(int p) { return (GpioOf(p)->INDR >> (p & 15)) & 1; }
static void pin_pull(int p, int up) { pin_set(p, up); pin_mode(p, M_PUD); }
static void wait_us(uint32_t us) { uint32_t t0 = CNT32(); while (CNT32() - t0 < US(us)); }

/* ---- console ---------------------------------------------------------------------------------------------------- */

static char line[48];
static volatile uint8_t line_len, line_ready;

void handle_debug_input(int numbytes, uint8_t *data)
{
	for (int i = 0; i < numbytes; i++) {
		char c = data[i];
		if (line_ready)
			return;
		if (c == '\n' || c == '\r') {
			if (line_len) { line[line_len] = 0; line_ready = 1; }
		} else if (line_len < sizeof(line) - 1) {
			line[line_len++] = c;
		}
	}
}

static int parse_int(const char **s, int def)
{
	while (**s == ' ') (*s)++;
	if (!**s) return def;
	int neg = 0, v = 0, base = 10;
	if (**s == '-') { neg = 1; (*s)++; }
	if ((*s)[0] == '0' && (*s)[1] == 'x') { base = 16; *s += 2; }
	for (;;) {
		char c = **s;
		int d = c >= '0' && c <= '9' ? c - '0' : c >= 'a' && c <= 'f' ? c - 'a' + 10 : c >= 'A' && c <= 'F' ? c - 'A' + 10 : 99;
		if (d >= base) break;
		v = v * base + d;
		(*s)++;
	}
	return neg ? -v : v;
}

/* ---- clocks ----------------------------------------------------------------------------------------------------- */

static const char *src_name(void)
{
	static const char *n[] = { "HSI", "HSE", "PLL", "?" };
	return n[(RCC->CFGR0 >> 2) & 3];
}

static void mco(uint32_t sel)
{
	RCC->CFGR0 = (RCC->CFGR0 & ~RCC_CFGR0_MCO) | sel;
	if (sel) pin_mode(PA8, M_AF);
	else pin_mode(PA8, M_FLT);
}

/* MCO edges on PA8 counted by TIM1 (external clock mode 1 on TI1FP1) in n windows of 5 ms SysTick time. */
#define WIN_US 5000
static uint32_t count_pa8(int n)
{
	TIM1->CTLR1 = 0;
	TIM1->SMCFGR = 0;
	TIM1->CCER = 0;
	TIM1->CHCTLR1 = 1;                         /* CC1S = 01: IC1 on TI1, no filter */
	TIM1->SMCFGR = (5 << 4) | 7;               /* TS = TI1FP1, SMS = external clock mode 1 */
	TIM1->PSC = 0;
	TIM1->ATRLR = 0xFFFF;
	TIM1->SWEVGR = 1;
	uint32_t tot = 0;
	for (int i = 0; i < n; i++) {
		TIM1->CNT = 0;
		uint32_t t0 = CNT32();
		TIM1->CTLR1 = 1;
		while (CNT32() - t0 < US(WIN_US));
		TIM1->CTLR1 = 0;
		tot += TIM1->CNT;
	}
	return tot;
}

/* frequency of the MCO in Hz of the current SysTick time base, from 40 windows (0.2 s) */
static uint32_t measure_mco(uint32_t sel)
{
	mco(sel);
	wait_us(1000);
	uint32_t c = count_pa8(40);
	mco(0);
	return c * (1000000u / (40u * WIN_US));
}

static int ppm(uint32_t f, uint32_t nom) { return (int)(((int64_t)f - nom) * 1000000 / nom); }

static int wait_flag(volatile uint32_t *r, uint32_t mask, uint32_t val, uint32_t us)
{
	uint32_t t0 = CNT32();
	while ((*r & mask) != val)
		if (CNT32() - t0 > US(us)) return -1;
	return (CNT32() - t0) / (HCLK / 1000000u);
}

static void cmd_clk(void)
{
	printf("sysclk %s, CFGR0 %08lx, CTLR %08lx\n", src_name(), RCC->CFGR0, RCC->CTLR);
	if (((RCC->CFGR0 >> 2) & 3) == 2 && (RCC->CFGR0 & RCC_PLLSRC)) {
		printf("already on the HSE PLL: HSI %lu Hz in the HSE time base\n", measure_mco(RCC_CFGR0_MCO_HSI));
		return;
	}
	RCC->CTLR |= RCC_HSEON;
	int t = wait_flag(&RCC->CTLR, RCC_HSERDY, RCC_HSERDY, 100000);
	if (t < 0) {
		RCC->CTLR &= ~RCC_HSEON;
		printf("HSE FAIL: no HSERDY within 100 ms\n");
		return;
	}
	printf("HSE ready after %d us\n", t);
	uint32_t fh = measure_mco(RCC_CFGR0_MCO_HSE);
	printf("HSE %lu Hz in the HSI time base (%d ppm of 8 MHz; HSI factory trim +-1 %%)\n", fh, ppm(fh, 8000000));

	/* PLL source HSI -> HSE, multiplier unchanged (x 18) */
	RCC->CFGR0 &= ~3u;                                          /* SW = HSI */
	if (wait_flag(&RCC->CFGR0, RCC_SWS, RCC_SWS_HSI, 10000) < 0) { printf("FAIL: SW HSI\n"); return; }
	RCC->CTLR &= ~RCC_PLLON;
	if (wait_flag(&RCC->CTLR, RCC_PLLRDY, 0, 10000) < 0) { printf("FAIL: PLL off\n"); return; }
	RCC->CFGR0 = (RCC->CFGR0 & ~(RCC_PLLSRC | RCC_PLLXTPRE)) | RCC_PLLSRC_HSE;
	RCC->CTLR |= RCC_PLLON;
	int tp = wait_flag(&RCC->CTLR, RCC_PLLRDY, RCC_PLLRDY, 10000);
	if (tp < 0) { printf("FAIL: PLL on HSE does not lock\n"); return; }
	RCC->CFGR0 |= 2;                                            /* SW = PLL */
	if (wait_flag(&RCC->CFGR0, RCC_SWS, RCC_SWS_PLL, 10000) < 0) { printf("FAIL: SW PLL\n"); return; }
	printf("PLL locked on the HSE after %d us; sysclk %s, CFGR0 %08lx\n", tp, src_name(), RCC->CFGR0);
	uint32_t fi = measure_mco(RCC_CFGR0_MCO_HSI);
	printf("HSI %lu Hz in the HSE time base (%d ppm of 8 MHz)\n", fi, ppm(fi, 8000000));
	printf("product check: HSE(HSI) x HSI(HSE) / 64e12 - 1 = %d ppm (0 = consistent)\n",
		(int)(((int64_t)fh * fi / 1000000 - 64000000) / 64));
}

static void cmd_tick(int s)
{
	uint32_t t0 = CNT32();
	printf("tick 0\n");
	for (int k = 1; k <= s; k++) {
		while (CNT32() - t0 < (uint32_t)k * HCLK);
		printf("tick %d\n", k);
	}
}

/* SYNC: TIM1 CH1 on PA8, 1 kHz, 50 % (slot pin 9); CLK: TIM3 CH4 on PB1, 144 MHz / 6 = 24 MHz (slot pin 15) */
static void cmd_sync(int on)
{
	mco(0);
	TIM1->CTLR1 = 0;
	if (!on) { pin_mode(PA8, M_FLT); return; }
	TIM1->SMCFGR = 0;
	TIM1->PSC = 143;                                            /* 1 MHz */
	TIM1->ATRLR = 999;
	TIM1->CCER = 0;
	TIM1->CHCTLR1 = 0x0068;                                     /* OC1: PWM 1, preload; first: after clk, CH1 is still
	                                                               an input capture, and CH1CVR is read-only */
	TIM1->CH1CVR = 500;
	TIM1->CCER = 1;
	TIM1->BDTR = 0x8000;                                        /* MOE */
	TIM1->SWEVGR = 1;
	TIM1->CTLR1 = 0x81;
	pin_mode(PA8, M_AF);
}

static void cmd_tim1(void)
{
	printf("TIM1 CTLR1 %04x SMCFGR %04x CHCTLR1 %04x CCER %04x PSC %d ATRLR %d CH1CVR %d BDTR %04x CNT %d\n",
		TIM1->CTLR1, TIM1->SMCFGR, TIM1->CHCTLR1, TIM1->CCER, TIM1->PSC, TIM1->ATRLR, TIM1->CH1CVR, TIM1->BDTR,
		TIM1->CNT);
	printf("GPIOA CFGHR %08lx, RCC CFGR0 %08lx APB2PCENR %08lx\n", GPIOA->CFGHR, RCC->CFGR0, RCC->APB2PCENR);
	int hi = 0;
	for (int i = 0; i < 1000; i++) { hi += pin_get(PA8); wait_us(3); }
	printf("PA8 high in %d of 1000 samples over 3 ms\n", hi);
}

/* toggle <net> <ms>: square wave of 1 kHz on one net of the pin-test table for ms milliseconds (find a probe) */
static void cmd_toggle(const char *name, int ms);

/* bcast <ms>: USART3 TX on PB10 (BCAST, slot pin 10) at 1 Mbaud, 0x55 back to back for ms milliseconds */
static void cmd_bcast(int ms)
{
	RCC->APB1PCENR |= 1u << 18;                                 /* USART3EN */
	uint32_t pclk1 = HCLK >> (((RCC->CFGR0 >> 8) & 4) ? (((RCC->CFGR0 >> 8) & 3) + 1) : 0);
	USART3->CTLR1 = 0;
	USART3->BRR = (pclk1 + 500000) / 1000000;
	USART3->CTLR1 = (1 << 13) | (1 << 3);                      /* UE, TE */
	pin_mode(PB10, M_AF);
	uint32_t t0 = CNT32();
	uint32_t n = 0;
	while (CNT32() - t0 < (uint32_t)ms * (HCLK / 1000)) {
		while (!(USART3->STATR & (1 << 7)));
		USART3->DATAR = 0x55;
		n++;
	}
	while (!(USART3->STATR & (1 << 6)));
	pin_mode(PB10, M_FLT);
	USART3->CTLR1 = 0;
	printf("bcast: %lu bytes in %d ms at BRR %lu (PCLK1 %lu Hz)\n", n, ms, USART3->BRR, pclk1);
}

static void cmd_clk24(int on)
{
	RCC->APB1PCENR |= RCC_TIM3EN;
	TIM3->CTLR1 = 0;
	if (!on) { pin_mode(PB1, M_FLT); return; }
	TIM3->PSC = 0;
	TIM3->ATRLR = 5;
	TIM3->CH4CVR = 3;
	TIM3->CHCTLR2 = 0x6800;                                     /* OC4: PWM 1, preload */
	TIM3->CCER = 1 << 12;
	TIM3->SWEVGR = 1;
	TIM3->CTLR1 = 0x81;
	pin_mode(PB1, M_AF);
}

/* ---- ADC -------------------------------------------------------------------------------------------------------- */

static void adc_init(void)
{
	RCC->CFGR0 = (RCC->CFGR0 & ~RCC_ADCPRE) | RCC_ADCPRE_DIV6;  /* PCLK2 72 MHz / 6 = 12 MHz */
	RCC->APB2PCENR |= RCC_ADC1EN;
	ADC1->SAMPTR2 = 0x3FFFFFFF;                                 /* 239.5 cycles on all channels */
	ADC1->SAMPTR1 = 0x00FFFFFF;
	ADC1->CTLR2 = ADC_ADON | ADC_TSVREFE | ADC_EXTTRIG | (7 << 17);
	wait_us(100);
	ADC1->CTLR2 |= ADC_RSTCAL;
	while (ADC1->CTLR2 & ADC_RSTCAL);
	ADC1->CTLR2 |= ADC_CAL;
	while (ADC1->CTLR2 & ADC_CAL);
}

static uint32_t adc_read(int ch, int n)
{
	uint32_t s = 0;
	ADC1->RSQR3 = ch;
	for (int i = 0; i < n; i++) {
		ADC1->CTLR2 |= ADC_SWSTART;
		while (!(ADC1->STATR & ADC_EOC));
		s += ADC1->RDATAR & 0xFFF;
	}
	return (s + n / 2) / n;
}

static void cmd_adc(void)
{
	pin_mode(PA0, 0);
	pin_mode(PA1, 0);
	uint32_t vr = adc_read(17, 64), l = adc_read(0, 64), r = adc_read(1, 64), ts = adc_read(16, 64);
	uint32_t vdd = 1200u * 4095u / vr;
	printf("vrefint %lu -> VDD %lu mV (VREFINT 1.20 V typ.)\n", vr, vdd);
	printf("PA0 ADC_L %lu = %lu mV, PA1 ADC_R %lu = %lu mV, temp sensor %lu = %lu mV\n",
		l, l * vdd / 4095, r, r * vdd / 4095, ts, ts * vdd / 4095);
}

/* ---- pins ------------------------------------------------------------------------------------------------------- */

typedef struct { const char *name; uint8_t pin; char a, b; } tpin_t;   /* a: level with internal pull-up, b: pull-down */
static const tpin_t tp[] = {
	{ "SWIO_1", PA2, '1', '1' }, { "SWIO_2", PA3, '1', '1' }, { "SWIO_3", PA4, '1', '1' }, { "SWIO_4", PA5, '1', '1' },
	{ "SWIO_5", PA6, '1', '1' }, { "SWIO_6", PA7, '1', '1' }, { "SWIO_7", PB12, '1', '1' }, { "SWIO_8", PB13, '1', '1' },
	{ "RETURN", PB11, '1', '1' }, { "FLASH_CS_N", PA15, '1', '1' }, { "SR_OE_N", PC14, '1', '1' },
	{ "HOST_FLT_N", PB9, '1', '1' },
	{ "LED_ACT", PB2, '0', '0' }, { "HOST_EN", PB8, 'x', '0' }, { "VBUS_DET", PB15, 'x', '0' },
	{ "SYNC", PA8, '1', '0' }, { "BCAST", PB10, '1', '0' }, { "CLK", PB1, '1', '0' },
	{ "PB0", PB0, '1', '0' }, { "PB14", PB14, '1', '0' }, { "PC15", PC15, '1', '0' },
	{ "UART_TX", PA9, '1', '0' }, { "UART_RX", PA10, '1', '0' },
	{ "SPI_SCK", PB3, '1', '0' }, { "SPI_MOSI", PB5, '1', '0' }, { "SPI_MISO", PB4, '1', '0' },
	{ "SR_LATCH", PC13, '1', '0' },
	{ "USBD_DM", PA11, '1', '0' }, { "USBD_DP", PA12, '1', '0' }, { "USBH_DM", PB6, '1', '0' }, { "USBH_DP", PB7, '1', '0' },
};
#define NTP (sizeof(tp) / sizeof(tp[0]))

static int pins_phase(int up, uint8_t *base)
{
	int bad = 0;
	for (unsigned i = 0; i < NTP; i++) pin_pull(tp[i].pin, up);
	wait_us(5000);
	for (unsigned i = 0; i < NTP; i++) base[i] = pin_get(tp[i].pin);
	for (unsigned i = 0; i < NTP; i++) {
		int slow = tp[i].pin >= PC13;                           /* PC13-PC15: 2 MHz, no sourcing */
		pin_set(tp[i].pin, !up);
		pin_mode(tp[i].pin, slow ? M_PP2 : M_PP);
		wait_us(200);
		int self = pin_get(tp[i].pin);
		if (self != !up) { printf("  %s: driven %d, reads %d\n", tp[i].name, !up, self); bad++; }
		for (unsigned j = 0; j < NTP; j++) {
			if (j == i) continue;
			int v = pin_get(tp[j].pin);
			if (v != base[j]) { printf("  drive %s %d -> %s %d (short?)\n", tp[i].name, !up, tp[j].name, v); bad++; }
		}
		pin_pull(tp[i].pin, up);
		wait_us(2000);
	}
	return bad;
}

static void cmd_toggle(const char *name, int ms)
{
	while (*name == ' ') name++;
	int n = 0;
	while (name[n] && name[n] != ' ') n++;
	for (unsigned i = 0; i < NTP; i++) {
		if (strlen(tp[i].name) != (size_t)n || strncmp(tp[i].name, name, n)) continue;
		const char *q = name + n;
		if (ms <= 0) ms = parse_int(&q, 3000);
		int pn = tp[i].pin;
		mco(0);
		TIM1->CTLR1 = 0;
		pin_mode(pn, pn >= PC13 ? M_PP2 : M_PP);
		uint32_t t0 = CNT32();
		for (int k = 0; k < 2 * ms; k++) {
			pin_set(pn, k & 1);
			while (CNT32() - t0 < (uint32_t)(k + 1) * US(500));
		}
		pin_mode(pn, M_FLT);
		printf("toggled %s (P%c%d) for %d ms\n", tp[i].name, 'A' + pn / 16, pn % 16, ms);
		return;
	}
	printf("no net %s\n", name);
}

static void cmd_pins(void)
{
	static uint8_t a[NTP], b[NTP];
	SPI1->CTLR1 = 0;
	mco(0);
	printf("drive each net against the internal pull-up / pull-down of all others:\n");
	int bad = pins_phase(1, a);
	bad += pins_phase(0, b);
	int lev = 0;
	printf("net        pin   pu pd  exp\n");
	for (unsigned i = 0; i < NTP; i++) {
		int ok = (tp[i].a == 'x' || tp[i].a - '0' == a[i]) && (tp[i].b == 'x' || tp[i].b - '0' == b[i]);
		if (!ok) lev++;
		/* ch32fun's printf has no field widths */
		printf("%s", tp[i].name);
		for (int k = strlen(tp[i].name); k < 11; k++) printf(" ");
		printf("P%c%d%s  %d  %d   %c%c %s\n", 'A' + tp[i].pin / 16, tp[i].pin % 16, tp[i].pin % 16 < 10 ? " " : "",
			a[i], b[i], tp[i].a, tp[i].b, ok ? "ok" : "FAIL");
	}
	for (unsigned i = 0; i < NTP; i++) pin_mode(tp[i].pin, M_FLT);
	printf("pins: %d level errors, %d drive / coupling errors: %s\n", lev, bad, lev + bad ? "FAIL" : "PASS");
}

/* USB-C D-/D+ coupling: drive one high (low), the other on its internal pull-down (pull-up), with VBUS_DET (PB15,
   22 k to VBUS_C, the SRV05-4 rail) as input / driven low / driven high, and settle times 0.2 / 5 ms. */
static void cmd_usbc(void)
{
	static const uint8_t pr[2][2] = { { PA11, PA12 }, { PA12, PA11 } };
	static const char *vb[] = { "PB15 pd", "PB15 low", "PB15 high" };
	for (int d = 0; d < 2; d++)
		for (int lvl = 1; lvl >= 0; lvl--)
			for (int v = 0; v < 3; v++) {
				int drv = pr[d][0], rd = pr[d][1];
				if (v == 0) pin_pull(PB15, 0);
				else { pin_set(PB15, v == 2); pin_mode(PB15, M_PP); }
				pin_pull(rd, !lvl);
				pin_pull(drv, !lvl);
				wait_us(5000);
				int r0 = pin_get(rd);
				pin_set(drv, lvl);
				pin_mode(drv, M_PP);
				wait_us(200);
				int r1 = pin_get(rd);
				wait_us(5000);
				int r2 = pin_get(rd);
				printf("drive %s %d, %s: %s %d -> %d (0.2 ms) %d (5 ms)\n", drv == PA11 ? "D-" : "D+", lvl, vb[v],
					rd == PA11 ? "D-" : "D+", r0, r1, r2);
				pin_mode(drv, M_FLT);
				pin_mode(rd, M_FLT);
			}
	pin_mode(PB15, M_FLT);
}

/* ---- SPI flash -------------------------------------------------------------------------------------------------- */

static void spi_init(int br)                                    /* SCK = PCLK2 72 MHz / 2^(br + 1) */
{
	AFIO->PCFR1 |= AFIO_PCFR1_SPI1_REMAP;
	pin_set(PA15, 1);
	pin_mode(PA15, M_PP);                                       /* flash CS_N */
	pin_set(PC13, 0);
	pin_mode(PC13, M_PP2);                                      /* 595 latch low */
	pin_pull(PC14, 1);                                          /* 595 OE_N: external 10 k, outputs off */
	pin_mode(PB3, M_AF);
	pin_mode(PB5, M_AF);
	pin_pull(PB4, 1);
	SPI1->CTLR1 = 0;
	SPI1->CTLR1 = (br << 3) | (1 << 2) | (1 << 9) | (1 << 8) | (1 << 6);   /* mode 0, master, SSM, SSI, SPE */
}

static uint8_t spx(uint8_t b)
{
	while (!(SPI1->STATR & 2));
	SPI1->DATAR = b;
	while (!(SPI1->STATR & 1));
	return SPI1->DATAR;
}

static void cs(int v)
{
	if (v) while (SPI1->STATR & 0x80);
	pin_set(PA15, v);
}

static void f_addr(uint8_t cmd, uint32_t a)
{
	cs(0);
	spx(cmd);
	spx(a >> 16);
	spx(a >> 8);
	spx(a);
}

static void f_read(uint32_t a, uint8_t *buf, int n)
{
	f_addr(0x03, a);
	for (int i = 0; i < n; i++) buf[i] = spx(0);
	cs(1);
}

static uint8_t f_sr(uint8_t cmd)
{
	cs(0);
	spx(cmd);
	uint8_t v = spx(0);
	cs(1);
	return v;
}

static int f_wait(uint32_t timeout_us)                       /* WIP poll: elapsed us or -1 */
{
	uint32_t t0 = CNT32();
	while (f_sr(0x05) & 1)
		if (CNT32() - t0 > US(timeout_us)) return -1;
	return (CNT32() - t0) / (HCLK / 1000000u);
}

static void f_wren(void) { cs(0); spx(0x06); cs(1); }

static int f_jedec(uint8_t *id)
{
	cs(0);
	spx(0x9F);
	for (int i = 0; i < 3; i++) id[i] = spx(0);
	cs(1);
	return id[2] >= 16 && id[2] <= 25 && id[0] != 0xFF && id[0] != 0;
}

static void cmd_fid(void)
{
	uint8_t id[3], u[8], s[8];
	spi_init(2);
	int ok = f_jedec(id);
	printf("JEDEC %02x %02x %02x", id[0], id[1], id[2]);
	if (ok) printf(" -> %lu KB%s\n", (1ul << id[2]) >> 10,
		id[0] == 0xEF ? " (Winbond)" : id[0] == 0x68 ? " (Boya)" : "");
	else { printf(" -> no flash\n"); return; }
	printf("SR1 %02x SR2 %02x SR3 %02x\n", f_sr(0x05), f_sr(0x35), f_sr(0x15));
	f_addr(0x4B, 0); spx(0);
	for (int i = 0; i < 8; i++) u[i] = spx(0);
	cs(1);
	printf("unique ID %02x%02x%02x%02x%02x%02x%02x%02x\n", u[0], u[1], u[2], u[3], u[4], u[5], u[6], u[7]);
	f_addr(0x5A, 0); spx(0);
	for (int i = 0; i < 8; i++) s[i] = spx(0);
	cs(1);
	printf("SFDP %c%c%c%c rev %d.%d, %d parameter headers\n", s[0], s[1], s[2], s[3], s[5], s[4], s[6] + 1);
}

static uint8_t buf[4096];

static void cmd_fread(uint32_t a, int n)
{
	spi_init(2);
	if (n > 256) n = 256;
	f_read(a, buf, n);
	for (int i = 0; i < n; i++)
		printf("%s%02x%s", i % 16 ? "" : "", buf[i], (i % 16 == 15 || i == n - 1) ? "\n" : " ");
}

static void cmd_fscan(void)
{
	uint8_t id[3];
	spi_init(0);                                               /* 36 MHz */
	if (!f_jedec(id)) { printf("no flash\n"); return; }
	uint32_t cap = 1ul << id[2], non = 0, first = 0xFFFFFFFF, t0 = CNT32();
	f_addr(0x03, 0);
	for (uint32_t a = 0; a < cap; a++)
		if (spx(0) != 0xFF) { non++; if (first == 0xFFFFFFFF) first = a; }
	cs(1);
	uint32_t ms = (CNT32() - t0) / (HCLK / 1000);
	printf("fscan %lu bytes in %lu ms: %lu bytes != ff", cap, ms, non);
	if (non) printf(", first at %06lx", first);
	printf("\n");
}

static int count_not(uint8_t *b, int n, uint8_t v) { int c = 0; for (int i = 0; i < n; i++) c += b[i] != v; return c; }
static uint8_t pat(uint32_t i) { return (uint8_t)(i * 7 + (i >> 8) * 13 + 0x5A); }

static void cmd_ftest(int force)
{
	uint8_t id[3];
	spi_init(2);                                               /* 9 MHz */
	if (!f_jedec(id)) { printf("no flash\n"); return; }
	uint32_t a = (1ul << id[2]) - 4096;
	f_read(a, buf, 4096);
	int nb = count_not(buf, 4096, 0xFF);
	printf("sector %06lx: %d bytes != ff before the test\n", a, nb);
	if (nb && !force) { printf("not blank: skipped (ftest 1 erases it anyway)\n"); return; }
	int err = 0;
	f_wren();
	f_addr(0x20, a); cs(1);
	int te = f_wait(1000000);
	f_read(a, buf, 4096);
	int e1 = count_not(buf, 4096, 0xFF);
	printf("erase 4 KB: %d us, %d bytes != ff after\n", te, e1);
	err += te < 0 || e1;
	int tmax = 0, tsum = 0;
	for (int p = 0; p < 16; p++) {
		f_wren();
		f_addr(0x02, a + p * 256);
		for (int i = 0; i < 256; i++) spx(pat(p * 256 + i));
		cs(1);
		int t = f_wait(10000);
		if (t < 0) { err++; t = 10000; }
		tsum += t;
		if (t > tmax) tmax = t;
	}
	printf("program 16 pages: %d us mean, %d us max\n", tsum / 16, tmax);
	for (int br = 2; br >= 0; br -= 2) {
		spi_init(br);
		memset(buf, 0, sizeof(buf));
		f_read(a, buf, 4096);
		int bad = 0;
		for (int i = 0; i < 4096; i++) bad += buf[i] != pat(i);
		printf("verify at %d MHz: %d bytes wrong\n", 72 >> (br + 1), bad);
		err += bad;
	}
	spi_init(2);
	f_wren();
	f_addr(0x20, a); cs(1);
	te = f_wait(1000000);
	f_read(a, buf, 4096);
	int e2 = count_not(buf, 4096, 0xFF);
	printf("erase again: %d us, %d bytes != ff after\n", te, e2);
	err += te < 0 || e2;
	printf("ftest: %s\n", err ? "FAIL" : "PASS");
}

static void cmd_sr(int v, int oe)
{
	spi_init(2);
	spx(v);
	while (SPI1->STATR & 0x80);
	pin_set(PC13, 1);
	wait_us(1);
	pin_set(PC13, 0);
	if (oe) { pin_set(PC14, 0); pin_mode(PC14, M_PP2); }
	else pin_pull(PC14, 1);
	printf("595 <- %02x, outputs %s\n", v, oe ? "on" : "off");
}

/* ---- main ------------------------------------------------------------------------------------------------------- */

static void cmd_id(void)
{
	printf("bp_test 0.1, CH32V203, flash %u KB, UID %08lx %08lx %08lx\n", *(volatile uint16_t *)0x1FFFF7E0,
		*(volatile uint32_t *)0x1FFFF7E8, *(volatile uint32_t *)0x1FFFF7EC, *(volatile uint32_t *)0x1FFFF7F0);
	printf("sysclk %s, CFGR0 %08lx, CTLR %08lx\n", src_name(), RCC->CFGR0, RCC->CTLR);
}

static void run(const char *s)
{
	const char *p = s;
	if (!strncmp(s, "id", 2)) cmd_id();
	else if (!strncmp(s, "clk24", 5)) { p += 5; cmd_clk24(parse_int(&p, 1)); }
	else if (!strncmp(s, "clk", 3)) cmd_clk();
	else if (!strncmp(s, "mco", 3)) {
		p += 3; while (*p == ' ') p++;
		mco(!strncmp(p, "hse", 3) ? RCC_CFGR0_MCO_HSE : !strncmp(p, "hsi", 3) ? RCC_CFGR0_MCO_HSI : 0);
		printf("mco %s\n", p);
	} else if (!strncmp(s, "tick", 4)) { p += 4; cmd_tick(parse_int(&p, 10)); }
	else if (!strncmp(s, "adc", 3)) cmd_adc();
	else if (!strncmp(s, "led", 3)) { p += 3; pin_mode(PB2, M_PP); pin_set(PB2, parse_int(&p, 1)); }
	else if (!strncmp(s, "blink", 5)) {
		p += 5;
		int n = parse_int(&p, 5);
		pin_mode(PB2, M_PP);
		for (int i = 0; i < n; i++) { pin_set(PB2, 1); Delay_Ms(300); pin_set(PB2, 0); Delay_Ms(300); }
	} else if (!strncmp(s, "sync", 4)) { p += 4; cmd_sync(parse_int(&p, 1)); }
	else if (!strncmp(s, "tim1", 4)) cmd_tim1();
	else if (!strncmp(s, "bcast", 5)) { p += 5; cmd_bcast(parse_int(&p, 3000)); }
	else if (!strncmp(s, "toggle", 6)) cmd_toggle(s + 6, 0);
	else if (!strncmp(s, "host", 4)) {
		p += 4;
		int on = parse_int(&p, 1);
		pin_pull(PB9, 1);
		pin_set(PB8, on);
		pin_mode(PB8, M_PP);
		Delay_Ms(20);
		printf("HOST_EN %d, HOST_FLT_N %d\n", on, pin_get(PB9));
	} else if (!strncmp(s, "pins", 4)) cmd_pins();
	else if (!strncmp(s, "usbc", 4)) cmd_usbc();
	else if (!strncmp(s, "fid", 3)) cmd_fid();
	else if (!strncmp(s, "fread", 5)) { p += 5; uint32_t a = parse_int(&p, 0); cmd_fread(a, parse_int(&p, 64)); }
	else if (!strncmp(s, "fscan", 5)) cmd_fscan();
	else if (!strncmp(s, "ftest", 5)) { p += 5; cmd_ftest(parse_int(&p, 0)); }
	else if (!strncmp(s, "sr", 2)) { p += 2; int v = parse_int(&p, 0); cmd_sr(v, parse_int(&p, 0)); }
	else { printf("?\n"); return; }
	printf("ok\n");
}

int main(void)
{
	SystemInit();
	RCC->CFGR0 = (RCC->CFGR0 & ~RCC_PPRE2) | RCC_PPRE2_DIV2;     /* PCLK2 72 MHz: ADC 12 MHz, SPI1 up to 36 MHz */
	RCC->APB2PCENR |= RCC_AFIOEN | RCC_IOPAEN | RCC_IOPBEN | RCC_IOPCEN | RCC_TIM1EN | RCC_SPI1EN;
	adc_init();
	for (;;) {
		poll_input();
		if (line_ready) {
			run(line);
			line_len = 0;
			line_ready = 0;
		}
	}
}
