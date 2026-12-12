/* [2026-12-06] Pieces in the backplane's SPI flash (U7, BY25D16 / W25Q128JV on SPI1, CS_N PA15) and a player that
 * plays them without a PC (backplane build, included by bench_ctrl.c; docs/backplane.md 6.5, tools/bp_store.py).
 *
 * Layout: 15 slots of 128 KB at slot x 0x20000 (slot 15, the top 128 KB, is left free: bp_test's ftest uses the top
 * sector). A slot: a 64-byte header, then the records.
 *   header  0 "TSP1"; 4 u32 data length (bytes of records); 8 u32 length_ms; 12 u32 CRC-32 of the records;
 *           16 u8 flags (PF_*); 17 u8 programs[8]; 25 u8 pans[8]; 33 reserved (7); 40 title (24, NUL-padded)
 *   record  delta_ms (LEB128, from the previous record), n u8 (1-255), n bytes of MIDI (whole messages; running
 *           status allowed, as for 'e')
 * Playback does what tools/bp_play.py does from the PC: 'V' 8 parts, per channel k (card k + 1) its program and its
 * pan (CC 10), 0.5 s; with PF_POLY then one poly part over the eight cards (program of channel 1), 0.3 s; then the
 * records at their times from the 1 kHz frame clock, in groups of up to 60 bytes per publish. At the end the pans go
 * back to the centre and the voices to 1 (as bp_play), or with PF_LOOP the piece starts again after 1 s.
 * PF_AUTO: played after power-up, once the enumeration is done (the first such slot).
 * [2026-12-06] The reset button (SW1, the controller's NRST): after a pin reset (not power-up, not a software reset
 * as minichlink's) the controller plays the next valid slot after the one the button started last (slot 0 first);
 * so every press steps to the next piece. Remembered in the backup register DATAR1 (lost on a power cycle).
 *
 * SPI1 is shared with the 74HC595 (NRST), which the frame interrupt writes during an enumeration: while a flash
 * transaction holds CS_N low (spi_owner) such a write is deferred and done when CS_N goes high.
 *
 * Commands (either port):
 *   'F' 0              flash: JEDEC ID and the player as one text line
 *   'F' 1 a32          erase the 4 KB sector at a -> '+'
 *   'F' 4 a32          erase the 64 KB block at a -> '+'
 *   'F' 2 a32 n bytes  program n bytes at a (n 0 = 256; within one 256-byte page) -> '+'
 *   'F' 3 a32 n        read n bytes at a (n 0 = 256) -> the bytes
 *   'F' 5 s            play slot s (0-14); 255: stop -> '+', '-' (no valid piece: magic, length, CRC)
 *   'F' 6              the player as one text line
 */
#define FL_SLOTS 15
#define FL_SLOT  0x20000u
enum { PF_POLY = 1, PF_AUTO = 2, PF_LOOP = 4 };

/* ---- SPI flash */
static uint8_t spi_x(uint8_t v)
{
	while (!(SPI1->STATR & SPI_STATR_TXE)) ;
	SPI1->DATAR = v;
	while (!(SPI1->STATR & SPI_STATR_RXNE)) ;
	return SPI1->DATAR;
}

static void fl_sel(uint8_t cmd)
{
	spi_owner = 1;
	GPIOA->BCR = 1u << 15;
	spi_x(cmd);
}

static void fl_desel(void)
{
	while (SPI1->STATR & SPI_STATR_BSY) ;
	GPIOA->BSHR = 1u << 15;
	__disable_irq();
	spi_owner = 0;
	if (sr_pend) {                                        /* a 595 write from the frame interrupt, deferred */
		sr_pend = 0;
		sr_write(sr_state);
	}
	__enable_irq();
}

static void fl_addr(uint8_t cmd, uint32_t a)
{
	fl_sel(cmd);
	spi_x(a >> 16);
	spi_x(a >> 8);
	spi_x(a);
}

static void fl_read(uint32_t a, uint8_t *b, int n)
{
	fl_addr(0x03, a);
	for (int i = 0; i < n; i++)
		b[i] = spi_x(0xFF);
	fl_desel();
}

