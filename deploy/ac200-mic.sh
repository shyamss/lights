#!/bin/bash
# Enable the Orange Pi 3 LTS onboard microphone (AC200 codec, MIC1 input).
#
# Works around a bug in the ac200 ASoC driver (sound/soc/codecs/ac200.c): the
# "RST SYS ADC" DAPM supply uses AC200_SYS_MOD_RST_DAC (bit 2) instead of
# AC200_SYS_MOD_RST_ADC (bit 3), so the ADC is never released from reset and
# every capture returns digital silence. We set bit 3 of SYS_MOD_RST (0x2002)
# directly over I2C (bus 2, addr 0x10, page register 0xfe, big-endian 16-bit values),
# then set sane mixer levels (the driver leaves the digital capture gain at max, which clips).
set -euo pipefail
BUS=2 ADDR=0x10
sw() { printf "0x%04x" $(( (($1 & 0xff) << 8) | (($1 >> 8) & 0xff) )); }
page() { i2cset -f -y $BUS $ADDR 0xfe "$(sw $(( $1 >> 8 )))" w; }
rd() { page "$1"; local v; v=$(i2cget -f -y $BUS $ADDR $(( $1 & 0xff )) w); echo $(( ((v & 0xff) << 8) | ((v >> 8) & 0xff) )); }
wr() { page "$1"; i2cset -f -y $BUS $ADDR $(( $1 & 0xff )) "$(sw "$2")" w; }

for _ in $(seq 1 30); do [ -e /sys/bus/i2c/devices/2-0010 ] && amixer -c 0 info >/dev/null 2>&1 && break; sleep 1; done
v=$(rd 0x2002)
wr 0x2002 $(( v | 0x8 ))                                   # release ADC from reset
printf "ac200-mic: SYS_MOD_RST %#06x -> %#06x\n" "$v" "$(rd 0x2002)"

amixer -q -c 0 cset name="Master Capture Volume" 160,160    # 0 dB digital capture gain
amixer -q -c 0 cset name="I2S ADC Capture Switch" on,on
amixer -q -c 0 cset name="MIC1 Capture Switch" on,on       # onboard mic
amixer -q -c 0 cset name="MIC2 Capture Switch" off,off     # not connected
amixer -q -c 0 sset "MIC1 Boost" 4
