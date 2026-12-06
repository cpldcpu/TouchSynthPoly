#ifndef _FUNCONFIG_H
#define _FUNCONFIG_H

/* Boot on the HSI (PLL x 18 = 144 MHz) so that a dead crystal cannot hang SystemInit; the test switches to the HSE
   itself (command clk). */
#define FUNCONF_USE_HSI          1
#define FUNCONF_USE_HSE          0
#define FUNCONF_SYSTICK_USE_HCLK 1
#define FUNCONF_USE_DEBUGPRINTF  1     /* console over SWD (minichlink -T) */

#endif