static void fl_wait(void)                                 /* until WIP clears (erase up to ~0.4 s, page ~0.6 ms) */
{
	uint8_t s;
	do {
		fl_sel(0x05);
		s = spi_x(0xFF);
		fl_desel();
	} while (s & 1);
}

static void fl_wen(void)
{
	fl_sel(0x06);
	fl_desel();
}

static void fl_erase(uint8_t cmd, uint32_t a)             /* 0x20 4 KB sector, 0xD8 64 KB block */
{
	fl_wen();
	fl_addr(cmd, a);
	fl_desel();
	fl_wait();
}

static void fl_prog(uint32_t a, const uint8_t *b, int n)
{
	fl_wen();
	fl_addr(0x02, a);
	for (int i = 0; i < n; i++)
		spi_x(b[i]);
	fl_desel();
	fl_wait();
}

static uint32_t crc32_upd(uint32_t c, const uint8_t *b, int n)
{
	for (int i = 0; i < n; i++) {
		c ^= b[i];
		for (int k = 0; k < 8; k++)
			c = (c >> 1) ^ (0xEDB88320u & -(c & 1));
	}
	return c;
}

static uint32_t rd32(const uint8_t *p) { return p[0] | p[1] << 8 | p[2] << 16 | (uint32_t)p[3] << 24; }

/* ---- player */
enum { PL_OFF, PL_SETUP, PL_POLY, PL_RUN, PL_GAP };
static struct {
	uint8_t st, slot, flags, auto_done, button;      /* button: started by the reset button */
	uint8_t hdr[64];
	uint32_t base, end, rd;                               /* flash: the records, their end, the next byte to read */
	uint32_t ms, t0, tw, t_next;                          /* ms: a 32-bit frame clock; t_next: the next record */
	uint16_t lastf;
	uint32_t sent, late, late_max, loops;
	uint8_t buf[512];
	uint16_t n, i;                                        /* bytes in buf, the next to parse */
} pl;
static midi_in_t pl_in;

static void pl_midi(const uint8_t *m, int n)              /* MIDI bytes, groups of up to 60 per publish */
{
	for (int i = 0; i < n; i += 60) {
		events_begin();
		midi_events(&pl_in, m + i, n - i > 60 ? 60 : n - i, cfg_l);
		events_end(-1);
	}
}

static int pl_check(int s, uint8_t *h)                    /* a valid piece in slot s: its header in h */
{
	if (s < 0 || s >= FL_SLOTS)
		return 0;
	fl_read(s * FL_SLOT, h, 64);
	uint32_t len = rd32(h + 4);
	if (memcmp(h, "TSP1", 4) || !len || len > FL_SLOT - 64)
		return 0;
	uint32_t c = 0xFFFFFFFFu;
	uint8_t b[256];
	for (uint32_t o = 0; o < len; o += 256) {
		int k = len - o > 256 ? 256 : len - o;
		fl_read(s * FL_SLOT + 64 + o, b, k);
		c = crc32_upd(c, b, k);
	}
	return ~c == rd32(h + 12);
}

static void pl_fill(void)
{
	if (pl.n - pl.i >= 260 || pl.rd >= pl.end)
		return;
	memmove(pl.buf, pl.buf + pl.i, pl.n - pl.i);
	pl.n -= pl.i;
	pl.i = 0;
	uint32_t k = sizeof pl.buf - pl.n;
	if (k > pl.end - pl.rd)
		k = pl.end - pl.rd;
	fl_read(pl.rd, pl.buf + pl.n, k);
	pl.rd += k;
	pl.n += k;
}

static int pl_next_time(void)                             /* the delta of the next record -> t_next; 0 at the end */
{
	pl_fill();
	uint32_t d = 0;
	for (int sh = 0; pl.i < pl.n; sh += 7) {
		uint8_t b = pl.buf[pl.i++];
		d |= (uint32_t)(b & 0x7F) << sh;
		if (!(b & 0x80)) {
			pl.t_next += d;
			return 1;
		}
	}
	return 0;
}

