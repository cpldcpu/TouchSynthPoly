# Backplane bring-up test (CH32V203)

Test firmware for the TouchSynth Poly backplane's controller (docs/bringup_backplane.md). It boots on the HSI
(PLL × 18 = 144 MHz), so it starts without a working crystal, and takes commands on the SWD console:
`minichlink -T`, or `tools/synthtest.py <commands>` on the lab PC. The command list is in the header of `bp_test.c`
(`id`, `clk`, `mco`, `tick`, `adc`, `led`, `blink`, `pins`, `usbc`, `fid`, `fread`, `fscan`, `ftest`, `sr`).

```
make                                            # WSL, riscv64-unknown-elf-gcc
minichlink -3 -w bp_test.bin flash -b           # -3: the LinkE supplies 3.3 V (part 1); use -t once 5 V is on
python3 synthtest.py --wait 15 --idle 1.5 id adc pins fid fscan ftest clk
python3 bp_tick.py --clk                        # core clock against the lab PC (tools/bp_tick.py)
```

`ftest` erases and reprograms the top 4 KB sector of the SPI flash (only if blank, or `ftest 1`) and leaves it
erased. `sr <hex> 1` drives the NRST lines of the slots through the 74HC595.
