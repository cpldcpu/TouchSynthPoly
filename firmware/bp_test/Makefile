# Backplane bring-up test (CH32V203C8T6 on the TouchSynth Poly backplane rev 0.1):  make   (WSL, riscv64-unknown-elf-gcc)
# Console over SWD: minichlink -T; commands in bp_test.c. Report: docs/bringup_backplane.md.
all : build

TARGET:=bp_test
TARGET_MCU:=CH32V203
TARGET_MCU_PACKAGE:=CH32V203C8T6
PREFIX:=riscv64-unknown-elf
include ../ch32fun/ch32fun/ch32fun.mk

flash : cv_flash
clean : cv_clean