static void pl_start(void)                                /* pl.slot and pl.hdr set */
{
	pl.flags = pl.hdr[16];
	pl.base = pl.slot * FL_SLOT + 64;
	pl.end = pl.base + rd32(pl.hdr + 4);
	pl.rd = pl.base;
	pl.n = pl.i = 0;
	pl.t_next = 0;
	pl.sent = pl.late = pl.late_max = 0;
	memset(&pl_in, 0, sizeof pl_in);
	voices_set(8, V_PARTS);
	uint8_t m[40];
	for (int ch = 0; ch < 8; ch++) {
		m[ch * 5 + 0] = 0xC0 | ch;
		m[ch * 5 + 1] = pl.hdr[17 + ch] & 0x7F;
		m[ch * 5 + 2] = 0xB0 | ch;
		m[ch * 5 + 3] = 10;
		m[ch * 5 + 4] = pl.hdr[25 + ch] & 0x7F;
	}
	pl_midi(m, 40);
	pl.tw = pl.ms + 500;
	pl.st = PL_SETUP;
}

static void pl_finish(void)
{
	voices_set(8, V_PARTS);
	uint8_t m[24];
	for (int ch = 0; ch < 8; ch++) {
		m[ch * 3] = 0xB0 | ch;
		m[ch * 3 + 1] = 10;
		m[ch * 3 + 2] = 64;
	}
	pl_midi(m, 24);
	if (pl.flags & PF_LOOP) {
		pl.loops++;
		pl.tw = pl.ms + 1000;
		pl.st = PL_GAP;
	} else {
		voices_set(8, 0);                                 /* [2026-12-12] back to poly (the boot setup) */
#ifdef USBH
		kb_send = 1;                                      /* the keyboard's sound again before its next note */
#endif
		pl.st = PL_OFF;
	}
}

static void player_poll(void)
{
	uint16_t f = frame;
	pl.ms += (uint16_t)(f - pl.lastf);
	pl.lastf = f;
	if (pl.st == PL_OFF) {
		if (pl.auto_done)
			return;
		if (!((en_state == EN_RUN && pl.ms > 1500) || pl.ms > 12000))
			return;
		pl.auto_done = 1;
		uint8_t h[64];
		if ((rst_flags & RCC_PINRSTF) && !(rst_flags & (RCC_PORRSTF | RCC_SFTRSTF))) {
			/* [2026-12-06] the reset button (SW1 on NRST): the next stored piece after the one the button played
			   last (backup register DATAR1 = that slot + 1; it survives a reset, not a power cycle) */
			RCC->APB1PCENR |= RCC_APB1Periph_PWR | RCC_APB1Periph_BKP;
			PWR->CTLR |= PWR_CTLR_DBP;
			int last = (int)BKP->DATAR1 - 1;
			for (int k = 1; k <= FL_SLOTS; k++) {
				int s = (last + k + FL_SLOTS) % FL_SLOTS;
				if (last < 0)
					s = k - 1;
				if (pl_check(s, pl.hdr)) {
					BKP->DATAR1 = s + 1;
					pl.slot = s;
					pl.loops = 0;
					pl.button = 1;
					pl_start();
					return;
				}
			}
			return;
		}
		for (int s = 0; s < FL_SLOTS; s++) {
			fl_read(s * FL_SLOT, h, 64);
			if (!memcmp(h, "TSP1", 4) && (h[16] & PF_AUTO) && pl_check(s, pl.hdr)) {
				pl.slot = s;
				pl.loops = 0;
				pl_start();
				break;
			}
		}
		return;
	}
	if ((int32_t)(pl.ms - pl.tw) < 0 && pl.st != PL_RUN)
		return;
	switch (pl.st) {
	case PL_SETUP:
		if (pl.flags & PF_POLY) {
			voices_set(8, 0);
			uint8_t m[2] = { 0xC0, pl.hdr[17] & 0x7F };
			pl_midi(m, 2);
			pl.tw = pl.ms + 300;
			pl.st = PL_POLY;
			break;
		}
		/* fall through */
	case PL_POLY:
		pl.t0 = pl.ms;
		pl.st = PL_RUN;
		if (!pl_next_time())
			pl_finish();
		break;
	case PL_GAP:
		pl_start();
		break;
	case PL_RUN:
		for (int k = 0; k < 8 && (int32_t)(pl.ms - pl.t0 - pl.t_next) >= 0; k++) {
			uint32_t late = pl.ms - pl.t0 - pl.t_next;
			if (late > 2)
				pl.late++;
			if (late > pl.late_max)
				pl.late_max = late;
			pl_fill();
			if (pl.i >= pl.n) {
				pl_finish();
				return;
			}
			int n = pl.buf[pl.i++];
			if (pl.i + n > pl.n) {                        /* cut off: the end */
				pl_finish();
				return;
			}
			pl_midi(pl.buf + pl.i, n);
			pl.i += n;
			pl.sent++;
			if (!pl_next_time()) {
				pl_finish();
				return;
			}
		}
		break;
	default:
		break;
	}
}

static void player_line(void)
{
	char s[160];
	char t[25];
	memcpy(t, pl.hdr + 40, 24);
	t[24] = 0;
	static const char *const st[] = { "off", "setup", "poly", "run", "gap" };
	int n = snprintf(s, sizeof s, "play %s slot %u pos_ms %lu sent %lu late %lu late_max %lu loops %lu button %u rst %08lx title %s\n",
	                 st[pl.st], pl.slot, pl.st == PL_RUN ? (unsigned long)(pl.ms - pl.t0) : 0ul,
	                 (unsigned long)pl.sent, (unsigned long)pl.late, (unsigned long)pl.late_max,
	                 (unsigned long)pl.loops, pl.button, (unsigned long)rst_flags, t);
	for (int i = 0; i < n; i++)
		uart_putc(s[i]);
}

static uint32_t get32(void)
{
	uint32_t v = get16();
	return v | (uint32_t)get16() << 16;
}

static void flash_command(void)
{
	int op = uart_getc();
	if (op == 5) {
		int s = uart_getc();
		if (s == 255) {
			if (pl.st != PL_OFF) {
				pl.flags &= ~PF_LOOP;
				pl_finish();
			}
			uart_putc('+');
			return;
		}
		if (pl.st != PL_OFF) {
			pl.flags &= ~PF_LOOP;
			pl_finish();
		}
		if (!pl_check(s, pl.hdr)) {
			uart_putc('-');
			return;
		}
		pl.slot = s;
		pl.loops = 0;
		pl.auto_done = 1;
		pl_start();
		uart_putc('+');
		return;
	}
	if (op == 6) {
		player_line();
		return;
	}
	if (op == 0) {
		fl_sel(0x9F);
		uint8_t id[3] = { spi_x(0xFF), spi_x(0xFF), spi_x(0xFF) };
		fl_desel();
		char s[48];
		int n = snprintf(s, sizeof s, "jedec %02x%02x%02x slots %u size %lu ", id[0], id[1], id[2], FL_SLOTS,
		                 (unsigned long)FL_SLOT);
		for (int i = 0; i < n; i++)
			uart_putc(s[i]);
		player_line();
	} else if (op == 1 || op == 4) {
		uint32_t a = get32();
		fl_erase(op == 1 ? 0x20 : 0xD8, a);
		uart_putc('+');
	} else if (op == 2) {
		uint32_t a = get32();
		int n = uart_getc();
		n = n ? n : 256;
		uint8_t b[256];
		for (int i = 0; i < n; i++)
			b[i] = uart_getc();
		fl_prog(a, b, n);
		uart_putc('+');
	} else if (op == 3) {
		uint32_t a = get32();
		int n = uart_getc();
		n = n ? n : 256;
		uint8_t b[256];
		fl_read(a, b, n);
		for (int i = 0; i < n; i++)
			uart_putc(b[i]);
	}
}
